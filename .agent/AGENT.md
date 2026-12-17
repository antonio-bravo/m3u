# AGENT.md — Guía del Repositorio `m3u`

Este archivo define las reglas operativas y convenciones para cualquier agente que trabaje en este repositorio.

## 1. Idioma y Comunicación
- Responder siempre en **español** salvo que el usuario escriba en otro idioma.
- Ser conciso y directo; enlazar archivos modificados con rutas clicables (`file://...`).
- Reportar únicamente resultados, símbolos y salidas de comandos verificados tras la última edición.

## 2. Uso Eficiente del Contexto (Skills)
Para ahorrar tokens y evitar leer archivos innecesariamente largos (como `proxy_server.py` o listas `.m3u` de miles de líneas), consulta primero el skill correspondiente en `.agent/skills/`:
- **Scrapers Python (`script_*.py`)**: `.agent/skills/m3u-scrapers/SKILL.md`
- **GitHub Actions y Workflows**: `.agent/skills/github-workflows/SKILL.md`
- **Contenedores Docker y Proxies (`tvnow247_proxy`, `m3u_stream_proxy`, `zicotv_token_extractor`)**: `.agent/skills/docker-proxies/SKILL.md`

> **Regla de oro**: No leas archivos `.m3u` completos ni archivos `.py` de >500 líneas sin localizar primero con `grep` la sección exacta.

## 3. Convenciones del Código
- **Scrapers (`script_*.py`)**:
  - Salida estándar `#EXTM3U` con `#EXTINF:-1 tvg-id="..." tvg-name="..." tvg-logo="..." group-title="...",Nombre`.
  - Manejo explícito de errores HTTP (403/429/Cloudflare), cabeceras de navegador (`User-Agent`, `Referer`, `Sec-Fetch-*`) y fallbacks de dominio.
  - Salir con `sys.exit(1)` si no se recupera ningún canal para que GitHub Actions detecte el fallo.
- **Proxies FastAPI (`tvnow247_proxy/`, `m3u_stream_proxy/`)**:
  - El reproductor web en `tvnow247_proxy/proxy_server.py` usa un f-string de Python: cualquier `{` o `}` de CSS/JS debe ir escapado como `{{` y `}}`.
  - Al añadir un nuevo módulo `.py` en un servicio Docker, actualizar siempre el `COPY` en su `Dockerfile`.

## 4. Verificación Obligatoria
- Tras editar archivos Python: ejecutar `python3 -m py_compile <archivo.py>`.
- Tras editar scrapers: ejecutar el script (si la red local lo permite; tener en cuenta posibles bloqueos DPI de ISP en España para ciertos dominios) y comprobar la generación de `.m3u`.
- Tras editar workflows YAML: verificar sintaxis y que no haya colisiones de cron.
