"""Métrica M4 (fidelidad): ¿las cifras del almacén son las mismas que las de las fuentes?

Elige 50 cifras del almacén al azar y, para cada una, busca la misma combinación (estudio,
universidad o territorio, sexo, promoción y años desde que acabaron) en data/raw. Allí lee el
número tal como lo escribe la fuente, sin pasar por el ETL; lo único que hace es entender su
formato ("36 968,3 €", "81,59%", "14.369", "19 %"). La muestra se reparte entre las cuatro
fuentes y usa una semilla fija, así que siempre salen las mismas cifras.

El resultado va a docs/fidelidad_m4.md, con las 50 comparaciones. Lo que buscamos: 0 diferencias.
Con --prueba suma 0,01 a cada cifra del almacén, para comprobar que el script sí detecta los errores.
Necesita el contenedor de docker compose en marcha.
Uso: py scripts/comprobar_fidelidad.py [--prueba]
"""
import csv
import gzip
import random
import re
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw"
SEMILLA = 2026
CUOTAS = {"QEDU": 10, "UNIVbase, universidad": 10, "UNIVbase, España": 5, "UNIVbase, comunidad": 5,
          "EDUCAbase, familia": 8, "EDUCAbase, comunidad": 2, "Encuesta de la UA": 10}
ANIOS_UNIV = {1: "1 año", 2: "2 años", 3: "3 años", 4: "4 años"}
PERIODO_FP = {0: "Previo a la graduación", 1: "Primer año", 2: "Segundo año", 3: "Tercer año", 4: "Cuarto año"}


# ---------------------------------------------------------------- utilidades
def consultar(sql):
    orden = ["docker", "exec", "-i", "almacen_empleo_mysql", "mysql", "-upractica", "-ppractica", "-B",
             "--default-character-set=utf8mb4", "almacen_empleo", "-e", "SET ROLE rol_lectura; " + sql]
    r = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit("Error al consultar MySQL: " + r.stderr.strip())
    lineas = r.stdout.splitlines()
    cab = lineas[0].split("\t")
    return [{c: (None if v == "NULL" else v) for c, v in zip(cab, l.split("\t"))} for l in lineas[1:]]


def norm(texto):
    """Clave para comparar nombres: sin tildes, en minúsculas y sin llamadas a nota ni la marca (p)."""
    t = re.sub(r"\s*\((?:p|\d+)\)", "", str(texto))
    t = unicodedata.normalize("NFKD", t.lower())
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split())


def numero(texto):
    """Lee el número tal como lo escribe la fuente. Devuelve None si la fuente no da valor."""
    if texto is None:
        return None
    t = re.sub(r"\(\d+\)", "", texto).replace("€", "").replace("%", "")
    t = re.sub(r"[\s  ]", "", t)
    if t in ("", "..", "NC", "N/D", "-"):
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    return float(t)


def comunidad(nombre):
    """«Madrid (Comunidad de)» y «Madrid, Comunidad de» son lo mismo: en el almacén se llama «Comunidad de Madrid»."""
    if nombre == "Estado":
        return "Universidades de ámbito estatal"
    m = re.fullmatch(r"(.+) \((.+)\)", nombre) or re.fullmatch(r"(.+), (.+)", nombre)
    return f"{m.group(2)} {m.group(1)}" if m else nombre


def leer(ruta):
    abrir = gzip.open if ruta.suffix == ".gz" else open
    with abrir(ruta, "rt", encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f, delimiter=";"))
    # ojo: algunas cabeceras llevan llamadas a nota, como «Familia profesional (1)» o «Medida (2)»
    return [{re.sub(r"\s*\(\d+\)", "", k): v for k, v in fila.items()} for fila in filas]


def clave(*partes):
    return tuple(norm(p) for p in partes)


# ---------------------------------------------------------------- índices de las fuentes originales
def indice_qedu():
    idx = {}
    for univ in ("001", "018", "055"):
        for f in leer(RAW / "qedu" / f"qedu_grados_univ_{univ}.csv"):
            idx[clave(univ, f["cod_titulacion"], f["cod_centro"])] = f
    return idx


