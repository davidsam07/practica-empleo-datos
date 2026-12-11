"""Crea la tabla que traduce los códigos de ámbito de QEDU a los ámbitos de UNIVbase y a su
campo amplio ISCED-F 2013.

El problema: QEDU usa códigos de tres cifras (480, 721...) y UNIVbase usa nombres (Informática,
Medicina...). No damos por hecho que «480» sea «Informática» porque lo parezca: lo comprobamos
con los datos. QEDU publica la media nacional de cada ámbito para la promoción 2019-2020 a los
4 años (data/raw/qedu/ambitos/), y esa base media de cotización tiene que ser la misma que la de
UNIVbase para el mismo ámbito, promoción y momento. Si coincide, la pareja es buena.

Salida: data/reference/equivalencias_ambitos_qedu_univbase.csv

Uso (desde la raíz del proyecto):
    py scripts/construir_equivalencias_ambitos.py
"""

import csv
import gzip
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
QEDU = RAIZ / "data" / "raw" / "qedu" / "ambitos"
UNIVBASE = RAIZ / "data" / "raw" / "univbase"
SALIDA = RAIZ / "data" / "reference" / "equivalencias_ambitos_qedu_univbase.csv"
PROMOCION, MOMENTO = "2019-2020", "4 años"
TOLERANCIA = 0.015  # un poco de margen: las dos fuentes redondean a céntimos


def numero(v):
    v = v.replace(" ", "").replace("\xa0", "").replace(" ", "").replace("€", "").replace("%", "")
    if "," in v:
        v = v.replace(".", "").replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def univbase_nacional(carpeta, fichero, columna_indicador, indicador):
    """Valor de toda España (todas las universidades) de cada ámbito, para la promoción y el momento fijados."""
    valores, campos, campo_actual = {}, {}, None
    with gzip.open(UNIVBASE / carpeta / fichero, "rt", encoding="utf-8-sig") as fh:
        lector = csv.DictReader(fh, delimiter=";")
        for fila in lector:
            if (fila["Tipo de universidad"], fila["Modalidad de la universidad"]) != ("Total", "Total"):
                continue
            if (fila["Años después de egresar"], fila["Sexo"], fila["Periodo"]) != (MOMENTO, "Ambos sexos", PROMOCION):
                continue
            if fila[columna_indicador] != indicador:
                continue
            ambito = fila["Ámbito de estudio"]
            valores[ambito] = numero(fila["Total"])
    # El campo ISCED-F de un ámbito es la última cabecera "NN - Nombre" que aparece antes que él en la fuente
    for ambito in valores:
        if ambito[:2].isdigit() and " - " in ambito:
            campo_actual = ambito.split(" - ", 1)
        elif ambito != "Todos los ámbitos" and campo_actual:
            campos[ambito] = campo_actual
    return valores, campos


def main():
    base, campos = univbase_nacional("GRADO_BCM", "px_afil_grado_bcm_ambito_sexo_tot.csv.gz", "Indicador", "BCM Anual")
    tasa_media, _ = univbase_nacional("GRADO_TASAAFIL", "px_afil_grado_tasaafil_ambito_sexo_tot.csv.gz",
                                      "Indicador", "Tasa de afiliación media")
    filas = []
    for fichero in sorted(QEDU.glob("*_G.json")):
        codigo = fichero.name.split("_")[0]
        if codigo == "000":  # el 000 es la media de todos los ámbitos, no un ámbito: se salta
            continue
        datos = json.loads(fichero.read_text(encoding="utf-8"))
        total = next(x for x in datos if x["sexo"] == "Ambos sexos")
        base_qedu, tasa_qedu = numero(total["baseMedia"]), numero(total["tasaAfiliacion"])
        candidatos = [a for a, v in base.items()
                      if a in campos and v is not None and abs(v - base_qedu) < TOLERANCIA]
        if len(candidatos) != 1:
            raise SystemExit(f"El ámbito {codigo} no tiene una única correspondencia: {candidatos}")
        ambito = candidatos[0]
        campo_codigo, campo_nombre = campos[ambito]
        tasa_ok = abs(tasa_media[ambito] - tasa_qedu) < TOLERANCIA
        filas.append({
            "codigo_ambito_qedu": codigo,
            "ambito_univbase": ambito,
            "campo_isced_codigo": campo_codigo,
            "campo_isced_nombre": campo_nombre,
            "base_media_qedu": f"{base_qedu:.2f}",
            "base_media_univbase": f"{base[ambito]:.2f}",
            "tasa_qedu": f"{tasa_qedu:.2f}",
            "tasa_media_univbase": f"{tasa_media[ambito]:.2f}",
            "comprobacion": "base y tasa media coinciden" if tasa_ok else "coincide la base",
        })
    with SALIDA.open("w", encoding="utf-8", newline="") as fh:
        escritor = csv.DictWriter(fh, fieldnames=list(filas[0]), delimiter=";")
        escritor.writeheader()
        escritor.writerows(filas)
    print(f"{len(filas)} ámbitos de QEDU con su ámbito de UNIVbase en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
