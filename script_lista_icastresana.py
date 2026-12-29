import os
import sys
import time
import requests
import xml.etree.ElementTree as ET

# URLs de los archivos en GitHub
eventos_url = "https://raw.githubusercontent.com/Icastresana/lista1/main/eventos.m3u"
logos_url = "https://raw.githubusercontent.com/tutw/platinsport-m3u-updater/main/logos_icastresana.xml"
local_logos_path = "logos_icastresana.xml"

# Ruta de salida
output_path = "lista_icastresana.m3u"

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

def _get_retry_wait(response, attempt, backoff):
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(max(float(retry_after), 1.0), 60.0)
            except ValueError:
                pass
    return min(backoff * (2 ** (attempt - 1)), 60)

def download_file(url, description, max_retries=4, backoff=2, timeout=20, required=True):
    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(url, timeout=timeout)
            if response.status_code in RETRYABLE_STATUS_CODES:
                last_error = requests.HTTPError(
                    f"{response.status_code} Server Error: {response.reason} for url: {url}",
                    response=response,
                )
                if attempt < max_retries:
                    wait_time = _get_retry_wait(response, attempt, backoff)
                    print(
                        f"Error temporal al descargar {description} ({response.status_code} {response.reason}), "
                        f"reintentando en {wait_time:.0f}s ({attempt}/{max_retries})..."
                    )
                    time.sleep(wait_time)
                    continue
                break
            response.raise_for_status()
            return response.text
        except requests.HTTPError as e:
            last_error = e
            break
        except requests.RequestException as e:
            last_error = e
            if attempt < max_retries:
                wait_time = _get_retry_wait(None, attempt, backoff)
                print(
                    f"Error de red al descargar {description} ({e}), "
                    f"reintentando en {wait_time:.0f}s ({attempt}/{max_retries})..."
                )
                time.sleep(wait_time)
                continue
            break

    print(f"Error al descargar {description}: {last_error}")
    if required:
        sys.exit(1)
    return None

def parse_logos_xml(logos_content):
    try:
        root = ET.fromstring(logos_content)
        acestream_to_logo = {}
        for logo in root.findall("logo"):
            id_elem = logo.find("id")
            url_elem = logo.find("url")
            if id_elem is not None and id_elem.text and url_elem is not None and url_elem.text:
                acestream_id = id_elem.text.strip()
                logo_url = url_elem.text.strip()
                if acestream_id and logo_url:
                    acestream_to_logo[acestream_id] = logo_url
        return acestream_to_logo
    except ET.ParseError as e:
        print(f"Aviso: error al parsear logos_icastresana.xml: {e}")
        return {}

def process_eventos_m3u(eventos_content, acestream_to_logo):
    new_eventos_lines = []
    i = 0
    while i < len(eventos_content):
        line = eventos_content[i].strip()
        if line.startswith("#EXTINF:") and (i + 1 < len(eventos_content)):
            next_line = eventos_content[i + 1].strip()
            acestream_id = None
            if "acestream://" in next_line:
                acestream_id = next_line.split("acestream://")[1]
            elif "ace/getstream?id=" in next_line:
                acestream_id = next_line.split("ace/getstream?id=")[1]
            else:
                new_eventos_lines.append(line)
                i += 1
                continue

            if acestream_id and acestream_id in acestream_to_logo:
                logo_url = acestream_to_logo[acestream_id]
                print(f"Reemplazando logo para {acestream_id} -> {logo_url}")
                parts = line.split(",", 1)
                if len(parts) > 1:
                    new_extinf_line = f'{parts[0].split(" tvg-logo=")[0]} tvg-logo="{logo_url}",{parts[1]}'
                else:
                    new_extinf_line = line
                new_eventos_lines.append(new_extinf_line)
            else:
                new_eventos_lines.append(line)

            new_eventos_lines.append(next_line.replace('acestream://', 'http://127.0.0.1:6878/ace/getstream?id='))
            i += 2
        else:
            new_eventos_lines.append(line)
            i += 1
    return new_eventos_lines

def load_local_logos(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            print(f"Usando archivo local de respaldo: {path}")
            return f.read()
    except OSError as e:
        print(f"Aviso: no se pudo leer {path}: {e}")
        return None

def main():
    print("Descargando archivos...")
    eventos_content = download_file(eventos_url, "eventos.m3u", required=True).splitlines()
    logos_content = download_file(logos_url, "logos_icastresana.xml", required=False)

    if logos_content is None:
        logos_content = load_local_logos(local_logos_path)

    if logos_content is not None:
        print("Parseando logos_icastresana.xml...")
        acestream_to_logo = parse_logos_xml(logos_content)
    else:
        print("Aviso: no se pudieron obtener logos; se continuará sin reemplazar logos.")
        acestream_to_logo = {}

    print("Procesando eventos.m3u...")
    new_eventos_lines = process_eventos_m3u(eventos_content, acestream_to_logo)

    print(f"Guardando archivo actualizado como {output_path}...")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(new_eventos_lines) + "\n")

    print(f"Archivo actualizado guardado como {output_path}")

if __name__ == "__main__":
    main()
