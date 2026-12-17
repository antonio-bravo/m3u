# DESIGN.md — Arquitectura del Repositorio `m3u`

## Visión General
Repositorio orientado a la **recopilación automatizada de listas IPTV (`.m3u` / `.m3u8`)** y su **retransmisión mediante microproxies Docker** con soporte de búfer HLS, desofuscación de segmentos, renovación de tokens y reproductor web integrado.

```text
┌──────────────────────────┐      cron / manual      ┌──────────────────────────┐
│  GitHub Actions (.yml)   │ ──────────────────────▶ │  Scrapers (script_*.py)  │
└──────────────────────────┘                         └────────────┬─────────────┘
                                                                  │ generan / commit
                                                                  ▼
┌──────────────────────────┐      raw.githubusercontent  ┌──────────────────────┐
│  m3u_stream_proxy (Doc)  │ ◀────────────────────────── │  Listas (lista_*.m3u)│
└──────────────────────────┘                             └────────┬─────────────┘
                                                                  │ fallback / fuente
┌──────────────────────────┐      scraping directo + HLS          │
│  tvnow247_proxy (Docker) │ ◀────────────────────────────────────┘
│  (TVNow247 + ZicoTV +    │
│   DaddyLiveHD + Web UI)  │
└──────────────────────────┘
```

## Capas del Sistema

### 1. Scrapers (`script_*.py` en la raíz)
Cada fuente tiene su propio script autónomo en Python que consulta APIs JSON, páginas HTML o navegadores headless (Playwright) y genera uno o varios archivos `lista_*.m3u` en la raíz del repositorio.
- Fuentes principales: `script_daddylive.py`, `script_zicotv.py`, `script_tvnow247.py`, `script_ppv.py`, `script_streamed.py`, `script_sportsonline*.py`, `script_ak47sports.py`, `script_arena4viewer.py`, `script_lista_livetv_sx*.py`, `platinsport.py`, `playtorrio*.py`, entre otros.

### 2. Automatización CI/CD (`.github/workflows/`)
- **Actualización de listas**: Cada scraper tiene su workflow programado por `cron` (con minutos escalonados para evitar colisiones de `git push`) que ejecuta el script y publica los `.m3u` usando la acción local `.github/actions/commit-and-push`.
- **Compilación Docker (GHCR)**: Workflows dedicados (`docker_m3u_stream_proxy.yml`, `docker_tvnow247_proxy.yml`, `docker_zicotv_token_extractor.yml`) compilan imágenes multi-arquitectura (`linux/amd64`, `linux/arm64`) y las publican en `ghcr.io` cuando hay cambios en su carpeta.

### 3. Contenedores y Microproxies
- **`tvnow247_proxy/`**: Servidor FastAPI (`proxy_server.py`) con ventana deslizante HLS, precarga en RAM de segmentos MPEG-TS, desofuscador (`deobfuscator.py`), microproxy ZicoTV (`zicotv_proxy.py`), microproxy DaddyLiveHD (`daddylive_proxy.py`) y reproductor web Hls.js integrado con filtros por fuente (`TVNow247`, `ZicoTV`, `DaddyLive`).
- **`m3u_stream_proxy/`**: Servidor gestor de múltiples listas M3U (`server.py`, `playlist_manager.py`), escáner automático de repositorios GitHub (`github_scanner.py`), proxy CORS HLS (`cors_hls_proxy.py`), soporte AceStream (`acestream_proxy.py`) y ZicoTV (`zicotv_proxy.py`).
- **`zicotv_token_extractor/`**: Servicio auxiliar (`extractor.py`) para extracción y renovación de tokens de ZicoTV.
