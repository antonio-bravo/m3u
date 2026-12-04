#!/usr/bin/env python3
"""
Script de descarga y actualización de canales PPV.st (HLS / M3U)
Consulta la API de PPV (api.ppv.st / api.ppv.cx) para obtener canales 24/7 y eventos en directo,
resuelve las URLs .m3u8 reales desde sus embeds con Playwright y genera: lista_ppv.m3u
"""

import os
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlparse

import requests
from playwright.sync_api import sync_playwright

API_ENDPOINTS = [
    "https://api.ppv.st/api/streams",
    "https://api.ppv.cx/api/streams",
    "https://ppv.st/api/streams",
    "https://ppv.to/api/streams",
    "https://ppv.land/api/streams",
]

OUTPUT_M3U = "lista_ppv.m3u"
LOGOS_XML_PATH = "LOGOS-CANALES-TV.xml"
DEFAULT_REFERER = "https://ppv.st/"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

API_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://ppv.st",
    "Referer": DEFAULT_REFERER,
}

# Dominios de publicidad/tracking a bloquear durante la carga del embed
AD_DOMAINS = (
    "adexchangeclear.com",
    "wpnxiswpuyrfn.icu",
    "vbcojhroxkoaf.online",
    "doubleclick.net",
    "googlesyndication.com",
    "google-analytics.com",
)

GRUPO_TRADUCCIONES = {
    "american football": "Fútbol Americano",
    "football": "Fútbol",
    "soccer": "Fútbol",
    "basketball": "Baloncesto",
    "motorsport": "Motor",
    "motorsports": "Motor",
    "combat sports": "Combate",
    "fighting": "Combate",
    "mma": "Combate",
    "boxing": "Boxeo",
    "wrestling": "Lucha Libre",
    "tennis": "Tenis",
    "ice hockey": "Hockey Hielo",
    "hockey": "Hockey Hielo",
    "baseball": "Béisbol",
    "rugby": "Rugby",
    "cricket": "Cricket",
    "golf": "Golf",
    "darts": "Dardos",
    "24/7 streams": "Canales 24/7",
    "24/7": "Canales 24/7",
}


def cargar_diccionario_logos(xml_path=LOGOS_XML_PATH):
    """Carga los logos desde el archivo XML si existe."""
    logos_dict = {}
    if not os.path.exists(xml_path):
        return logos_dict
    try:
        tree = ET.parse(xml_path)
        for ch in tree.getroot().findall(".//channel"):
            name = ch.get("name")
            logo = ch.find("logo_url")
            if name and logo is not None and logo.text:
                clean_name = name.lower().strip()
                if clean_name not in logos_dict:
                    logos_dict[clean_name] = logo.text.strip()
    except Exception as e:
        print(f"Nota: No se pudo parsear {xml_path}: {e}")
    return logos_dict


def buscar_logo(channel_name, poster, logos_dict):
    """Devuelve el logo desde el diccionario XML o el poster de la API como respaldo."""
    if channel_name:
        clean = channel_name.lower().strip()
        if clean in logos_dict:
            return logos_dict[clean]
        for k, v in logos_dict.items():
            if k in clean or clean in k:
                return v
    return poster or ""


def normalizar_grupo(cat):
    """Normaliza la categoría al español."""
    if not cat:
        return "Deportes"
    return GRUPO_TRADUCCIONES.get(cat.lower().strip(), cat.strip())


def obtener_streams_api():
    """Consulta los endpoints de la API de PPV hasta obtener una respuesta JSON válida."""
    for url in API_ENDPOINTS:
        try:
            print(f"Consultando API PPV: {url} ...")
            r = requests.get(url, headers=API_HEADERS, timeout=12)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict) and data.get("streams"):
                    print(f"  ✓ Respuesta válida desde {url}")
                    return data["streams"]
        except Exception as e:
            print(f"  ✗ Error en {url}: {e}")
    return []


