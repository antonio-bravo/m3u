#!/usr/bin/env python3
"""
Genera una lista M3U (lista_sportsonline.m3u) con los eventos y canales 24/7
desde https://sportsonline.st/.

Flujo:
  1) Descarga el HTML de https://sportsonline.st/ y detecta el archivo de
     programacion (por defecto prog.txt).
  2) Descarga prog.txt, extrae la URL de "24/7 CHANNELS" (p. ej. 247.txt) y
     parsea los eventos agrupados por dia y con su idioma/canal detectado.
  3) Intenta descargar la lista de canales 24/7 y los anade al M3U bajo el
     grupo "24/7 Channels" (si no es accesible, registra aviso y continua).
"""
import logging
import os
import re
import sys
from urllib.parse import urljoin, urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ==================== CONFIGURACION ====================
BASE_URL = os.getenv("SPORTSONLINE_URL", "https://sportsonline.st/").rstrip("/") + "/"
OUTPUT_FILE = "lista_sportsonline.m3u"
LOG_FILE = "lista_sportsonline.log"
REQUEST_TIMEOUT = 10

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Encoding": "gzip",
}

DIAS_SEMANA = {
    "MONDAY",
    "TUESDAY",
    "WEDNESDAY",
    "THURSDAY",
    "FRIDAY",
    "SATURDAY",
    "SUNDAY",
}

RE_FETCH_PROG = re.compile(r"fetch\(\s*['\"]([^'\"]*prog\.txt[^'\"]*)['\"]", re.IGNORECASE)
RE_247_URL = re.compile(r"24/7\s+CHANNELS\s+(https?://\S+)", re.IGNORECASE)
RE_CANAL_LANG = re.compile(r"^(HD\d+|BR\d+)\s+(.+)$", re.IGNORECASE)
RE_EVENTO = re.compile(r"^(\d{2}:\d{2})\s+(.*?)\s*\|\s*(https?://\S+)$")
RE_URL_SOLA = re.compile(r"^(https?://\S+)$")
RE_PIPE_CANAL = re.compile(r"^(.*?)\s*\|\s*(https?://\S+)$")


