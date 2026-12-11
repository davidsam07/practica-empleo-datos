"""Copia las tablas del informe de inserción laboral de la UA (PDF) a un CSV, sin limpiarlas.

¿Por qué Python y no Pentaho? Porque Pentaho Data Integration no tiene ningún paso que lea tablas
de un PDF, y el informe solo existe en PDF. Este script hace lo mínimo para que Pentaho lo pueda
leer: encuentra las tablas (páginas 3 a 5) y copia cada celda tal como está escrita. Toda la
limpieza (porcentajes como texto, "19 %", comas decimales, la errata "DOBEL GRADO", la fila del
total) se hace después en etl/ETL_INI_limpieza_informe_ua.ktr.

Solo hace dos cosas, y ninguna es limpiar, sino leer bien la tabla:
- la columna CENTRO es una celda combinada que ocupa varias filas, así que se copia en cada una
  de ellas, como haría "separar celdas" en una hoja de cálculo (una celda vacía que no está
  combinada se deja vacía);
- los saltos de línea dentro de una celda (el texto no cabía en la columna) pasan a ser espacios.

Uso (desde la raíz del proyecto, después de scripts/descargar_informe_ua.py):
    py scripts/extraer_tablas_informe_ua.py
"""

import csv
from pathlib import Path

import pymupdf

RAIZ = Path(__file__).resolve().parent.parent
PDF = RAIZ / "data" / "raw" / "ua" / "informe-insercion-laboral-grados-ua-2025.pdf"
SALIDA = RAIZ / "data" / "raw" / "ua" / "informe_ua_2025_tablas.csv"

# Las cabeceras del PDF ocupan varias líneas ("Meses que tardó en encontrar primer empleo
# remunerado (media)"), así que las cambiamos por nombres cortos, en el mismo orden.
COLUMNAS = ["pagina", "centro", "codigo_plan", "grado", "titulados_contactables", "muestra_teorica",
            "muestra_realizada", "error_muestral", "pct_mujeres", "pct_hombres", "meses_primer_empleo",
            "pct_empleo_o_estudios", "pct_recomendaria"]


def main():
    documento = pymupdf.open(PDF)
    filas = []
    centro = ""
    for numero, pagina in enumerate(documento, start=1):
        for tabla in pagina.find_tables().tables:
            contenido = tabla.extract()
            # La ficha técnica de la página 2 también es una tabla, pero solo nos interesan las de los grados
            if not contenido or len(contenido[0]) != len(COLUMNAS) - 1 or "ESTUDIOS DE GRADO" not in (contenido[0][2] or ""):
                continue
            for celdas in contenido[1:]:
                # None: la fila cae dentro de la celda combinada de arriba. "": la celda es suya, pero está vacía
                # (el doble grado C161 no dice su centro, así que se queda vacío)
                if celdas[0] is not None:
                    centro = celdas[0]
                celdas = [(c or "").replace("\n", " ") for c in celdas]
                filas.append([numero, centro.replace("\n", " ")] + celdas[1:])
    if len(filas) == 0:
        raise SystemExit("No se ha encontrado ninguna tabla de grados en el PDF")
    with SALIDA.open("w", encoding="utf-8", newline="") as fh:
        escritor = csv.writer(fh, delimiter=";")
        escritor.writerow(COLUMNAS)
        escritor.writerows(filas)
    print(f"{len(filas)} filas copiadas a {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