def recolectar_candidatos(categorias, logos_dict):
    """
    Extrae canales 24/7 y eventos activos o próximos (inicio <= +2h, fin > ahora)
    con su URL de embed.
    """
    now = int(time.time())
    candidatos = []
    vistos = set()

    for cat_block in categorias:
        cat_name = normalizar_grupo(cat_block.get("category"))
        for st in cat_block.get("streams", []):
            always_live = bool(st.get("always_live"))
            starts_at = st.get("starts_at") or 0
            ends_at = st.get("ends_at") or 0

            # Incluir 24/7 o eventos en curso / próximos en las próximas 2 horas
            if not always_live:
                if ends_at and ends_at < now:
                    continue
                if starts_at and starts_at > now + 7200:
                    continue

            iframe = st.get("iframe")
            sid = st.get("id")
            name = (st.get("name") or "").strip()
            tag = (st.get("tag") or "").strip()
            source_tag = (st.get("source_tag") or "").strip()
            poster = st.get("poster") or ""

            if iframe and sid and sid not in vistos:
                vistos.add(sid)
                display_name = name
                if tag and tag.lower() not in name.lower():
                    display_name = f"{name} ({tag})"
                if source_tag and "24/7" not in source_tag:
                    display_name = f"{display_name} [{source_tag}]"

                candidatos.append({
                    "id": sid,
                    "name": display_name,
                    "group": "Canales 24/7" if always_live else cat_name,
                    "logo": buscar_logo(name, poster, logos_dict),
                    "iframe": iframe,
                })
    return candidatos


def _launch_chromium(p):
    """Lanza Chromium completo (--headless=new via channel='chromium') con fallback."""
    launch_args = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-dev-shm-usage",
    ]
    try:
        return p.chromium.launch(channel="chromium", headless=True, args=launch_args)
    except Exception:
        return p.chromium.launch(headless=True, args=launch_args)


def resolver_m3u8_playwright(candidatos, max_wait_ms=20000):
    """
    Abre cada embed en Playwright (Chromium headless) bloqueando anuncios/imágenes
    para interceptar la petición .m3u8 real.
    """
    resueltos = []
    if not candidatos:
        return resueltos

    with sync_playwright() as p:
        browser = _launch_chromium(p)

        # Obtener el User-Agent nativo del navegador para evitar inconsistencias
        # entre OS/plataforma (Linux en GitHub Actions) y cabeceras Sec-CH-UA.
        probe_ctx = browser.new_context()
        native_ua = probe_ctx.new_page().evaluate("navigator.userAgent")
        probe_ctx.close()
        clean_ua = native_ua.replace("HeadlessChrome/", "Chrome/")

        context = browser.new_context(
            user_agent=clean_ua,
            viewport={"width": 1280, "height": 720},
            locale="en-US",
        )
        context.add_init_script(
            'Object.defineProperty(navigator, "webdriver", {get: () => undefined})'
        )

        def route_handler(route):
            req = route.request
            url_low = req.url.lower()
            if any(ad in url_low for ad in AD_DOMAINS):
                return route.abort()
            if req.resource_type in ("image", "font"):
                return route.abort()
            return route.continue_()

        context.route("**/*", route_handler)
        page = context.new_page()

        for idx, item in enumerate(candidatos, 1):
            iframe_url = item["iframe"]
            parsed = urlparse(iframe_url)
            embed_origin = f"{parsed.scheme}://{parsed.netloc}"
            m3u8_found = []
            diag_errors = []
            goto_status = None

            def on_request(req):
                if ".m3u8" in req.url.lower() and not m3u8_found:
                    m3u8_found.append(req.url)

            def on_response(resp):
                if resp.status >= 400 and (parsed.netloc in resp.url or "/fetch" in resp.url):
                    diag_errors.append(f"{resp.status} {resp.url}")

            def on_pageerror(err):
                diag_errors.append(f"JS:{str(err)[:80]}")

            page.on("request", on_request)
            page.on("response", on_response)
            page.on("pageerror", on_pageerror)
            try:
                resp = page.goto(
                    iframe_url,
                    referer=DEFAULT_REFERER,
                    wait_until="domcontentloaded",
                    timeout=25000,
                )
                goto_status = resp.status if resp else None
                elapsed = 0
                clicked = False
                while not m3u8_found and elapsed < max_wait_ms:
                    if elapsed >= 3500 and not clicked:
                        try:
                            page.mouse.click(640, 360)
                        except Exception:
                            pass
                        clicked = True
                    page.wait_for_timeout(500)
                    elapsed += 500
            except Exception as e:
                print(f"  ✗ [{idx}/{len(candidatos)}] {item['name']}: {e}")
            finally:
                page.remove_listener("request", on_request)
                page.remove_listener("response", on_response)
                page.remove_listener("pageerror", on_pageerror)

            if m3u8_found:
                stream_url = m3u8_found[0]
                print(f"  ✓ [{idx}/{len(candidatos)}] {item['name']}")
                resueltos.append({
                    **item,
                    "url": stream_url,
                    "referer": f"{embed_origin}/",
                    "origin": embed_origin,
                })
            else:
                try:
                    title = page.title()
                except Exception:
                    title = ""
                diag = f"status={goto_status}"
                if title:
                    diag += f", title={title!r}"
                if diag_errors:
                    diag += f", errors={diag_errors[:3]}"
                print(f"  - [{idx}/{len(candidatos)}] Sin .m3u8: {item['name']} ({diag})")

            # Pausa breve para reducir riesgo de rate-limit
            time.sleep(0.6)

        browser.close()

    return resueltos