def configurar_logging():
    """Configura logging a archivo y consola."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8", mode="w"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def crear_session():
    """Crea una sesion HTTP con reintentos para errores transitorios."""
    session = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def obtener_url_prog(session, base_url):
    """Obtiene la URL de prog.txt desde el HTML principal o usa el fallback."""
    fallback = urljoin(base_url, "prog.txt")
    try:
        resp = session.get(base_url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        match = RE_FETCH_PROG.search(resp.text)
        if match:
            ruta = match.group(1).split("?")[0]
            url = urljoin(base_url, ruta)
            logging.info(f"URL de programacion detectada en HTML: {url}")
            return url
    except Exception as e:
        logging.warning(f"No se pudo leer HTML de {base_url}: {e}. Usando fallback {fallback}")
    return fallback


def descargar_texto(session, url, timeout=REQUEST_TIMEOUT):
    """Descarga un recurso de texto y lo decodifica en UTF-8 (sin BOM)."""
    resp = session.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    return resp.content.decode("utf-8-sig", errors="replace")


def normalizar_url(url):
    """Normaliza dobles barras en el path manteniendo el esquema."""
    parsed = urlparse(url.strip())
    path = re.sub(r"/{2,}", "/", parsed.path)
    return parsed._replace(path=path).geturl()


def extraer_codigo_canal(url):
    """Extrae un nombre corto de canal a partir del archivo en la URL."""
    path = urlparse(url).path
    nombre = os.path.basename(path)
    if "." in nombre:
        nombre = nombre.rsplit(".", 1)[0]
    return nombre.upper() if nombre else "STREAM"


def parsear_prog(contenido):
    """
    Parsea prog.txt devolviendo:
      - eventos: lista de dicts {dia, hora, nombre, canal, idioma, url}
      - url_247: URL encontrada para canales 24/7 (o None)
    """
    eventos = []
    url_247 = None
    dia_actual = None
    idiomas_canal = {}

    for raw_linea in contenido.splitlines():
        linea = raw_linea.strip()
        if not linea:
            continue

        if not url_247:
            m_247 = RE_247_URL.search(linea)
            if m_247:
                url_247 = m_247.group(1).strip()
                continue

        if linea.upper() in DIAS_SEMANA:
            dia_actual = linea.upper()
            idiomas_canal = {}
            continue

        m_canal = RE_CANAL_LANG.match(linea)
        if m_canal and "|" not in linea:
            codigo = m_canal.group(1).upper()
            idioma = m_canal.group(2).strip()
            idiomas_canal[codigo] = idioma
            continue

        m_evento = RE_EVENTO.match(linea)
        if m_evento:
            hora = m_evento.group(1).strip()
            nombre = re.sub(r"\s+", " ", m_evento.group(2).strip())
            url = m_evento.group(3).strip()
            codigo = extraer_codigo_canal(url)
            idioma = idiomas_canal.get(codigo, "")
            eventos.append(
                {
                    "dia": dia_actual or "Eventos",
                    "hora": hora,
                    "nombre": nombre,
                    "codigo": codigo,
                    "idioma": idioma,
                    "url": url,
                }
            )

    return eventos, url_247


def parsear_247(contenido):
    """
    Parsea el contenido de 247.txt soportando multiples formatos:
      - #EXTINF:-1 ...,Nombre\nURL
      - Nombre | URL
      - Nombre - URL  /  Nombre URL
      - URL suelta
    """
    canales = []
    nombre_pendiente = None
    grupo_actual = "24/7 Channels"

    for raw_linea in contenido.splitlines():
        linea = raw_linea.strip()
        if not linea or linea.startswith("#EXTM3U"):
            continue

        if linea.startswith("#EXTINF"):
            if "," in linea:
                nombre_pendiente = linea.split(",", 1)[1].strip()
            continue

        if linea.startswith("#"):
            continue

        m_pipe = RE_PIPE_CANAL.match(linea)
        if m_pipe:
            nombre = re.sub(r"\s+", " ", m_pipe.group(1).strip())
            url = m_pipe.group(2).strip()
            canales.append({"nombre": nombre, "grupo": grupo_actual, "url": url})
            nombre_pendiente = None
            continue

        m_url = RE_URL_SOLA.match(linea)
        if m_url:
            url = m_url.group(1).strip()
            nombre = nombre_pendiente or extraer_codigo_canal(url)
            canales.append({"nombre": nombre, "grupo": grupo_actual, "url": url})
            nombre_pendiente = None
            continue

        # Formato "Nombre https://..." sin separador pipe
        m_espacio = re.match(r"^(.*?)\s+(https?://\S+)$", linea)
        if m_espacio:
            nombre = re.sub(r"\s+", " ", m_espacio.group(1).strip(" -|"))
            url = m_espacio.group(2).strip()
            canales.append({"nombre": nombre or extraer_codigo_canal(url), "grupo": grupo_actual, "url": url})
            nombre_pendiente = None
            continue

        # Posible cabecera de categoria (ej: "SPORTS", "SPAIN", etc.)
        if "http" not in linea.lower() and len(linea) < 60 and not linea.startswith("="):
            grupo_actual = f"24/7 - {linea.strip(':- ')}"

    return canales


def obtener_canales_247(session, url_247):
    """Intenta descargar y parsear 247.txt probando URL normalizada y original."""
    if not url_247:
        return []

    candidatas = []
    norm = normalizar_url(url_247)
    for u in (norm, url_247):
        if u and u not in candidatas:
            candidatas.append(u)

    for url in candidatas:
        try:
            logging.info(f"Descargando canales 24/7 desde {url}...")
            texto = descargar_texto(session, url, timeout=8)
            canales = parsear_247(texto)
            logging.info(f"Canales 24/7 obtenidos: {len(canales)}")
            return canales
        except Exception as e:
            logging.warning(f"No se pudo obtener 24/7 desde {url}: {e}")

    return []


def generar_m3u(eventos, canales_247):
    """Construye el contenido M3U en formato compatible con lista_rbtv_futbol.m3u."""
    lineas = ["#EXTM3U"]

    for ev in eventos:
        etiqueta_canal = f"{ev['codigo']} - {ev['idioma']}" if ev["idioma"] else ev["codigo"]
        titulo = f"[{ev['hora']}] {ev['nombre']} [{etiqueta_canal}]"
        grupo = f"Eventos - {ev['dia']}"
        lineas.append(f'#EXTINF:-1 tvg-name="{titulo}" tvg-logo="" group-title="{grupo}",{titulo}')
        lineas.append(ev["url"])

    for ch in canales_247:
        titulo = ch["nombre"]
        grupo = ch["grupo"]
        lineas.append(f'#EXTINF:-1 tvg-name="{titulo}" tvg-logo="" group-title="{grupo}",{titulo}')
        lineas.append(ch["url"])

    return "\n".join(lineas) + "\n"


def main():
    configurar_logging()
    session = crear_session()

    url_prog = obtener_url_prog(session, BASE_URL)
    try:
        contenido_prog = descargar_texto(session, url_prog)
    except Exception as e:
        logging.error(f"Error descargando programacion desde {url_prog}: {e}")
        sys.exit(1)

    eventos, url_247 = parsear_prog(contenido_prog)
    logging.info(f"Eventos encontrados en prog.txt: {len(eventos)}")

    canales_247 = obtener_canales_247(session, url_247)

    m3u_contenido = generar_m3u(eventos, canales_247)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(m3u_contenido)

    logging.info(
        f"Generado {OUTPUT_FILE} con {len(eventos)} eventos y {len(canales_247)} canales 24/7"
    )


if __name__ == "__main__":
    main()