def indice_univbase(nivel):
    """nivel: univ, ca o tot. Devuelve {clave: {columna del almacén: texto de la fuente}}."""
    idx = {}
    base = RAW / "univbase"
    tramos = {"BCM. De 6.000 a 12.000": "pct_base_6000_12000", "BCM. De 12.000 a 18.000": "pct_base_12000_18000",
              "BCM. De 18.000 a 24.000": "pct_base_18000_24000", "BCM. De 24.000 a 30.000": "pct_base_24000_30000",
              "BCM. De 30.000 a 36.000": "pct_base_30000_36000", "BCM. Más de 36.000": "pct_base_mas_36000"}
    indicadores = {"Tasa de afiliación": "tasa_afiliacion", "Tasa de afiliación media": "tasa_afiliacion_media",
                   "Tasa de afiliación (sin internacionales)": "tasa_afiliacion_sin_internacionales",
                   "Tasa de afiliación media (sin internacionales)": "tasa_afiliacion_media_sin_internacionales",
                   "BCM Anual": "base_media_cotizacion", "% de Indefinidos": "pct_indefinidos", **tramos}

    def k(f):
        if nivel == "univ":
            return clave(f["Universidad"], f["Ámbito de estudio"], f["Años después de egresar"], f["Sexo"], f["Periodo"])
        lugar = [comunidad(f["Comunidad autónoma"])] if nivel == "ca" else []
        return clave(*lugar, f["Tipo de universidad"], f["Modalidad de la universidad"], f["Ámbito de estudio"],
                     f["Años después de egresar"], f["Sexo"], f["Periodo"])
    for carpeta, fichero in (("GRADO_TASAAFIL", "tasaafil"), ("GRADO_BCM", "bcm"), ("GRADO_TCONTRATO", "tcontrato")):
        for f in leer(base / carpeta / f"px_afil_grado_{fichero}_ambito_sexo_{nivel}.csv.gz"):
            indicador = f.get("Indicador", "BCM Anual")   # la tabla de sueldos por universidad no tiene columna Indicador
            col = indicadores.get(indicador)
            if col:
                idx.setdefault(k(f), {})[col] = f["Total"]
    return idx


def indice_fp():
    """{clave: {columna: texto}} para las tablas por familia (02) y por familia y comunidad (10)."""
    idx = {}
    medidas = {"Media": "base_media_cotizacion", "Límite inferior segundo quintil": "base_limite_q2",
               "Límite inferior tercer quintil": "base_limite_q3", "Límite inferior cuarto quintil": "base_limite_q4",
               "Límite inferior quinto quintil": "base_limite_q5"}
    for n in ("2", "3"):
        for f in leer(RAW / "fp" / "afil" / f"afil_{n}_02.csv"):
            col = {"Tasa de afiliación": "tasa_afiliacion", "Tasa de afiliación media": "tasa_afiliacion_media"}.get(f["Indicador"])
            if col:
                idx.setdefault(clave("familia", n, f["Cohorte"], f["Familia profesional"], f["Sexo"], f["Periodo de análisis"]), {})[col] = f["Total"]
        for f in leer(RAW / "fp" / "bcc" / f"bcc_{n}_02.csv"):
            col = medidas.get(f["Medida"])
            if col:
                idx.setdefault(clave("familia", n, f["Cohorte"], f["Familia profesional"], f["Sexo"], f["Periodo de análisis"]), {})[col] = f["Total"]
        for f in leer(RAW / "fp" / "indef" / f"indef_{n}_02.csv"):
            idx.setdefault(clave("familia", n, f["Cohorte"], f["Familia profesional"], f["Sexo"], f["Periodo de análisis"]), {})["pct_indefinidos"] = f["Total"]
        for f in leer(RAW / "fp" / "afil" / f"afil_{n}_10.csv"):
            idx.setdefault(clave("comunidad", n, f["Cohorte"], f["Familia profesional"], comunidad(f["Comunidad autónoma"]),
                                 f["Periodo de análisis"]), {})["tasa_afiliacion_media"] = f["Total"]
    return idx