def generar_lista_m3u(canales, archivo_salida=OUTPUT_M3U):
    """Genera el archivo lista_ppv.m3u con directivas #EXTVLCOPT de Referer/Origin."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "#EXTM3U",
        f"# PPV.st Channels & Live Events - {timestamp}",
        f"# Canales activos: {len(canales)}",
        "",
    ]

    ordenados = sorted(canales, key=lambda c: (c["group"], c["name"]))
    grupo_actual = None

    for c in ordenados:
        if c["group"] != grupo_actual:
            grupo_actual = c["group"]
            lines.append(f"\n# -------- {grupo_actual.upper()} --------")

        tvg_id = f"ppv-{c['id']}"
        logo_attr = f' tvg-logo="{c["logo"]}"' if c.get("logo") else ""
        lines.append(
            f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-name="{c["name"]}"{logo_attr} '
            f'group-title="{c["group"]}",{c["name"]}'
        )
        lines.append(f'#EXTVLCOPT:http-referrer={c["referer"]}')
        lines.append(f'#EXTVLCOPT:http-origin={c["origin"]}')
        lines.append(f"#EXTVLCOPT:http-user-agent={USER_AGENT}")
        lines.append(c["url"])

    with open(archivo_salida, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    tamano = os.path.getsize(archivo_salida)
    print(f"\n✓ Archivo '{archivo_salida}' generado: {len(canales)} canales ({tamano:,} bytes)")


def main():
    print("=" * 60)
    print("Script de Actualización de Canales PPV.st")
    print("=" * 60)

    logos_dict = cargar_diccionario_logos()
    categorias = obtener_streams_api()
    if not categorias:
        print("✗ No se pudo obtener el listado de streams desde la API de PPV.")
        if os.path.exists(OUTPUT_M3U):
            print(f"  (Se mantiene '{OUTPUT_M3U}' anterior sin cambios).")
            return True
        return False

    candidatos = recolectar_candidatos(categorias, logos_dict)
    print(f"Canales/eventos activos o próximos detectados: {len(candidatos)}")

    resueltos = resolver_m3u8_playwright(candidatos)
    if not resueltos:
        print("\n✗ No se pudieron resolver enlaces .m3u8 válidos.")
        if os.path.exists(OUTPUT_M3U):
            print(f"  (Se mantiene '{OUTPUT_M3U}' anterior sin cambios).")
            return True
        return False

    generar_lista_m3u(resueltos)
    return True


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
