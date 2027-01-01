#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Microproxy de DaddyLiveHD / DLHD para tvnow247_proxy.
Descarga el catálogo de canales 24/7 desde los mirrors activos de DaddyLiveHD
(con fallback a lista_daddylive.m3u en GitHub) y sirve los flujos HLS
reescritos con CORS, ventana deslizante y precarga de segmentos.
"""

import asyncio
import base64
import json
import logging
import re
import time
import unicodedata
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

import httpx
from fastapi import HTTPException, Request, Response

logger = logging.getLogger("daddylive_proxy")

DLHD_DOMAINS = [
    "https://daddylive.li",
    "https://daddylive.at",
    "https://daddylive.app",
    "https://daddylive.mov",
]

GITHUB_FALLBACK_M3U = "https://raw.githubusercontent.com/antonio-bravo/m3u/main/lista_daddylive.m3u"

BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
}


def classify_channel(name: str) -> str:
    """Clasifica un canal según su nombre."""
    n_lower = name.lower()

    sports_keywords = [
        "sport", "espn", "dazn", "movistar liga", "movistar deportes", "laliga",
        "tnt sport", "bein", "premier sport", "nba", "nfl", "mlb", "nhl", "ufc",
        "f1", "formula 1", "motogp", "golf", "tennis", "eurosport", "fight",
        "wwe", "boxing", "supersport", "racing", "redzone", "fox sport",
    ]
    if any(k in n_lower for k in sports_keywords):
        return "Deportes"

    es_keywords = [
        "antena 3", "telecinco", "la 1", "la 2", "cuatro", "la sexta", "tve",
        "canal sur", "tv3", "aragon tv", "telemadrid", "caracol", "rcn",
        "azteca", "las estrellas", "telefe", "eltrece", "chilevision", "mega",
        "america tv", "latin america", "argentina", "colombia", "mexico", "chile", "spain",
    ]
    if any(k in n_lower for k in es_keywords):
        return "España & Latam"

    us_uk_keywords = [
        "abc", "cbs", "nbc", "fox", "cw", "pbs", "hbo", "cinemax", "amc",
        "tnt", "tbs", "usa network", "discovery", "history", "animal planet",
        "bravo", "fx", "syfy", "comedy central", "paramount", "cnn", "msnbc", "bbc",
    ]
    if any(k in n_lower for k in us_uk_keywords):
        return "USA & UK Networks"

    if "news" in n_lower or "noticias" in n_lower:
        return "Noticias"

    if any(k in n_lower for k in ["movie", "cinema", "film", "cine", "series", "action"]):
        return "Cine & Series"

    if any(k in n_lower for k in ["music", "mtv", "radio"]):
        return "Música"

    return "General"


def slugify_channel(name: str) -> str:
    """Convierte el nombre al identificador usado por las rutas de canales."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9\-]+", "-", ascii_name)
    return re.sub(r"-+", "-", slug).strip("-")


def _parse_playlist_body(text: str, base_media_url: str) -> Tuple[int, int, List[Tuple[str, str]]]:
    """Extrae media_seq, target_dur y pares (extinf, url_absoluta) de un playlist HLS."""
    media_seq = 0
    target_dur = 4
    m_seq = re.search(r"#EXT-X-MEDIA-SEQUENCE:(\d+)", text)
    if m_seq:
        media_seq = int(m_seq.group(1))
    m_dur = re.search(r"#EXT-X-TARGETDURATION:(\d+)", text)
    if m_dur:
        target_dur = int(m_dur.group(1))

    segments: List[Tuple[str, str]] = []
    curr_inf: Optional[str] = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#EXTINF:"):
            curr_inf = line
        elif not line.startswith("#") and curr_inf:
            abs_url = urljoin(base_media_url, line)
            segments.append((curr_inf, abs_url))
            curr_inf = None
    return media_seq, target_dur, segments


