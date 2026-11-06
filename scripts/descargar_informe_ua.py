"""Descarga el informe de inserción laboral de grados de la UA (2025).

El informe no tiene una licencia abierta explícita, así que el PDF no se publica
en el repositorio (está en .gitignore): se descarga de la web de la UA con este
script y solo se publican los datos extraídos, citando la fuente.

Uso (desde la raíz del proyecto):
    py scripts/descargar_informe_ua.py
"""

from pathlib import Path

import requests

URL = "https://utc.ua.es/it/documentos/observatorio-medida/informe-insercion-laboral-grados-ua-2025-web.pdf"
DESTINO = Path(__file__).resolve().parent.parent / "data" / "raw" / "ua" / "informe-insercion-laboral-grados-ua-2025.pdf"


def main():
    r = requests.get(URL, timeout=120, headers={"User-Agent": "Mozilla/5.0 (practica universitaria de datos abiertos)"})
    r.raise_for_status()
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_bytes(r.content)
    print(f"Descargado {DESTINO.name} ({len(r.content) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
