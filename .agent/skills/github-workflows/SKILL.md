---
name: github-workflows
description: >-
  Guía para mantener y corregir workflows de GitHub Actions en .github/workflows/
  (actualización horaria de listas M3U, Playwright en Ubuntu y publicación Docker en GHCR).
  Usar cuando falle un workflow en Actions o al programar un nuevo cron.
---

# GitHub Workflows (`.github/workflows/`)

## Tipos de Workflows
1. **Scrapers de listas (`actualizar_lista_*.yml`, `update_*.yml`)**:
   - Ejecutan `python script_<fuente>.py` bajo `cron` (asignar un minuto libre para evitar colisiones de push simultáneos).
   - Suben cambios con la acción local `./.github/actions/commit-and-push`.
   - Algunos usan `fscarmen/warp-on-actions` (ej. `actualizar_lista_ppv.yml`) para evitar geobloqueos.

2. **Imágenes Docker (`docker_*.yml`)**:
   - Disparados en `push` a `main`/`master` cuando cambian archivos dentro de su carpeta (`tvnow247_proxy/**`, `m3u_stream_proxy/**`, `zicotv_token_extractor/**`).
   - Publican imágenes multi-arch (`linux/amd64,linux/arm64`) en `ghcr.io`.

## Problemas Conocidos y Soluciones
- **Playwright `--with-deps` falla con `403 Forbidden` en `packages.microsoft.com` (`ubuntu-latest` / 26.04)**:
  Limpiar los repositorios de Microsoft en `/etc/apt/sources.list.d/` antes de instalar dependencias de Chromium:
  ```bash
  for f in /etc/apt/sources.list.d/*; do
    if grep -q "packages.microsoft.com" "$f" 2>/dev/null; then
      sudo rm -f "$f"
    fi
  done
  ```
- **Dependencias faltantes**: Asegurar que el paso `pip install` incluya exactamente las librerías importadas por el script (`requests`, `cloudscraper`, `curl_cffi`, `playwright`, `beautifulsoup4`, etc.).