class DaddyLiveManager:
    """Gestor de catálogo y microproxy HLS para DaddyLiveHD / DLHD."""

    def __init__(self, catalog_ttl: int = 1800):
        self.catalog_ttl = catalog_ttl
        self.catalog: List[Dict[str, Any]] = []
        self.catalog_by_id: Dict[str, Dict[str, Any]] = {}
        self.catalog_updated_at: float = 0.0
        self._catalog_lock = asyncio.Lock()
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers=BASE_HEADERS,
                timeout=15.0,
                follow_redirects=True,
                verify=False,
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def _fetch_dlhd_json(self, url: str, timeout: float = 12.0) -> Any:
        client = self._get_client()
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        headers = {
            **BASE_HEADERS,
            "Referer": f"{origin}/channel",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Dest": "empty",
        }
        r = await client.get(url, headers=headers, timeout=timeout)
        r.raise_for_status()
        raw = r.text.strip().replace("\ufeff", "")
        if not raw:
            return []
        raw = re.sub(r",\s*([\]}])", r"\1", raw)
        return json.loads(raw)

    async def _fetch_dlhd_text(self, url: str, timeout: float = 12.0) -> str:
        client = self._get_client()
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        headers = {
            **BASE_HEADERS,
            "Referer": f"{origin}/channel",
            "X-Requested-With": "fetch",
        }
        r = await client.get(url, headers=headers, timeout=timeout)
        r.raise_for_status()
        return r.text

    async def _fetch_from_mirrors(self) -> List[Dict[str, Any]]:
        client = self._get_client()
        active_domain: Optional[str] = None
        channel_html = ""

        for domain in DLHD_DOMAINS:
            try:
                r = await client.get(f"{domain}/channel", timeout=6.0)
                if r.status_code == 200:
                    active_domain = domain
                    channel_html = r.text
                    break
            except Exception:
                continue

        if not active_domain:
            active_domain = DLHD_DOMAINS[0]

        channels: List[Dict[str, Any]] = []
        seen_urls = set()

        # 1. Catálogo dinámico de /channel (misma lógica que script_daddylive.py)
        try:
            if not channel_html:
                channel_html = await self._fetch_dlhd_text(f"{active_domain}/channel", timeout=15.0)
            token_match = re.search(r'var\s+CHJ\s*=\s*"([^"]+)"', channel_html)
            lists_match = re.search(r'var\s+enabledLists\s*=\s*(\[[^\]]+\])', channel_html)
            if not token_match or not lists_match:
                raise ValueError("No se encontró el token CHJ o las listas dinámicas enabledLists")

            token = token_match.group(1)
            list_ids = json.loads(lists_match.group(1))

            for list_id in list_ids:
                data_url = (
                    f"{active_domain}/channel?action=chdata"
                    f"&l={urllib.parse.quote(str(list_id))}"
                    f"&t={urllib.parse.quote(token)}"
                )
                data = await self._fetch_dlhd_json(data_url, timeout=12.0)
                if not isinstance(data, list):
                    continue

                for item in data:
                    if not isinstance(item, dict):
                        continue
                    name = str(item.get("name", "")).strip()
                    direct_url = str(item.get("url", "")).strip()
                    channel_id = slugify_channel(name)
                    if direct_url and ".m3u8" in direct_url.lower():
                        stream_url = direct_url
                    elif channel_id:
                        stream_url = f"{active_domain}/player/embed.php?id={urllib.parse.quote(channel_id)}"
                    else:
                        continue

                    if not name or stream_url in seen_urls:
                        continue
                    seen_urls.add(stream_url)
                    cid = str(len(channels) + 1)
                    channels.append({
                        "id": cid,
                        "name": name,
                        "url": stream_url,
                        "logo": "",
                        "group": classify_channel(name),
                    })
        except Exception as e:
            logger.warning(f"Error al cargar catálogo dinámico DaddyLiveHD: {e}")

        if channels:
            return channels

        # 2. Fallback legacy a player9.json (canales directos .m3u8)
        data = await self._fetch_dlhd_json(f"{active_domain}/player/player9.json", timeout=15.0)
        if not isinstance(data, list):
            return []

        for item in data:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", "")).strip()
            stream_url = str(item.get("url", "")).strip()
            if not name or not stream_url or stream_url in seen_urls:
                continue
            if ".m3u8" not in stream_url.lower():
                continue
            seen_urls.add(stream_url)
            cid = str(len(channels) + 1)
            channels.append({
                "id": cid,
                "name": name,
                "url": stream_url,
                "logo": "",
                "group": classify_channel(name),
            })
        return channels

    async def _fetch_from_github_fallback(self) -> List[Dict[str, Any]]:
        client = self._get_client()
        r = await client.get(GITHUB_FALLBACK_M3U, timeout=15.0)
        r.raise_for_status()

        channels: List[Dict[str, Any]] = []
        seen_urls = set()
        curr_name = ""
        curr_group = "General"
        curr_logo = ""

        for raw_line in r.text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#EXTINF:"):
                m_group = re.search(r'group-title="([^"]*)"', line)
                m_logo = re.search(r'tvg-logo="([^"]*)"', line)
                curr_group = m_group.group(1) if m_group else "General"
                curr_logo = m_logo.group(1) if m_logo else ""
                curr_name = line.split(",", 1)[1].strip() if "," in line else "Canal"
            elif not line.startswith("#"):
                lower_line = line.lower()
                if (
                    (".m3u8" in lower_line or "embed.php?id=" in lower_line or "/embed/" in lower_line)
                    and line not in seen_urls
                    and curr_name
                ):
                    seen_urls.add(line)
                    cid = str(len(channels) + 1)
                    channels.append({
                        "id": cid,
                        "name": curr_name,
                        "url": line,
                        "logo": curr_logo,
                        "group": curr_group,
                    })
                curr_name = ""
        return channels

    async def get_channel_catalog(self, force: bool = False) -> List[Dict[str, Any]]:
        now = time.time()
        if not force and self.catalog and (now - self.catalog_updated_at) < self.catalog_ttl:
            return self.catalog

        async with self._catalog_lock:
            now = time.time()
            if not force and self.catalog and (now - self.catalog_updated_at) < self.catalog_ttl:
                return self.catalog

            channels: List[Dict[str, Any]] = []
            try:
                channels = await self._fetch_from_mirrors()
                logger.info(f"Catálogo DaddyLiveHD cargado desde mirror directo: {len(channels)} canales.")
            except Exception as e:
                logger.warning(f"Error al cargar DaddyLiveHD desde mirror directo: {e}")

            if not channels:
                try:
                    channels = await self._fetch_from_github_fallback()
                    logger.info(f"Catálogo DaddyLiveHD cargado desde fallback GitHub: {len(channels)} canales.")
                except Exception as e:
                    logger.error(f"Error al cargar DaddyLiveHD desde fallback GitHub: {e}")

            if channels:
                self.catalog = channels
                self.catalog_by_id = {c["id"]: c for c in channels}
                self.catalog_updated_at = time.time()

            return self.catalog

    async def generate_m3u_playlist(self, base_url: str) -> str:
        catalog = await self.get_channel_catalog()
        lines = ["#EXTM3U"]
        for ch in catalog:
            cid = ch["id"]
            cname = ch["name"]
            cgroup = ch["group"]
            clogo = ch.get("logo", "")
            logo_attr = f' tvg-logo="{clogo}"' if clogo else ""
            lines.append(
                f'#EXTINF:-1 tvg-id="dlhd-{cid}" tvg-name="{cname}"{logo_attr} group-title="{cgroup}",{cname}'
            )
            lines.append(f"{base_url}/dlhd/live/{cid}.m3u8")
        return "\n".join(lines) + "\n"

    async def proxy_channel_hls(
        self,
        channel_id: str,
        request: Request,
        window_manager,
        prefetch_task=None,
        buffer_offset: Optional[float] = None,
    ) -> Response:
        if not self.catalog_by_id:
            await self.get_channel_catalog()

        ch = self.catalog_by_id.get(str(channel_id))
        if not ch:
            raise HTTPException(status_code=404, detail=f"Canal DaddyLiveHD '{channel_id}' no encontrado")

        base_url = str(request.base_url).rstrip("/")
        stream_url = ch["url"]
        client = self._get_client()

        try:
            r = await client.get(stream_url, timeout=10.0)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Error conectando con upstream DaddyLiveHD: {e}")

        if r.status_code != 200 or "#EXTM3U" not in r.text:
            raise HTTPException(
                status_code=r.status_code if r.status_code >= 400 else 502,
                detail="Manifiesto HLS no disponible en upstream DaddyLiveHD",
            )

        media_url = str(r.url)
        playlist_text = r.text

        # Si es un Master Playlist, resolver la primera variante de medios
        if "#EXT-X-STREAM-INF" in playlist_text:
            variant_lines = [
                l.strip() for l in playlist_text.splitlines()
                if l.strip() and not l.startswith("#")
            ]
            if variant_lines:
                variant_url = urljoin(media_url, variant_lines[0])
                try:
                    r_var = await client.get(variant_url, timeout=10.0)
                    if r_var.status_code == 200 and "#EXTM3U" in r_var.text:
                        media_url = str(r_var.url)
                        playlist_text = r_var.text
                except Exception as e:
                    logger.warning(f"Error resolviendo variante HLS DaddyLive {channel_id}: {e}")

        media_seq, target_dur, incoming_segs = _parse_playlist_body(playlist_text, media_url)
        if not incoming_segs:
            # Si contiene cifrado o estructura especial sin EXTINF directo, reescribir líneas no-comentario
            out_lines = []
            for line in playlist_text.splitlines():
                s = line.strip()
                if s and not s.startswith("#"):
                    abs_u = urljoin(media_url, s)
                    b64 = base64.urlsafe_b64encode(abs_u.encode("utf-8")).decode("ascii").rstrip("=")
                    out_lines.append(f"{base_url}/segment?b64={b64}")
                else:
                    out_lines.append(line)
            m3u8_content = "\n".join(out_lines) + "\n"
        else:
            time_offset = buffer_offset if buffer_offset is not None else 16.0
            m3u8_content = window_manager.process_and_extend(
                channel_id=f"dlhd_{channel_id}",
                media_seq=media_seq,
                target_dur=target_dur,
                incoming=incoming_segs,
                base_url=base_url,
                buffer_offset=time_offset,
            )
            raw_urls = [s_url for _, s_url in incoming_segs]
            if prefetch_task and raw_urls:
                asyncio.create_task(prefetch_task(raw_urls))

        return Response(
            content=m3u8_content,
            media_type="application/vnd.apple.mpegurl",
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
            },
        )


dlhd_manager = DaddyLiveManager()
