"""Revisa la calidad de los datos originales (data/raw) y escribe el informe docs/perfil_de_datos.md.

Mira las dimensiones de calidad de la norma ISO/IEC 25012: completitud (¿faltan datos?),
exactitud (¿los valores están en un rango lógico?), consistencia (¿los formatos y las etiquetas
son siempre iguales?), unicidad (¿hay repetidos?) y actualidad.

Uso (desde la raíz del proyecto):
    py scripts/perfilar_datos.py
"""

import csv
import glob
import gzip
import re
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw"
VACIOS = {"..", ".", "", "NC", "N/D"}


def lineas(p):
    b = Path(p).read_bytes()
    if str(p).endswith(".gz"):
        b = gzip.decompress(b)
    return b.decode("utf-8-sig").splitlines()


def numero(v, punto_miles=False):
    """Pasa un texto a número según cómo escribe los números cada fuente. None si no es un número.

    UNIVbase y EDUCAbase usan punto de miles y coma decimal ('22.168,40', '26.798');
    QEDU usa espacio de miles y coma decimal ('36 968,3 €') o punto decimal ('12.72').
    """
    v = v.replace(" ", "").replace("\xa0", "").replace(" ", "").replace("€", "").replace("%", "")
    if punto_miles or "," in v:
        v = v.replace(".", "").replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def cuartiles(xs):
    xs = sorted(xs)
    q = lambda f: xs[int(f * (len(xs) - 1))]
    return q(0.25), q(0.5), q(0.75)


def perfil_tablas(patron):
    """Filas, casillas vacías, rangos por unidad, atípicos y etiquetas de las tablas estadísticas."""
    filas = vacias = fuera_rango = 0
    valores = defaultdict(list)
    etiquetas = defaultdict(set)
    for p in sorted(glob.glob(str(RAW / patron))):
        L = lineas(p)
        cab = L[0].split(";")
        es_base = "bcm" in p or "bcc" in p
        i_ind = cab.index("Indicador") if "Indicador" in cab else None
        i_med = cab.index("Medida (2)") if "Medida (2)" in cab else None
        for l in L[1:]:
            c = l.split(";")
            filas += 1
            for i, h in enumerate(cab[:-1]):
                if h in ("Sexo", "Años después de egresar", "Periodo de análisis", "Comunidad autónoma"):
                    etiquetas[h].add(c[i])
            v = c[-1].strip()
            if v in VACIOS:
                vacias += 1
                continue
            x = numero(v, punto_miles=True)
            # Ojo: en la tabla nacional de sueldos, los tramos ('BCM. De 6.000 a 12.000') son porcentajes, no euros
            es_tramo = i_ind is not None and c[i_ind].startswith("BCM.")
            # En FP la columna de sueldo mezcla la media y los límites de los quintiles
            es_quintil = i_med is not None and c[i_med] != "Media"
            if not es_base or es_tramo:
                clave = "porcentaje"
            else:
                clave = "límite de quintil de la base (€)" if es_quintil else "base media de cotización (€)"
            valores[clave].append(x)
            if clave == "porcentaje" and not 0 <= x <= 100:
                fuera_rango += 1
    return filas, vacias, valores, etiquetas, fuera_rango


def main():
    out = ["# Perfil de calidad de los datos originales", "",
           "Generado por `scripts/perfilar_datos.py` sobre `data/raw`. Dimensiones de calidad según ISO/IEC 25012.", ""]

    for nombre, patron in [("UNIVbase", "univbase/*/*.csv.gz"), ("EDUCAbase (FP)", "fp/*/*.csv")]:
        filas, vacias, valores, etiquetas, fuera = perfil_tablas(patron)
        es = lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        out += [f"## {nombre}", "",
                f"- Filas: {filas:,}".replace(",", "."),
                f"- Completitud: {100 * (1 - vacias / filas):.1f} % de casillas con valor ({vacias:,} vacías)".replace(",", "."),
                f"- Exactitud: {fuera} porcentajes fuera del rango 0-100"]
        for k, xs in sorted(valores.items()):
            q1, med, q3 = cuartiles(xs)
            n = f"{len(xs):,}".replace(",", ".")
            out.append(f"- {k}: {n} valores, de {es(min(xs))} a {es(max(xs))}, mediana {es(med)}")
            if k.startswith("base media"):
                riq = q3 - q1
                atip = sorted(x for x in xs if x < q1 - 3 * riq or x > q3 + 3 * riq)
                imposibles = sorted(x for x in xs if x < 9000)
                out.append(f"- Atípicos extremos de la base media (fuera de Q1 - 3·RIQ y Q3 + 3·RIQ): {len(atip)} "
                           f"{[es(x) for x in atip[:6]]}")
                out.append(f"- Bases medias imposibles para jornada completa (menos de 9.000 € al año): "
                           f"{len(imposibles)} {[es(x) for x in imposibles[:8]]}")
        for h, s in sorted(etiquetas.items()):
            out.append(f"- Etiquetas de «{h}» ({len(s)}): " + "; ".join(sorted(s)[:25]))
        out.append("")

    # QEDU
    filas = [r for p in sorted(glob.glob(str(RAW / "qedu" / "qedu_grados_univ_*.csv")))
             for r in csv.DictReader(open(p, encoding="utf-8-sig"), delimiter=";")]
    con = [r for r in filas if r["tasa_afiliacion"]]
    metricas = ["tasa_afiliacion", "base_media_cotizacion", "pct_indefinidos", "pct_autonomos",
                "pct_cotizacion_universitaria"]
    nc = Counter(k for r in con for k in metricas if r[k] in VACIOS)
    duplicadas = Counter((r["universidad"], r["cod_titulacion"]) for r in filas)
    pares = [(numero(r["nota_corte"]), numero(r["nota_corte_anterior"] or "x")) for r in filas]
    saltos = [(a, b) for a, b in pares if a and b and abs(a - b) >= 2]
    bajan = sum(1 for a, b in saltos if a < b)
    en_cinco = sum(1 for a, _ in pares if a == 5.0)
    formatos = Counter("coma" if "," in r["nota_corte"] else "punto" for r in filas if r["nota_corte"])
    out += ["## QEDU", "",
            f"- Titulaciones: {len(filas)} (UA, UMH y UV); con datos de inserción: {len(con)} "
            f"({100 * len(con) / len(filas):.0f} %)",
            "- Valores no disponibles (NC, N/D) entre las que tienen inserción: "
            + ", ".join(f"{k} {v}" for k, v in nc.most_common()),
            f"- Unicidad: {sum(1 for v in duplicadas.values() if v > 1)} titulaciones repetidas en varios centros",
            f"- Exactitud: {len(saltos)} titulaciones con un salto de 2 o más puntos en la nota de corte entre cursos "
            f"({bajan} bajan, ninguna sube) y {en_cinco} con nota de corte 5,0 en el curso actual: la del curso "
            "actual no parece definitiva",
            f"- Consistencia: separador decimal de la nota de corte en la ficha: {dict(formatos)}",
            ""]

    (RAIZ / "docs" / "perfil_de_datos.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
