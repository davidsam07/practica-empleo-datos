"""Descarga de UNIVbase (Ministerio de Ciencia, Innovación y Universidades) las tablas de la
estadística de afiliación a la Seguridad Social de los titulados de grado.

Para cada indicador baja, sin tocarla, la tabla por ámbito de estudio y sexo en tres niveles:
toda España (_tot), comunidad autónoma (_ca) y universidad (_univ). Los CSV se guardan
comprimidos con gzip en data/raw/univbase/<carpeta>/. ¿Por qué comprimidos? Porque cada tabla
trae todas las combinaciones posibles de sus dimensiones y, sin comprimir, entre todas pasan de
300 MB. El contenido no cambia, y Pentaho los lee así directamente (paso Text file input con
compresión GZip). También crea data/raw/univbase/indice_tablas.csv con el título, la URL y la fecha.

Indicadores: GRADO_TASAAFIL (tasa de afiliación), GRADO_BCM (base media de cotización) y
GRADO_TCONTRATO (tipo de contrato).

Uso (desde la raíz del proyecto):
    py scripts/descargar_univbase.py
"""

import argparse
import csv
import gzip
import html
import re
import time
from datetime import date
from pathlib import Path

import requests

INDICE = "https://estadisticas.ciencia.gob.es/dynPx/inebase/index.htm"
CSV_URL = ("https://estadisticas.ciencia.gob.es/jaxiPx/files/_px/es/csv_bdsc/"
           "Universitaria/AFIL/{carpeta}/l0/{tabla}.csv_bdsc")
CARPETAS = ["GRADO_TASAAFIL", "GRADO_BCM", "GRADO_TCONTRATO"]
NIVELES = ["tot", "ca", "univ"]
RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw" / "univbase"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pausa", type=float, default=1.0, help="segundos entre descargas")
    args = ap.parse_args()
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (practica universitaria de datos abiertos)"

    indice = []
    for carpeta in CARPETAS:
        r = s.get(INDICE, params={"type": "pcaxis", "path": f"/Universitaria/AFIL/{carpeta}/",
                                  "file": "pcaxis", "l": "s0"}, timeout=60)
        r.raise_for_status()
        titulos = {f: " ".join(html.unescape(t).split())
                   for f, t in re.findall(r"file=(\w+)\.px[^>]*>([^<]+)<", r.text)}
        for nivel in NIVELES:
            tabla = next((f for f in titulos if f.endswith(f"_ambito_sexo_{nivel}")), None)
            if tabla is None:
                print(f"  {carpeta}: no hay tabla por ámbito y sexo de nivel {nivel}")
                continue
            url = CSV_URL.format(carpeta=carpeta, tabla=tabla)
            d = s.get(url, params={"nocab": "1"}, timeout=300)
            d.raise_for_status()
            destino = RAW / carpeta / f"{tabla}.csv.gz"
            destino.parent.mkdir(parents=True, exist_ok=True)
            # El contenido va tal cual, solo comprimido: limpiar es cosa de Pentaho
            destino.write_bytes(gzip.compress(d.content))
            print(f"  {tabla}: {len(d.content) / 1024 / 1024:.1f} MB "
                  f"({destino.stat().st_size / 1024 / 1024:.1f} MB comprimido)")
            indice.append({"tabla": tabla, "carpeta": carpeta, "nivel": nivel,
                           "titulo": titulos[tabla], "fichero": f"{carpeta}/{destino.name}",
                           "url": url + "?nocab=1", "bytes": len(d.content),
                           "fecha_descarga": date.today().isoformat()})
            time.sleep(args.pausa)

    with (RAW / "indice_tablas.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(indice[0]), delimiter=";")
        w.writeheader()
        w.writerows(indice)
    total = sum(t["bytes"] for t in indice) / 1024 / 1024
    print(f"\n{len(indice)} tablas descargadas ({total:.1f} MB) en {RAW.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
