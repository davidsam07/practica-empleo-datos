"""Saca de QEDU los datos de empleo de cada titulación de una universidad.

QEDU es la web del Ministerio de Ciencia, Innovación y Universidades para elegir carrera. No tiene
una API oficial, así que usamos el mismo servicio JSON que usa su propia web
(https://www.ciencia.gob.es/qedu.html). Como puede cambiar sin avisar, cada respuesta se guarda
tal cual en data/raw/qedu/: si el servicio deja de funcionar, la extracción se puede repetir
igual con lo que hay guardado.

Uso (desde la raíz del proyecto):
    py scripts/extraer_qedu.py                 # Universidad de Alicante (código 001)
    py scripts/extraer_qedu.py --univ 055      # Universidad Miguel Hernández
"""

import argparse
import csv
import json
import time
from pathlib import Path

import requests

URL = "https://www.ciencia.gob.es/home/qedu/main/zona02/0"
RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw" / "qedu"


def nueva_sesion():
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (practica universitaria de datos abiertos)",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.ciencia.gob.es/qedu.html",
    })
    return s


def consultar(sesion, datos, destino, pausa):
    """Hace una petición al servicio y guarda la respuesta tal cual en destino."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    r = sesion.post(URL, data=datos, timeout=60)
    r.raise_for_status()
    destino.write_bytes(r.content)
    time.sleep(pausa)  # una pausa entre peticiones, para no saturar el servidor del ministerio
    texto = r.content.decode("utf-8").strip()
    return json.loads(texto) if texto else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--univ", default="001", help="código QEDU de la universidad (001 = Alicante)")
    ap.add_argument("--pausa", type=float, default=0.5, help="segundos entre peticiones")
    args = ap.parse_args()
    s = nueva_sesion()

    # 1. Todas las titulaciones de grado y doble grado de España
    catalogo = consultar(
        s,
        {"action": "tarjeta", "offset": "0", "consulta": "Grado",
         "niveles": "'GRADO','GRADOD'", "ambitos": ""},
        RAW / "catalogo_grados.json", args.pausa,
    )
    titulaciones = [t for t in catalogo if t["codUniv"] == args.univ]
    print(f"Catálogo: {len(catalogo)} titulaciones; universidad {args.univ}: {len(titulaciones)}")

    filas, ambitos = [], set()
    for i, t in enumerate(titulaciones, 1):
        clave = f"{t['codTitula']}_{t['codCentro']}"
        # 2. Ficha de la titulación (nota de corte, plazas, créditos, ámbito...)
        det = consultar(
            s,
            {"action": "detalle", "codTit": t["codTitula"],
             "codCentro": t["codCentro"], "codUniv": t["codUniv"]},
            RAW / "detalle" / f"{clave}.json", args.pausa,
        ) or {}
        ambito = (det.get("ambito") or "").split(",")[0]
        # 3. Inserción laboral de la titulación
        ins = consultar(
            s,
            {"action": "detalleIn", "codTit": t["codTitula"], "codCentro": t["codCentro"],
             "codUniv": t["codUniv"], "nivel": t["nivel"], "ambito": ambito},
            RAW / "insercion" / f"{clave}.json", args.pausa,
        ) or {}
        if ambito:
            ambitos.add((ambito, "G"))
        print(f"  [{i}/{len(titulaciones)}] {t['titulacion']}: "
              f"{'con' if ins else 'SIN'} datos de inserción")

        # Los valores se guardan tal y como llegan: limpiarlos es trabajo de Pentaho
        filas.append({
            "cod_titulacion": t["codTitula"],
            "titulacion": t["titulacion"],
            "nivel": t["nivel"],
            "universidad": t["nombreUniversidad"],
            "cod_centro": t["codCentro"],
            "centro": t["nombreCentro"],
            "provincia": t["provincia"],
            "curso": det.get("anioActual", t.get("anio", "")),
            "ambito": det.get("ambito", ""),
            "nota_corte": det.get("notaCorte", t.get("notaCorte", "")),
            "nota_corte_anterior": det.get("notaCorteAnt", ""),
            "nota_admision": det.get("notaAdmision", ""),
            "plazas": det.get("plazas", ""),
            "creditos": det.get("creditos", ""),
            "precio_credito": det.get("precio", ""),
            "modalidad": det.get("modalidad", ""),
            "tasa_afiliacion": ins.get("tasaAfiliacion", ""),
            "base_media_cotizacion": ins.get("baseMedia", ""),
            "pct_indefinidos": ins.get("porcentajeIndefinidos", ""),
            "pct_autonomos": ins.get("porcentajeAutonomos", ""),
            "pct_cotizacion_universitaria": ins.get("porcentajeCotizacion", ""),
        })

    # 4. Medias nacionales por ámbito y sexo (000 = todos los grados), para comparar
    for ambito, nivel in sorted(ambitos | {("000", "G")}):
        consultar(s, {"action": "detalleAmb", "ambito": ambito, "nivel": nivel},
                  RAW / "ambitos" / f"{ambito}_{nivel}.json", args.pausa)

    salida = RAW / f"qedu_grados_univ_{args.univ}.csv"
    with salida.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]), delimiter=";")
        w.writeheader()
        w.writerows(filas)
    con_datos = sum(1 for f in filas if f["tasa_afiliacion"])
    print(f"\n{len(filas)} titulaciones guardadas en {salida.name}; "
          f"{con_datos} con datos de inserción laboral")


if __name__ == "__main__":
    main()
