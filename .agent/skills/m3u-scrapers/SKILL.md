---
name: m3u-scrapers
description: >-
  Guía para diagnosticar, reparar y crear scrapers Python (script_*.py) que
  generan listas IPTV (.m3u). Usar cuando falle un script de extracción, haya
  errores HTTP 403/Cloudflare o se quiera añadir una nueva fuente M3U.
---

# Scrapers M3U (`script_*.py`)

## Diagnóstico Rápido
1. **Identificar el fallo**:
   - `HTTP Error 403: Forbidden`: El servidor bloquea el `User-Agent`, el `Referer` cross-origin o exige cabeceras `Sec-Fetch-*` (`Sec-Fetch-Site: same-origin`, `Sec-Fetch-Mode: cors`, `Sec-Fetch-Dest: empty`).
   - `Cloudflare / TLS fingerprint`: Usar `curl_cffi` o `cloudscraper` en lugar de `urllib`/`requests`.
   - `JS renderizado / tokens dinámicos`: Usar `playwright` (ver `script_ppv.py` o `platinsport.py`).
   - `Connection reset by peer` o fallo DNS local: Posible bloqueo DPI del ISP local (probar en GitHub Actions o verificar cabeceras con un mirror activo).

2. **Patrón de Cabeceras Dinámicas (ej. DaddyLiveHD)**:
   - Calcular el origen con `urllib.parse.urlsplit(url)` y enviar `Referer: {origin}/channel` acorde al mirror activo.
   - Manejar respuestas vacías (`if not raw: return {}`) antes de `json.loads()`.

## Estructura Estándar de Salida M3U
```text
#EXTM3U
#EXTINF:-1 tvg-id="id_unico" tvg-name="Nombre" tvg-logo="https://..." group-title="Categoría",Nombre
https://url-del-stream.m3u8
```

## Verificación
1. Comprobar sintaxis: `python3 -m py_compile script_<nombre>.py`
2. Ejecutar localmente: `python3 script_<nombre>.py`
3. Verificar que los `.m3u` generados no estén vacíos y contengan `#EXTM3U` y `#EXTINF:`.
