---
name: docker-proxies
description: >-
  Guía para modificar y mantener los contenedores Docker de proxy IPTV:
  tvnow247_proxy, m3u_stream_proxy y zicotv_token_extractor. Usar al añadir
  fuentes, endpoints FastAPI, botones en la interfaz web o editar Dockerfiles.
---

# Contenedores y Proxies Docker

## Servicios Disponibles

### 1. `tvnow247_proxy/`
- **Entrada**: `proxy_server.py` (FastAPI + Uvicorn en puerto `8080`).
- **Módulos**:
  - `deobfuscator.py`: Decodificación de tokens y segmentos TVNow247.
  - `zicotv_proxy.py`: Microproxy ZicoTV (`/zico/*`).
  - `daddylive_proxy.py`: Microproxy DaddyLiveHD (`/dlhd/*`, con fallback a `lista_daddylive.m3u` en GitHub).
- **Interfaz Web (`render_pro_web_player` en `proxy_server.py`)**:
  - **Atención**: Es un f-string de Python; todo `{` / `}` de CSS o JS debe escribirse doble (`{{` / `}}`).
  - Los botones de fuente están en `.filter-tabs` (`ALL`, `TVNOW`, `ZICO`, `DLHD`, etc.).
  - `renderChannelList` limita a 500 nodos DOM para no ralentizar el navegador con catálogos grandes.

### 2. `m3u_stream_proxy/`
- **Entrada**: `server.py` (FastAPI).
- Consume listas M3U remotas desde GitHub (`data/sources.json`, `data/github_repos.json`) mediante `github_scanner.py` y `playlist_manager.py`.
- Incluye `cors_hls_proxy.py`, `acestream_proxy.py` y `zicotv_proxy.py`.

### 3. `zicotv_token_extractor/`
- Extractor independiente (`extractor.py`) con `Dockerfile` y `docker-compose.yml`.

## Checklist al Modificar un Contenedor
1. Si creas un archivo `.py` nuevo, añádelo al `COPY` del `Dockerfile` correspondiente.
2. Verifica sintaxis antes de terminar:
   ```bash
   python3 -m py_compile tvnow247_proxy/*.py
   ```
3. Recuerda que el `push` a `main` dispara automáticamente la compilación de la imagen en GHCR mediante `.github/workflows/docker_*.yml`.
