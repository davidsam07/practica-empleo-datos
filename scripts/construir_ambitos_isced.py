"""Crea data/reference/ambitos_univbase_isced.csv: la jerarquía de estudios de UNIVbase.

UNIVbase publica los estudios como una lista con sangría: primero "Todos los ámbitos", después
cada campo amplio ISCED-F 2013 ("06 - Informática") y debajo sus ámbitos ("Informática"). O sea,
a qué campo pertenece un ámbito solo se sabe por el orden de las filas. Pentaho pierde ese orden
al agrupar, así que guardamos la jerarquía una vez como tabla de referencia. También le añadimos
el código de ámbito que usa QEDU, sacado de data/reference/equivalencias_ambitos_qedu_univbase.csv
(que está comprobado con los datos).

Uso (desde la raíz del proyecto):
    py scripts/construir_ambitos_isced.py
"""

import csv
import gzip
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TABLA = RAIZ / "data" / "raw" / "univbase" / "GRADO_TASAAFIL" / "px_afil_grado_tasaafil_ambito_sexo_tot.csv.gz"
QEDU = RAIZ / "data" / "reference" / "equivalencias_ambitos_qedu_univbase.csv"
SALIDA = RAIZ / "data" / "reference" / "ambitos_univbase_isced.csv"


def main():
    with QEDU.open(encoding="utf-8") as fh:
        codigos_qedu = {f["ambito_univbase"]: f["codigo_ambito_qedu"] for f in csv.DictReader(fh, delimiter=";")}
    orden = []
    with gzip.open(TABLA, "rt", encoding="utf-8-sig") as fh:
        for fila in csv.DictReader(fh, delimiter=";"):
            if fila["Ámbito de estudio"] not in orden:
                orden.append(fila["Ámbito de estudio"])
    filas, campo = [], ("", "")
    for ambito in orden:
        if ambito == "Todos los ámbitos":
            filas.append([ambito, "Todos", ambito, "", "", ""])
        elif ambito[:2].isdigit() and " - " in ambito:
            campo = tuple(ambito.split(" - ", 1))
            filas.append([ambito, "Campo ISCED-F", campo[1], campo[0], campo[1], ""])
        else:
            filas.append([ambito, "Ámbito", ambito, campo[0], campo[1], codigos_qedu.get(ambito, "")])
    with SALIDA.open("w", encoding="utf-8", newline="") as fh:
        escritor = csv.writer(fh, delimiter=";")
        escritor.writerow(["ambito_univbase", "nivel_jerarquia", "nombre", "campo_isced_codigo", "campo_isced_nombre",
                           "codigo_ambito_qedu"])
        escritor.writerows(filas)
    print(f"{len(filas)} filas: {sum(f[1] == 'Campo ISCED-F' for f in filas)} campos y {sum(f[1] == 'Ámbito' for f in filas)} ámbitos")


if __name__ == "__main__":
    main()