def indice_encuesta():
    return {clave(f["codigo_plan"]): f for f in leer(RAW / "ua" / "informe_ua_2025_tablas.csv") if f["codigo_plan"]}


# ---------------------------------------------------------------- candidatos del almacén
def candidatos(filas, medidas, clave_fila, fuente, fichero, describir):
    out = []
    for f in filas:
        for medida, columna_fuente in medidas.items():
            if f.get(medida) is not None:
                out.append({"fuente": fuente, "fichero": fichero(f), "clave": clave_fila(f), "medida": medida,
                            "col_fuente": columna_fuente, "almacen": float(f[medida]), "que": describir(f)})
    return out


def nivel_fp(n):
    return "2" if n == "FP grado medio" else "3"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    grupos = {}

    filas = consultar("""SELECT u.codigo_qedu univ, e.clave_origen cod, t.codigo_centro centro, e.nombre,
        t.tasa_afiliacion_media, t.base_media_cotizacion, t.pct_indefinidos, t.pct_cotizacion_universitaria,
        t.nota_corte, t.nota_corte_provisional, t.plazas, t.precio_credito, t.creditos
        FROM hecho_titulacion t JOIN dim_estudio e USING (id_estudio) JOIN dim_universidad u USING (id_universidad)""")
    grupos["QEDU"] = candidatos(
        filas, {"tasa_afiliacion_media": "tasa_afiliacion", "base_media_cotizacion": "base_media_cotizacion",
                "pct_indefinidos": "pct_indefinidos", "pct_cotizacion_universitaria": "pct_cotizacion_universitaria",
                "nota_corte": "nota_corte_anterior", "nota_corte_provisional": "nota_corte", "plazas": "plazas",
                "precio_credito": "precio_credito", "creditos": "creditos"},
        lambda f: clave(f["univ"], f["cod"], f["centro"]), "QEDU",
        lambda f: f"qedu/qedu_grados_univ_{f['univ']}.csv", lambda f: f"{f['nombre']} ({f['cod']}, centro {f['centro']})")

    sexo_y_curso = """JOIN dim_sexo s USING (id_sexo) JOIN dim_estudio e USING (id_estudio)
        JOIN dim_curso c ON c.id_curso = f.id_promocion"""
    filas = consultar(f"""SELECT u.nombre_univbase lugar, e.clave_origen estudio, f.id_momento m, s.descripcion sexo,
        c.curso, f.tasa_afiliacion, f.tasa_afiliacion_sin_internacionales, f.base_media_cotizacion, f.pct_indefinidos
        FROM hecho_insercion_universidad f {sexo_y_curso} JOIN dim_universidad u USING (id_universidad)""")
    grupos["UNIVbase, universidad"] = candidatos(
        filas, {m: m for m in ("tasa_afiliacion", "tasa_afiliacion_sin_internacionales", "base_media_cotizacion", "pct_indefinidos")},
        lambda f: clave(f["lugar"], f["estudio"], ANIOS_UNIV[int(f["m"])], f["sexo"], f["curso"]), "UNIVbase",
        lambda f: "univbase/GRADO_*/…_univ.csv.gz",
        lambda f: f"{f['lugar']} · {f['estudio']} · {f['sexo']} · {f['curso']} · {ANIOS_UNIV[int(f['m'])]}")

    medidas_es = ("tasa_afiliacion", "tasa_afiliacion_media", "base_media_cotizacion", "pct_indefinidos",
                  "pct_base_6000_12000", "pct_base_12000_18000", "pct_base_18000_24000", "pct_base_24000_30000",
                  "pct_base_30000_36000", "pct_base_mas_36000")
    filas = consultar(f"""SELECT ti.titularidad, ti.modalidad, e.clave_origen estudio, f.id_momento m, s.descripcion sexo,
        c.curso, {', '.join('f.' + m for m in medidas_es)}
        FROM agg_insercion_espana f {sexo_y_curso} JOIN dim_tipo_universidad ti USING (id_tipo)""")
    grupos["UNIVbase, España"] = candidatos(
        filas, {m: m for m in medidas_es},
        lambda f: clave(f["titularidad"], f["modalidad"], f["estudio"], ANIOS_UNIV[int(f["m"])], f["sexo"], f["curso"]),
        "UNIVbase", lambda f: "univbase/GRADO_*/…_tot.csv.gz",
        lambda f: f"España ({f['titularidad']}, {f['modalidad']}) · {f['estudio']} · {f['sexo']} · {f['curso']} · {ANIOS_UNIV[int(f['m'])]}")

    filas = consultar(f"""SELECT te.nombre lugar, ti.titularidad, ti.modalidad, e.clave_origen estudio, f.id_momento m,
        s.descripcion sexo, c.curso, f.tasa_afiliacion, f.tasa_afiliacion_sin_internacionales, f.base_media_cotizacion,
        f.pct_indefinidos
        FROM agg_insercion_comunidad f {sexo_y_curso} JOIN dim_tipo_universidad ti USING (id_tipo)
        JOIN dim_territorio te USING (id_territorio)""")
    grupos["UNIVbase, comunidad"] = candidatos(
        filas, {m: m for m in ("tasa_afiliacion", "tasa_afiliacion_sin_internacionales", "base_media_cotizacion", "pct_indefinidos")},
        lambda f: clave(f["lugar"], f["titularidad"], f["modalidad"], f["estudio"], ANIOS_UNIV[int(f["m"])], f["sexo"], f["curso"]),
        "UNIVbase", lambda f: "univbase/GRADO_*/…_ca.csv.gz",
        lambda f: f"{f['lugar']} ({f['titularidad']}, {f['modalidad']}) · {f['estudio']} · {f['sexo']} · {f['curso']} · {ANIOS_UNIV[int(f['m'])]}")

    medidas_fp = ("tasa_afiliacion", "tasa_afiliacion_media", "base_media_cotizacion", "base_limite_q2",
                  "base_limite_q3", "base_limite_q4", "base_limite_q5", "pct_indefinidos")
    filas = consultar(f"""SELECT e.nivel_educativo nivel, e.clave_origen estudio, f.id_momento m, s.descripcion sexo,
        c.curso, {', '.join('f.' + m for m in medidas_fp)}
        FROM agg_insercion_fp_familia f {sexo_y_curso}""")
    grupos["EDUCAbase, familia"] = candidatos(
        filas, {m: m for m in medidas_fp},
        lambda f: clave("familia", nivel_fp(f["nivel"]), f["curso"],
                        "TOTAL" if f["estudio"] == "Todas las familias" else f["estudio"], f["sexo"], PERIODO_FP[int(f["m"])]),
        "EDUCAbase", lambda f: f"fp/afil|bcc|indef/…_{nivel_fp(f['nivel'])}_02.csv",
        lambda f: f"{f['nivel']} · {f['estudio']} · {f['sexo']} · {f['curso']} · {PERIODO_FP[int(f['m'])]}")

    filas = consultar("""SELECT e.nivel_educativo nivel, e.clave_origen estudio, te.nombre lugar, f.id_momento m, c.curso,
        f.tasa_afiliacion_media
        FROM agg_insercion_fp_comunidad f JOIN dim_estudio e USING (id_estudio) JOIN dim_territorio te USING (id_territorio)
        JOIN dim_curso c ON c.id_curso = f.id_promocion""")
    grupos["EDUCAbase, comunidad"] = candidatos(
        filas, {"tasa_afiliacion_media": "tasa_afiliacion_media"},
        lambda f: clave("comunidad", nivel_fp(f["nivel"]), f["curso"],
                        "TOTAL" if f["estudio"] == "Todas las familias" else f["estudio"], f["lugar"], PERIODO_FP[int(f["m"])]),
        "EDUCAbase", lambda f: f"fp/afil/afil_{nivel_fp(f['nivel'])}_10.csv",
        lambda f: f"{f['nivel']} · {f['estudio']} · {f['lugar']} · {f['curso']} · {PERIODO_FP[int(f['m'])]}")

    medidas_ua = ("titulados_contactables", "muestra_teorica", "muestra_realizada", "error_muestral", "pct_mujeres",
                  "pct_hombres", "meses_primer_empleo", "pct_empleo_o_estudios", "pct_recomendaria")
    filas = consultar(f"""SELECT f.codigo_plan_ua plan, e.nombre, {', '.join('f.' + m for m in medidas_ua)}
        FROM hecho_encuesta_ua f JOIN dim_estudio e USING (id_estudio)""")
    grupos["Encuesta de la UA"] = candidatos(
        filas, {m: m for m in medidas_ua}, lambda f: clave(f["plan"]), "Informe de la UA",
        lambda f: "ua/informe_ua_2025_tablas.csv", lambda f: f"{f['nombre']} (plan {f['plan']})")

    # ---- muestra y comparación
    indices = {"QEDU": indice_qedu(), "UNIVbase, universidad": indice_univbase("univ"),
               "UNIVbase, España": indice_univbase("tot"), "UNIVbase, comunidad": indice_univbase("ca"),
               "EDUCAbase, familia": indice_fp(), "EDUCAbase, comunidad": None, "Encuesta de la UA": indice_encuesta()}
    indices["EDUCAbase, comunidad"] = indices["EDUCAbase, familia"]
    # Prueba al revés: con --prueba se estropea a propósito cada cifra (+0,01) y tienen que salir las 50 diferencias
    desvio = 0.01 if "--prueba" in sys.argv else 0.0
    azar = random.Random(SEMILLA)
    resultados = []
    for grupo, n in CUOTAS.items():
        for c in azar.sample(grupos[grupo], n):
            fila = indices[grupo].get(c["clave"])
            texto = None if fila is None else fila.get(c["col_fuente"])
            valor = numero(texto) if texto is not None else None
            igual = valor is not None and abs(valor - (c["almacen"] + desvio)) < 0.005
            resultados.append({**c, "grupo": grupo, "texto_fuente": texto if texto is not None else "(no encontrada)",
                               "igual": igual})

    diferencias = [r for r in resultados if not r["igual"]]
    total = sum(len(g) for g in grupos.values())
    if desvio:
        print(f"Prueba en negativo (+{desvio}): {len(diferencias)} diferencias detectadas de {len(resultados)} (deben ser todas)")
        return
    lineas = [
        "# Métrica M4: fidelidad del almacén frente a las fuentes",
        "",
        f"Comprobación del {date.today().strftime('%d/%m/%Y')} con `scripts/comprobar_fidelidad.py` (semilla {SEMILLA}). "
        f"Se eligen al azar {len(resultados)} de las {total:,} cifras del almacén".replace(",", ".") +
        ", repartidas entre las cuatro fuentes, y cada una se busca en su fichero de `data/raw` leyendo el número "
        "tal como lo escribe la fuente, sin pasar por el ETL.",
        "",
        f"**Resultado: {len(diferencias)} diferencias en {len(resultados)} cifras** (objetivo de la métrica: 0).",
        "",
        "| N.º | Fuente | Qué es | Medida | Almacén | Fuente (tal cual) | ¿Igual? |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(resultados, 1):
        almacen = f"{r['almacen']:.2f}".rstrip("0").rstrip(".")
        lineas.append(f"| {i} | {r['grupo']} | {r['que']} | {r['medida']} | {almacen} | {r['texto_fuente']} | "
                      f"{'Sí' if r['igual'] else '**No**'} |")
    salida = RAIZ / "docs" / "fidelidad_m4.md"
    salida.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"M4: {len(diferencias)} diferencias en {len(resultados)} cifras (de {total} cifras del almacén). Informe: {salida}")
    for r in diferencias:
        print("  diferencia:", r["grupo"], r["que"], r["medida"], r["almacen"], "frente a", r["texto_fuente"])


if __name__ == "__main__":
    main()
