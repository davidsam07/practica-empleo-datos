"""Descarga de EDUCAbase (Ministerio de Educación, FP y Deportes) las tablas de la estadística
de inserción laboral de las personas que terminan FP.

Para cada carpeta lee el índice de tablas que publica el ministerio y baja el CSV de cada una,
sin tocarlo, a data/raw/fp/<carpeta>/. También crea data/raw/fp/indice_tablas.csv con el título,
la URL y la fecha de descarga de cada tabla, para saber siempre de dónde sale cada fichero.

Carpetas: afil (afiliación), bcc (bases de cotización) e indef (contratos indefinidos).
Niveles: 1 = grado básico, 2 = grado medio y 3 = grado superior.

Uso (desde la raíz del proyecto):
    py scripts/descargar_fp.py                     # grado medio y superior
    py scripts/descargar_fp.py --niveles 1 2 3     # también grado básico
"""

import argparse
import csv
import re
import time
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import requests

INDICE = "https://estadisticas.educacion.gob.es/EducaDynPx/educabase/index.htm"
CSV_URL = ("https://estadisticas.educacion.gob.es/EducaJaxiPx/files/_px/es/csv_bdsc/"
           "laborales/insercion/{carpeta}/l0/{tabla}.csv_bdsc")
CARPETAS = ["afil", "bcc", "indef"]
RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw" / "fp"


class EnlacesTablas(HTMLParser):
    """Va recogiendo (tabla, título) de cada enlace a un fichero .px del índice."""

    def __init__(self):
        super().__init__()
        self.tablas, self._actual, self._texto = {}, None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            m = re.search(r"file=([a-z]+_\d+_\d+)\.px", dict(attrs).get("href") or "")
            self._actual, self._texto = (m.group(1) if m else None), []

    def handle_data(self, data):
        if self._actual:
            self._texto.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._actual:
            titulo = " ".join("".join(self._texto).split())
            if titulo:
                self.tablas[self._actual] = titulo
            self._actual = None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--niveles", nargs="+", default=["2", "3"], help="1 básico, 2 medio, 3 superior")
    ap.add_argument("--pausa", type=float, default=0.5, help="segundos entre peticiones")
    args = ap.parse_args()
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (practica universitaria de datos abiertos)"

    indice = []
    for carpeta in CARPETAS:
        r = s.get(INDICE, params={"type": "pcaxis", "path": f"/laborales/insercion/{carpeta}",
                                  "file": "pcaxis"}, timeout=60)
        r.raise_for_status()
        parser = EnlacesTablas()
        parser.feed(r.text)
        for tabla, titulo in sorted(parser.tablas.items()):
            nivel = tabla.split("_")[1]
            if nivel not in args.niveles:
                continue
            url = CSV_URL.format(carpeta=carpeta, tabla=tabla)
            destino = RAW / carpeta / f"{tabla}.csv"
            destino.parent.mkdir(parents=True, exist_ok=True)
            # El servidor dice que manda ISO-8859-15, pero en realidad manda UTF-8 con BOM: guardamos los bytes tal cual
            d = s.get(url, params={"nocab": "1"}, timeout=120)
            d.raise_for_status()
            destino.write_bytes(d.content)
            print(f"  {tabla}: {len(d.content) / 1024:.0f} KB  {titulo[:70]}")
            indice.append({"tabla": tabla, "carpeta": carpeta, "nivel": nivel, "titulo": titulo,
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
