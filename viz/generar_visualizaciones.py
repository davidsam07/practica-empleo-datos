"""Apartado 6: crea las dos visualizaciones a partir de las vistas del almacén.

Lee las vistas de P1 a P5 con el rol de solo lectura (SET ROLE rol_lectura) y escribe:
  viz/datos/*.csv                exactamente los datos que dibuja cada visualización
  viz/v1_carreras_ua.html        P1 y P2: carreras de la UA (empleo, sueldo, nota de corte, primer empleo)
  viz/v2_grado_frente_fp.html    P3, P4 y P5: grado frente a FP (comparación, brecha de género, evolución)

Las páginas usan Vega-Lite, una forma de describir gráficos en JSON (licencia BSD-3) que se carga
desde un CDN. Los datos van dentro de cada página, así que basta con abrirla en el navegador. Los
textos con las conclusiones también se calculan aquí, con los mismos datos que se dibujan: si
cambian los datos, cambian las conclusiones.

Necesita el contenedor de docker compose en marcha (docker compose up -d).
Uso: py viz/generar_visualizaciones.py
"""
import csv
import json
import math
import subprocess
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VIZ = RAIZ / "viz"
DATOS = VIZ / "datos"
CONTENEDOR = "almacen_empleo_mysql"

# Colores de Okabe e Ito: se distinguen bien con los tipos de daltonismo más comunes.
AZUL = "#0072B2"      # grado universitario
NARANJA = "#E69F00"   # FP de grado superior
APAGADO = "#C7D0DA"   # lo que no está resaltado
GRIS = "#8A8F98"      # referencias

ESCALA_PROMOCION = {"domain": [2009, 2022], "zero": False, "nice": False}
LOCALE_ES = {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["", " €"]}

# Nombres cortos de los campos amplios ISCED-F 2013 para las etiquetas de los ejes.
CAMPO_CORTO = {
    "01": "Educación", "02": "Artes y humanidades", "03": "Ciencias sociales y periodismo",
    "04": "Negocios, administración y derecho", "05": "Ciencias", "06": "Informática",
    "07": "Ingeniería, industria y construcción", "08": "Agricultura y veterinaria",
    "09": "Salud y servicios sociales", "10": "Servicios",
}


# ---------------------------------------------------------------- acceso al almacén
def consultar(sql):
    """Lanza una consulta con el rol de solo lectura y devuelve una lista de diccionarios."""
    orden = ["docker", "exec", "-i", CONTENEDOR, "mysql", "-upractica", "-ppractica", "-B",
             "--default-character-set=utf8mb4", "almacen_empleo", "-e", "SET ROLE rol_lectura; " + sql]
    r = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit("Error al consultar MySQL: " + r.stderr.strip())
    lineas = r.stdout.splitlines()
    if not lineas:
        return []
    cabecera = lineas[0].split("\t")
    return [{c: (None if v == "NULL" else v) for c, v in zip(cabecera, l.split("\t"))} for l in lineas[1:]]


def num(v):
    return None if v in (None, "") else float(v)


def leer_referencia(nombre):
    with open(RAIZ / "data" / "reference" / nombre, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def guardar_csv(nombre, filas):
    DATOS.mkdir(parents=True, exist_ok=True)
    with open(DATOS / nombre, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(filas)


# ---------------------------------------------------------------- formato en español
def es(x, dec=1):
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def lista(nombres):
    nombres = list(nombres)
    return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]


def corto(titulacion):
    """Nombre corto para los ejes: quita «Grado en» y abrevia los dobles grados."""
    t = titulacion.replace("PCEO ", "")
    if "/" in t:
        partes = [p.strip().replace("Grado en ", "") for p in t.split("/")]
        return "Doble: " + " + ".join(partes)
    return t.replace("Grado en ", "")


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    return sxy / math.sqrt(sxx * syy)


# ---------------------------------------------------------------- configuración común de Vega-Lite
CONFIG = {
    "font": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    "view": {"stroke": None},
    "axis": {"labelFontSize": 11, "titleFontSize": 12, "titleFontWeight": "normal", "titleColor": "#444",
             "labelColor": "#333", "gridColor": "#ececec", "domainColor": "#aaa", "tickColor": "#aaa"},
    "title": {"fontSize": 15, "fontWeight": 600, "anchor": "start", "subtitleFontSize": 12,
              "subtitleColor": "#555", "offset": 14, "subtitlePadding": 4},
    "legend": {"labelFontSize": 11, "titleFontSize": 11, "titleFontWeight": "normal", "orient": "top"},
    "concat": {"spacing": 56},
}


def pagina(titulo, intro, controles, spec, hallazgos, lectura, fuentes):
    """Monta la página HTML completa, con todo dentro menos Vega-Lite, que llega desde el CDN."""
    spec_json = json.dumps(spec, ensure_ascii=False).replace("</", "<\\/")
    locale = json.dumps(LOCALE_ES, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo}</title>
<script src="https://cdn.jsdelivr.net/npm/vega@5"></script>
<script src="https://cdn.jsdelivr.net/npm/vega-lite@5"></script>
<script src="https://cdn.jsdelivr.net/npm/vega-embed@6"></script>
<style>
  body {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #222; margin: 0; background: #fff; }}
  main {{ max-width: 1180px; margin: 0 auto; padding: 28px 24px 48px; }}
  h1 {{ font-size: 26px; margin: 0 0 6px; }}
  .sub {{ color: #555; margin: 0 0 18px; font-size: 15px; }}
  p, li {{ line-height: 1.55; font-size: 15px; }}
  .controles {{ display: flex; flex-wrap: wrap; gap: 10px 28px; align-items: center; background: #f4f6f8;
               border: 1px solid #e1e5ea; border-radius: 10px; padding: 12px 16px; margin: 18px 0 22px; font-size: 14px; }}
  .controles .vega-bind {{ display: flex; align-items: center; gap: 6px; }}
  .controles .vega-bind-name {{ font-weight: 600; }}
  .controles select {{ font-size: 14px; padding: 3px 6px; max-width: 420px; }}
  .controles label {{ margin-right: 6px; }}
  .hallazgos {{ border-left: 4px solid {AZUL}; padding: 4px 0 4px 16px; margin: 8px 0 18px; }}
  .hallazgos li {{ margin: 4px 0; }}
  .nota {{ color: #555; font-size: 13.5px; }}
  footer {{ margin-top: 28px; border-top: 1px solid #e1e5ea; padding-top: 12px; color: #555; font-size: 13px; }}
  #vis {{ overflow-x: auto; }}
</style>
</head>
<body>
<main>
<h1>{titulo}</h1>
{intro}
<div class="hallazgos"><strong>Lo que muestran los datos</strong><ul>{hallazgos}</ul></div>
<div class="controles">{controles}</div>
<div id="vis"></div>
<h2 style="font-size:18px;margin-top:28px">Cómo se lee</h2>
{lectura}
<footer>{fuentes}</footer>
</main>
<script>
const spec = {spec_json};
vegaEmbed("#vis", spec, {{
  renderer: "svg",
  formatLocale: {locale},
  actions: {{export: true, source: false, compiled: false, editor: false}},
  i18n: {{PNG_ACTION: "Descargar en PNG", SVG_ACTION: "Descargar en SVG"}}
}}).catch(e => {{
  document.getElementById("vis").textContent =
    "No se ha podido dibujar la visualización (hace falta conexión a Internet para cargar Vega-Lite): " + e;
}});
</script>
</body>
</html>
"""


FUENTES = ("Fuentes: Ministerio de Ciencia, Innovación y Universidades (QEDU y UNIVbase, afiliación de egresados); "
           "Ministerio de Educación, Formación Profesional y Deportes (inserción laboral en FP, EDUCAbase); "
           "Universidad de Alicante, Unidad Técnica de Calidad (informe de inserción de grados, 2025). "
           "Elaboración propia a partir del almacén del proyecto. Generado el {fecha} con "
           "<code>viz/generar_visualizaciones.py</code>; los datos dibujados están en <code>viz/datos</code>.")


# ================================================================ visualización 1: P1 y P2
def visualizacion_1():
    filas = consultar("""
        SELECT titulacion, nombre_centro, ambitos, campo_isced_nombre, promocion_datos_empleo,
               tasa_afiliacion_media, base_media_cotizacion, pct_cotizacion_universitaria, nota_corte,
               curso_nota_corte, plazas, tasa_media_ambito_espana, base_media_ambito_espana,
               diferencia_tasa_con_ambito
        FROM v_titulaciones WHERE universidad = 'Universidad de Alicante'
        ORDER BY titulacion, nombre_centro""")
    tit = {}
    for f in filas:
        if f["titulacion"] in tit:          # la misma titulación en otro centro: mismos datos, solo se añade el centro
            tit[f["titulacion"]]["centros"] += " / " + (f["nombre_centro"] or "")
            continue
        tit[f["titulacion"]] = {
            "titulacion": f["titulacion"], "corto": corto(f["titulacion"]), "centros": f["nombre_centro"] or "",
            "campo": f["campo_isced_nombre"], "ambitos": f["ambitos"],
            "tasa": num(f["tasa_afiliacion_media"]), "ref_tasa": num(f["tasa_media_ambito_espana"]),
            "dif_tasa": num(f["diferencia_tasa_con_ambito"]),
            "base": num(f["base_media_cotizacion"]), "ref_base": num(f["base_media_ambito_espana"]),
            "pct_univ": num(f["pct_cotizacion_universitaria"]),
            "nota": num(f["nota_corte"]), "curso_nota": f["curso_nota_corte"], "plazas": num(f["plazas"]),
        }
    tit = list(tit.values())
    promocion = filas[0]["promocion_datos_empleo"]
    curso_nota = next(t["curso_nota"] for t in tit if t["curso_nota"])

    enc_filas = consultar("""
        SELECT grado, codigo_plan_ua, nombre_centro, promociones, meses_primer_empleo, pct_empleo_o_estudios,
               pct_recomendaria, muestra_realizada, error_muestral, es_poco_fiable
        FROM v_primer_empleo_ua ORDER BY grado, codigo_plan_ua""")
    veces = {}
    for f in enc_filas:
        veces[f["grado"]] = veces.get(f["grado"], 0) + 1
    enc = []
    for f in enc_filas:
        etiqueta = corto(f["grado"])
        if veces[f["grado"]] > 1:     # Relaciones Laborales tiene un plan en Alicante y otro en Elda
            etiqueta += " (Elda)" if "ELDA" in (f["nombre_centro"] or "").upper() else " (Alicante)"
        enc.append({
            "grado": f["grado"], "etiqueta": etiqueta, "plan": f["codigo_plan_ua"], "centro": f["nombre_centro"] or "",
            "promociones": f["promociones"], "meses": num(f["meses_primer_empleo"]),
            "pct_empleo_o_estudios": num(f["pct_empleo_o_estudios"]), "pct_recomendaria": num(f["pct_recomendaria"]),
            "muestra": num(f["muestra_realizada"]), "error": num(f["error_muestral"]),
            "fiabilidad": "Poco fiable (error muestral > 10 %)" if f["es_poco_fiable"] == "1" else "Fiable",
        })
    guardar_csv("v1_p1_titulaciones_ua.csv", tit)
    guardar_csv("v1_p2_primer_empleo_ua.csv", enc)

    # ---- conclusiones calculadas con los datos dibujados
    con_tasa = sorted([t for t in tit if t["tasa"] is not None], key=lambda t: -t["tasa"])
    pares = [t for t in con_tasa if t["nota"] is not None]
    r = pearson([t["nota"] for t in pares], [t["tasa"] for t in pares])
    por_encima = [t for t in con_tasa if t["dif_tasa"] is not None and t["dif_tasa"] > 0]
    con_dif = [t for t in con_tasa if t["dif_tasa"] is not None]
    fiables = sorted([e for e in enc if e["fiabilidad"] == "Fiable" and e["meses"] is not None], key=lambda e: e["meses"])
    top3 = con_tasa[:3]
    mas_nota = max(pares, key=lambda t: t["nota"])
    hallazgos = [
        f"<li><strong>P1.</strong> {len(con_tasa)} de las {len(tit)} titulaciones de la UA tienen dato de empleo. "
        f"Las tres primeras son {lista(t['titulacion'] + ' (' + es(t['tasa'], 2) + ' %)' for t in top3)}.</li>",
        f"<li><strong>P1.</strong> {len(por_encima)} de {len(con_dif)} superan la tasa media de su ámbito en España.</li>",
        f"<li><strong>P1.</strong> Más nota de corte no garantiza más empleo: la correlación entre nota y tasa de "
        f"afiliación es r = {es(r, 2)}. La nota más alta ({mas_nota['titulacion']}, {es(mas_nota['nota'], 2)}) "
        f"tiene un {es(mas_nota['tasa'], 2)} % de afiliación.</li>",
        f"<li><strong>P2.</strong> Entre los {len(fiables)} grados con encuesta fiable, el primer empleo llega antes en "
        f"{fiables[0]['etiqueta']} ({es(fiables[0]['meses'])} meses) y más tarde en {fiables[-1]['etiqueta']} "
        f"({es(fiables[-1]['meses'])} meses).</li>",
    ]

    # ---- especificación de Vega-Lite
    nombres = sorted(t["titulacion"] for t in tit)
    indicadores = [("tasa", "tasa de afiliación (%)"), ("base", "base media de cotización (€/año)"),
                   ("pct_univ", "% con empleo de nivel universitario"),
                   ("dif_tasa", "diferencia con la media de su ámbito en España (puntos)")]
    resaltar = "carrera == '(todas)' || datum.titulacion == carrera"
    elegir = " : ".join(f"indicador == '{k}' ? datum.{k}" for k, _ in indicadores[:-1]) + " : datum.dif_tasa"
    nombre_ind = " : ".join(f"indicador == '{k}' ? '{l}'" for k, l in indicadores[:-1]) + f" : '{indicadores[-1][1]}'"

    ranking = {
        "title": {"text": {"expr": f"'P1 · Titulaciones de la UA por ' + ({nombre_ind})"},
                  "subtitle": f"Promoción {promocion}, a los 4 años de terminar. La marca negra es la media de su ámbito en España"},
        "data": {"name": "titulaciones"},
        "transform": [
            {"calculate": elegir, "as": "valor"},
            {"calculate": "indicador == 'tasa' ? datum.ref_tasa : indicador == 'base' ? datum.ref_base : null", "as": "ref"},
            {"filter": "isValid(datum.valor)"},
            {"calculate": "indicador == 'base' ? format(datum.valor, ',.0f') + ' €' : indicador == 'dif_tasa' ? "
                          "format(datum.valor, '+.1f') : format(datum.valor, '.1f') + ' %'", "as": "valor_txt"},
            # la cifra se pone a la derecha de la barra y de la marca de referencia, para que no se pisen
            {"calculate": "datum.valor < 0 ? 0 : isValid(datum.ref) ? max(datum.valor, datum.ref) : datum.valor", "as": "pos_txt"},
        ],
        "width": 360, "height": {"step": 17},
        "encoding": {"y": {"field": "corto", "type": "nominal", "sort": {"field": "valor", "order": "descending"},
                           "axis": {"title": None, "labelLimit": 330, "labelFontSize": 11}}},
        "layer": [
            {"mark": {"type": "bar", "cornerRadiusEnd": 3, "height": 12},
             "encoding": {
                 "x": {"field": "valor", "type": "quantitative", "title": None, "axis": {"format": ",.0f"}},
                 "color": {"condition": {"test": resaltar, "value": AZUL}, "value": APAGADO},
                 "tooltip": [
                     {"field": "titulacion", "title": "Titulación"}, {"field": "centros", "title": "Centro"},
                     {"field": "campo", "title": "Campo ISCED-F"},
                     {"field": "tasa", "title": "Tasa de afiliación (%)", "format": ".2f"},
                     {"field": "ref_tasa", "title": "Media de su ámbito en España (%)", "format": ".2f"},
                     {"field": "base", "title": "Base media de cotización (€/año)", "format": ",.0f"},
                     {"field": "pct_univ", "title": "% con empleo de nivel universitario", "format": ".1f"},
                     {"field": "nota", "title": f"Nota de corte ({curso_nota})", "format": ".2f"},
                     {"field": "plazas", "title": "Plazas", "format": ",.0f"}]}},
            {"mark": {"type": "tick", "color": "#222", "thickness": 2, "size": 13},
             "encoding": {"x": {"field": "ref", "type": "quantitative"},
                          "tooltip": [{"field": "titulacion", "title": "Titulación"},
                                      {"field": "ref", "title": "Media de su ámbito en España", "format": ",.2f"}]}},
            {"mark": {"type": "text", "align": "left", "dx": 5, "fontSize": 10, "color": "#333"},
             "encoding": {"x": {"field": "pos_txt", "type": "quantitative"}, "text": {"field": "valor_txt"}}},
        ],
    }
    etiqueta_punto = {"x": {"field": "nota", "type": "quantitative"}, "y": {"field": "tasa", "type": "quantitative"},
                      "text": {"field": "corto"}}
    destacados = "datum.tasa >= 90 || datum.tasa < 58.5 || datum.nota >= 12"

    dispersion = {
        "title": {"text": "P1 · ¿Exige más nota la carrera con más empleo?",
                  "subtitle": f"Cada punto es una titulación de la UA. Correlación entre nota y empleo: r = {es(r, 2)}"},
        "data": {"name": "titulaciones"},
        "transform": [{"filter": "isValid(datum.tasa) && isValid(datum.nota)"}],
        "width": 560, "height": 340,
        "layer": [
            {"mark": {"type": "line", "color": GRIS, "strokeDash": [5, 4], "strokeWidth": 1.5},
             "transform": [{"regression": "tasa", "on": "nota"}],
             "encoding": {"x": {"field": "nota", "type": "quantitative"}, "y": {"field": "tasa", "type": "quantitative"}}},
            {"mark": {"type": "circle", "size": 80, "stroke": "white", "strokeWidth": 1},
             "encoding": {
                 "x": {"field": "nota", "type": "quantitative", "scale": {"zero": False},
                       "title": f"Nota de corte (sobre 14, curso {curso_nota})"},
                 "y": {"field": "tasa", "type": "quantitative", "scale": {"zero": False},
                       "title": "Tasa de afiliación a los 4 años (%)"},
                 "color": {"condition": {"test": resaltar, "value": AZUL}, "value": APAGADO},
                 "tooltip": [{"field": "titulacion", "title": "Titulación"},
                             {"field": "nota", "title": "Nota de corte", "format": ".2f"},
                             {"field": "tasa", "title": "Tasa de afiliación (%)", "format": ".2f"},
                             {"field": "base", "title": "Base media de cotización (€/año)", "format": ",.0f"}]}},
            # nombres de los casos extremos (más empleo, menos empleo y más nota), a izquierda o derecha del punto
            {"mark": {"type": "text", "align": "left", "dx": 7, "fontSize": 10, "color": "#555"},
             "transform": [{"filter": f"carrera == '(todas)' && ({destacados}) && datum.nota < 12"}],
             "encoding": etiqueta_punto},
            {"mark": {"type": "text", "align": "right", "dx": -7, "fontSize": 10, "color": "#555"},
             "transform": [{"filter": f"carrera == '(todas)' && ({destacados}) && datum.nota >= 12"}],
             "encoding": etiqueta_punto},
            {"mark": {"type": "text", "align": "left", "dx": 8, "dy": -6, "fontSize": 11, "fontWeight": 600},
             "transform": [{"filter": "carrera != '(todas)' && datum.titulacion == carrera"}],
             "encoding": etiqueta_punto},
        ],
    }

    primer_empleo = {
        "title": {"text": "P2 · Meses hasta el primer empleo en cada grado de la UA",
                  "subtitle": f"Encuesta de la UA (edición 2025, promociones {enc[0]['promociones']}). Los grados en gris tienen un error muestral superior al 10 %"},
        "data": {"name": "encuesta"},
        "transform": [{"filter": "isValid(datum.meses)"}],
        "width": 360, "height": {"step": 15},
        "encoding": {"y": {"field": "etiqueta", "type": "nominal", "sort": {"field": "meses", "order": "ascending"},
                           "axis": {"title": None, "labelLimit": 320, "labelFontSize": 11}}},
        "layer": [
            {"mark": {"type": "bar", "cornerRadiusEnd": 3, "height": 10},
             "encoding": {
                 "x": {"field": "meses", "type": "quantitative", "title": "Meses hasta el primer empleo"},
                 "color": {"field": "fiabilidad", "type": "nominal", "title": None,
                           "scale": {"domain": ["Fiable", "Poco fiable (error muestral > 10 %)"], "range": [AZUL, APAGADO]}},
                 "opacity": {"condition": {"test": "carrera == '(todas)' || datum.grado == carrera", "value": 1}, "value": 0.25},
                 "tooltip": [{"field": "etiqueta", "title": "Grado"}, {"field": "centro", "title": "Centro"},
                             {"field": "meses", "title": "Meses hasta el primer empleo", "format": ".1f"},
                             {"field": "pct_empleo_o_estudios", "title": "% que trabaja o estudia", "format": ".1f"},
                             {"field": "pct_recomendaria", "title": "% que recomendaría el grado", "format": ".1f"},
                             {"field": "muestra", "title": "Encuestas", "format": ",.0f"},
                             {"field": "error", "title": "Error muestral (%)", "format": ".1f"},
                             {"field": "fiabilidad", "title": "Fiabilidad"}]}},
            {"mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 10, "color": "#333"},
             "encoding": {"x": {"field": "meses", "type": "quantitative"}, "text": {"field": "meses", "format": ".1f"}}},
        ],
    }

    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "config": CONFIG,
        "datasets": {"titulaciones": tit, "encuesta": enc},
        "params": [
            {"name": "indicador", "value": "tasa",
             "bind": {"input": "select", "options": [k for k, _ in indicadores],
                      "labels": [l[0].upper() + l[1:] for _, l in indicadores],
                      "name": "Ordenar por", "element": "#control-indicador"}},
            {"name": "carrera", "value": "(todas)",
             "bind": {"input": "select", "options": ["(todas)"] + nombres, "labels": ["Ninguna"] + [corto(n) for n in nombres],
                      "name": "Resaltar una carrera", "element": "#control-carrera"}},
        ],
        "vconcat": [ranking, dispersion, primer_empleo],
        "resolve": {"legend": {"color": "independent"}},
    }

    intro = ("<p class='sub'>Visualización 1 de 2 · Responde a <strong>P1</strong> (empleo, sueldo, empleo de nivel "
             "universitario y nota de corte de cada grado de la UA) y <strong>P2</strong> (meses hasta el primer empleo). "
             "Pensada para el estudiante de bachillerato y el orientador (casos de uso CU1 y CU2) y para la UA (CU3).</p>")
    controles = "<div id='control-indicador'></div><div id='control-carrera'></div>"
    lectura = ("<ul><li><strong>Ranking (P1):</strong> elige el indicador con el desplegable. Las barras se ordenan solas; "
               "la marca negra es la media del ámbito de esa titulación en España, para ver si la UA está por encima.</li>"
               "<li><strong>Dispersión (P1):</strong> cada punto es una titulación; la línea discontinua es la recta de "
               "regresión. Una nube sin forma clara significa que la nota de corte no predice el empleo.</li>"
               "<li><strong>Primer empleo (P2):</strong> cuanto más corta la barra, antes se encuentra trabajo. Los grados "
               "en gris tienen pocas encuestas: su dato es orientativo.</li>"
               "<li>Al <strong>resaltar una carrera</strong>, se marca en los tres gráficos. Pasa el ratón por cualquier "
               "barra o punto para ver todos sus datos.</li></ul>"
               "<p class='nota'>La tasa de afiliación es el porcentaje de titulados dados de alta en la Seguridad Social: no "
               "cuenta a quien trabaja en el extranjero ni a quien cotiza en una mutualidad. Algunas titulaciones no tienen "
               "dato porque el ministerio no lo publica cuando hay pocos titulados: se dejan fuera, no a cero. El sueldo es la base media anual de cotización a la Seguridad Social.</p>")
    html = pagina("¿Qué estudiar en la Universidad de Alicante?", intro, controles, spec, "".join(hallazgos), lectura,
                  FUENTES.format(fecha=date.today().strftime("%d/%m/%Y")))
    (VIZ / "v1_carreras_ua.html").write_text(html, encoding="utf-8")
    return len(tit), len(enc)


# ================================================================ visualización 2: P3, P4 y P5
def visualizacion_2():
    familia_campo = {f["familia_profesional"]: f["isced_codigo"] for f in leer_referencia("equivalencias_familias_fp_isced.csv")}
    campo_nombre = {f["campo_isced_nombre"]: f["campo_isced_codigo"]
                    for f in leer_referencia("ambitos_univbase_isced.csv") if f["nivel_jerarquia"] == "Campo ISCED-F"}

    # ---- P3: grado frente a FP por campo ISCED-F (promoción 2019-2020)
    p3 = consultar("""
        SELECT territorio, campo_isced_codigo, familia_fp, momento, tasa_grado, tasa_fp,
               base_media_grado, base_media_fp, mismo_indicador
        FROM v_grado_frente_fp
        WHERE promocion = '2019-2020' AND momento IN ('1 año después', '4 años después')
        ORDER BY territorio, campo_isced_codigo, familia_fp""")
    puntos, vistos = [], set()
    for f in p3:
        momento = int(f["momento"][0])
        cod = f["campo_isced_codigo"]
        clave = (f["territorio"], momento, cod)
        if clave not in vistos:
            vistos.add(clave)
            puntos.append({"territorio": f["territorio"], "momento": momento, "campo_cod": cod,
                           "campo": CAMPO_CORTO[cod], "tipo": "Grado universitario", "estudio": "Grado: " + CAMPO_CORTO[cod],
                           "tasa": num(f["tasa_grado"]), "base": num(f["base_media_grado"]),
                           "indicador": "Tasa media anual" if f["mismo_indicador"] == "1" else "Tasa en marzo"})
        puntos.append({"territorio": f["territorio"], "momento": momento, "campo_cod": cod,
                       "campo": CAMPO_CORTO[cod], "tipo": "FP de grado superior", "estudio": "FP: " + f["familia_fp"],
                       "tasa": num(f["tasa_fp"]), "base": num(f["base_media_fp"]), "indicador": "Tasa media anual"})
    guardar_csv("v2_p3_grado_frente_fp.csv", puntos)

    # ---- P4: brecha entre mujeres y hombres (España, promoción 2019-2020, a los 4 años)
    p4 = consultar("""
        SELECT nivel, nivel_jerarquia, estudio, tasa_mujeres, tasa_hombres, base_mujeres, base_hombres,
               brecha_tasa, brecha_base_pct
        FROM v_brecha_genero
        WHERE ambito_territorial = 'España' AND promocion = '2019-2020' AND anios_desde_egreso = 4
          AND ((nivel = 'Grado universitario' AND nivel_jerarquia IN ('Campo ISCED-F', 'Todos'))
               OR (nivel = 'FP grado superior' AND nivel_jerarquia IN ('Familia profesional', 'Todos')))""")
    brecha = []
    for f in p4:
        total = f["nivel_jerarquia"] == "Todos"
        cod = None if total else (campo_nombre.get(f["estudio"]) if f["nivel"] == "Grado universitario"
                                  else familia_campo.get(f["estudio"]))
        nombre = CAMPO_CORTO.get(cod, f["estudio"]) if f["nivel"] == "Grado universitario" and not total else f["estudio"]
        brecha.append({"nivel": "Grado universitario" if f["nivel"] == "Grado universitario" else "FP de grado superior",
                       "estudio": ("Total: " + f["estudio"].lower()) if total else nombre, "es_total": total,
                       "campo_cod": cod, "tasa_mujeres": num(f["tasa_mujeres"]), "tasa_hombres": num(f["tasa_hombres"]),
                       "base_mujeres": num(f["base_mujeres"]), "base_hombres": num(f["base_hombres"]),
                       "brecha_tasa": num(f["brecha_tasa"]), "brecha_sueldo": num(f["brecha_base_pct"])})
    guardar_csv("v2_p4_brecha_genero.csv", brecha)

    # ---- P5: evolución por promoción (tasa de afiliación, 1 y 4 años después)
    p5 = consultar("""
        SELECT nivel, ambito_territorial, estudio, nivel_jerarquia, promocion, anio_inicio, anios_desde_egreso,
               tasa_afiliacion, comparable_serie_actual
        FROM v_evolucion
        WHERE anios_desde_egreso IN (1, 4) AND tasa_afiliacion IS NOT NULL
          AND ((nivel = 'Grado universitario' AND ambito_territorial IN ('España', 'Universidad de Alicante')
                AND nivel_jerarquia IN ('Todos', 'Campo ISCED-F'))
               OR (nivel = 'FP grado superior' AND nivel_jerarquia IN ('Todos', 'Familia profesional')))
        ORDER BY nivel, ambito_territorial, estudio, anios_desde_egreso, anio_inicio""")
    evolucion = []
    for f in p5:
        grado = f["nivel"] == "Grado universitario"
        if f["nivel_jerarquia"] == "Todos":
            clave = "todos"
        elif grado:
            clave = campo_nombre.get(f["estudio"])
        else:
            clave = familia_campo.get(f["estudio"])
        if clave is None:
            continue
        territorio = "UA" if f["ambito_territorial"] == "Universidad de Alicante" else "España"
        serie = ("Grado · " + territorio) if grado else "FP superior · España"
        evolucion.append({"serie": serie, "nivel": "Grado universitario" if grado else "FP de grado superior",
                          "territorio": territorio, "estudio": f["estudio"], "campo_key": clave,
                          "promocion": f["promocion"], "anio": int(f["anio_inicio"]),
                          "momento": int(f["anios_desde_egreso"]), "tasa": num(f["tasa_afiliacion"]),
                          "comparable": "Sí" if f["comparable_serie_actual"] == "1" else "No (criterio anterior a 2014-2015)"})
    guardar_csv("v2_p5_evolucion.csv", evolucion)

    # ---- conclusiones calculadas
    es4 = [p for p in puntos if p["territorio"] == "España" and p["momento"] == 4]
    cv4 = [p for p in puntos if p["territorio"] == "Comunitat Valenciana" and p["momento"] == 4]

    def comparar(grupo):
        grado = {p["campo_cod"]: p for p in grupo if p["tipo"] == "Grado universitario"}
        fp = [p for p in grupo if p["tipo"] == "FP de grado superior"]
        gana_fp = [p for p in fp if p["tasa"] > grado[p["campo_cod"]]["tasa"]]
        return grado, fp, gana_fp
    g_es, fp_es, gana_es = comparar(es4)
    g_cv, fp_cv, gana_cv = comparar(cv4)
    dif_sueldo = [g_es[p["campo_cod"]]["base"] - p["base"] for p in fp_es if p["base"] and g_es[p["campo_cod"]]["base"]]
    tot = {b["nivel"]: b for b in brecha if b["es_total"]}
    ev = {(e["serie"], e["anio"]): e["tasa"] for e in evolucion if e["campo_key"] == "todos" and e["momento"] == 4}

    def tramo(serie):
        return f"del {es(ev[(serie, 2014)])} al {es(ev[(serie, 2019)])} %"

    def a_favor(brecha_h_menos_m):
        quien = "los hombres" if brecha_h_menos_m > 0 else "las mujeres"
        return f"{es(abs(brecha_h_menos_m), 2)} puntos a favor de {quien}"

    def excepciones(gana, grado):
        if not gana:
            return "No hay excepciones."
        textos = [f"{p['estudio'][4:]} ({es(p['tasa'])} % frente a {es(grado[p['campo_cod']]['tasa'])} % del grado en "
                  f"{p['campo'].lower()})" for p in gana]
        return ("La excepción es " if len(gana) == 1 else "Las excepciones son ") + lista(textos) + "."
    hallazgos = [
        f"<li><strong>P3.</strong> En España, a los 4 años, el grado supera en afiliación a la FP de su campo en "
        f"{len(fp_es) - len(gana_es)} de {len(fp_es)} familias profesionales. {excepciones(gana_es, g_es)}</li>",
        f"<li><strong>P3.</strong> En la Comunitat Valenciana, en {len(fp_cv) - len(gana_cv)} de {len(fp_cv)}. "
        f"{excepciones(gana_cv, g_cv)}</li>",
        f"<li><strong>P3.</strong> La base media de cotización del grado es mayor en todas las comparaciones de España: entre "
        f"{es(min(dif_sueldo), 0)} y {es(max(dif_sueldo), 0)} € más al año.</li>",
        f"<li><strong>P4.</strong> Mujeres y hombres encuentran empleo casi por igual "
        f"({a_favor(tot['Grado universitario']['brecha_tasa'])} en el grado y {a_favor(tot['FP de grado superior']['brecha_tasa'])} en la FP), "
        f"pero ellas cobran un {es(tot['Grado universitario']['brecha_sueldo'])} % menos con un grado y un "
        f"{es(tot['FP de grado superior']['brecha_sueldo'])} % menos con un ciclo superior.</li>",
        f"<li><strong>P5.</strong> Desde la promoción 2014-2015 (primera con el criterio actual) hasta la 2019-2020, la "
        f"afiliación a los 4 años sube {tramo('Grado · España')} en el grado en España, {tramo('Grado · UA')} en la UA y "
        f"{tramo('FP superior · España')} en la FP superior.</li>",
    ]

    # ---- especificación de Vega-Lite
    campos = sorted({p["campo_cod"] for p in puntos})
    resaltar = "campo == 'todos' || datum.campo_cod == campo"
    color_nivel = {"field": "tipo", "type": "nominal", "title": None,
                   "scale": {"domain": ["Grado universitario", "FP de grado superior"], "range": [AZUL, NARANJA]}}
    forma_nivel = {"field": "tipo", "type": "nominal", "title": None,
                   "scale": {"domain": ["Grado universitario", "FP de grado superior"], "range": ["circle", "square"]}}
    tooltip_p3 = [{"field": "estudio", "title": "Estudio"}, {"field": "campo", "title": "Campo ISCED-F"},
                  {"field": "tasa", "title": "Tasa de afiliación (%)", "format": ".2f"},
                  {"field": "indicador", "title": "Indicador"},
                  {"field": "base", "title": "Base media de cotización (€/año)", "format": ",.0f"}]

    def dumbbell(medida, titulo, subtitulo, filtro, eje, formato, ancho, leyenda=True):
        return {
            "title": {"text": titulo, "subtitle": subtitulo},
            "data": {"name": "p3"},
            "transform": [{"filter": filtro}, {"filter": f"isValid(datum.{medida})"}],
            "width": ancho, "height": {"step": 34},
            "encoding": {"y": {"field": "campo", "type": "nominal", "sort": {"field": "campo_cod"},
                               "axis": {"title": None, "labelLimit": 240, "labelFontSize": 11.5}}},
            "layer": [
                {"mark": {"type": "rule", "color": "#c9c9c9", "strokeWidth": 2},
                 "encoding": {"x": {"aggregate": "min", "field": medida}, "x2": {"aggregate": "max", "field": medida}}},
                {"mark": {"type": "point", "filled": True, "size": 110, "stroke": "white", "strokeWidth": 0.8},
                 "encoding": {"x": {"field": medida, "type": "quantitative", "scale": {"zero": False},
                                    "title": eje, "axis": {"format": formato, "tickCount": 7}},
                              "color": color_nivel if leyenda else {**color_nivel, "legend": None},
                              "shape": forma_nivel if leyenda else {**forma_nivel, "legend": None},
                              "opacity": {"condition": {"test": resaltar, "value": 1}, "value": 0.2},
                              "tooltip": tooltip_p3}},
            ],
        }

    p3_tasa = dumbbell(
        "tasa",
        {"expr": "'P3 · Grado frente a FP: tasa de afiliación a ' + (momento == 1 ? '1 año' : '4 años') + ' · ' + territorio"},
        {"expr": "territorio == 'España' ? 'Promoción 2019-2020. Un círculo por campo (grado) y un cuadrado por familia de FP' : "
                 "'Promoción 2019-2020. Ojo: la universidad publica la tasa de marzo y la FP la media anual'"},
        "datum.territorio == territorio && datum.momento == momento", "Tasa de afiliación (%)", ".0f", 330)
    p3_sueldo = dumbbell(
        "base",
        {"expr": "'P3 · Base media de cotización a ' + (momento == 1 ? '1 año' : '4 años') + ' · España'"},
        "Euros al año. La de la FP por familia solo se publica para España",
        "datum.territorio == 'España' && datum.momento == momento", "Euros al año", ",.0f", 330, leyenda=False)

    def barras_brecha(nivel, color, titulo):
        return {
            "title": {"text": titulo},
            "data": {"name": "p4"},
            "transform": [{"filter": f"datum.nivel == '{nivel}'"},
                          {"calculate": "brecha == 'tasa' ? datum.brecha_tasa : datum.brecha_sueldo", "as": "valor"},
                          {"filter": "isValid(datum.valor)"}],
            "width": 300, "height": {"step": 17},
            "encoding": {"y": {"field": "estudio", "type": "nominal", "sort": {"field": "valor", "order": "descending"},
                               "axis": {"title": None, "labelLimit": 240, "labelFontSize": 11,
                                        "labelFontWeight": {"condition": {"test": "indexof(datum.value, 'Total') == 0", "value": "bold"}, "value": "normal"}}}},
            "layer": [
                {"mark": {"type": "bar", "cornerRadiusEnd": 2, "height": 11, "color": color},
                 "encoding": {"x": {"field": "valor", "type": "quantitative", "title": None},
                              "opacity": {"condition": {"test": "campo == 'todos' || datum.es_total || datum.campo_cod == campo", "value": 1}, "value": 0.2},
                              "tooltip": [{"field": "estudio", "title": "Estudio"},
                                          {"field": "tasa_mujeres", "title": "Afiliación de las mujeres (%)", "format": ".2f"},
                                          {"field": "tasa_hombres", "title": "Afiliación de los hombres (%)", "format": ".2f"},
                                          {"field": "base_mujeres", "title": "Base de cotización de las mujeres (€/año)", "format": ",.0f"},
                                          {"field": "base_hombres", "title": "Base de cotización de los hombres (€/año)", "format": ",.0f"},
                                          {"field": "brecha_sueldo", "title": "Brecha en base de cotización (%)", "format": ".1f"}]}},
                {"mark": {"type": "rule", "color": "#444"}, "encoding": {"x": {"datum": 0}}},
            ],
        }

    p4 = {
        "title": {"text": {"expr": "brecha == 'tasa' ? 'P4 · Diferencia de empleo entre hombres y mujeres' : 'P4 · Diferencia de base de cotización entre hombres y mujeres'"},
                  "subtitle": {"expr": "brecha == 'tasa' ? 'España, promoción 2019-2020, a los 4 años. A la derecha del cero, más empleo los hombres; a la izquierda, las mujeres' : "
                                       "'España, promoción 2019-2020, a los 4 años. Porcentaje que cobran menos las mujeres que los hombres'"}},
        "hconcat": [barras_brecha("Grado universitario", AZUL, "Grado universitario (campos ISCED-F)"),
                    barras_brecha("FP de grado superior", NARANJA, "FP de grado superior (familias)")],
        "resolve": {"scale": {"x": "shared"}},
    }

    p5 = {
        "title": {"text": {"expr": "'P5 · Evolución de la tasa de afiliación a ' + (momento == 1 ? '1 año' : '4 años') + ' de terminar'"},
                  "subtitle": {"expr": "campo == 'todos' ? 'Todos los estudios. Elige un área para ver su evolución y la de sus familias de FP' : "
                                       "'Área seleccionada: grado en España y en la UA, y cada familia de FP del mismo campo'"}},
        "data": {"name": "p5"},
        "transform": [{"filter": "datum.campo_key == campo && datum.momento == momento"}],
        "width": 760, "height": 320,
        "layer": [
            {"mark": {"type": "rule", "color": GRIS, "strokeDash": [4, 4]},
             "encoding": {"x": {"datum": 2014, "type": "quantitative", "scale": ESCALA_PROMOCION}}},
            {"mark": {"type": "text", "align": "left", "dx": 5, "fontSize": 10.5, "color": "#555"},
             "encoding": {"x": {"datum": 2014, "type": "quantitative", "scale": ESCALA_PROMOCION}, "y": {"value": 8},
                          "text": {"value": "Cambio de criterio en UNIVbase (2014-2015)"}}},
            {"mark": {"type": "line", "point": {"filled": True, "size": 40}, "strokeWidth": 2},
             "encoding": {
                 "x": {"field": "anio", "type": "quantitative", "title": "Promoción", "scale": ESCALA_PROMOCION,
                       "axis": {"labelExpr": "datum.value + '-' + slice(toString(datum.value + 1), 2)",
                                "values": list(range(2009, 2023)), "grid": False}},
                 "y": {"field": "tasa", "type": "quantitative", "scale": {"zero": False}, "title": "Tasa de afiliación (%)"},
                 "color": {"field": "nivel", "type": "nominal", "title": None,
                           "scale": {"domain": ["Grado universitario", "FP de grado superior"], "range": [AZUL, NARANJA]}},
                 "strokeDash": {"field": "territorio", "type": "nominal", "title": None,
                                "scale": {"domain": ["España", "UA"], "range": [[1, 0], [6, 3]]}},
                 "detail": {"field": "estudio"},
                 "opacity": {"condition": {"test": "datum.nivel == 'Grado universitario' || campo == 'todos'", "value": 1}, "value": 0.6},
                 "tooltip": [{"field": "serie", "title": "Serie"}, {"field": "estudio", "title": "Estudio"},
                             {"field": "promocion", "title": "Promoción"},
                             {"field": "tasa", "title": "Tasa de afiliación (%)", "format": ".2f"},
                             {"field": "comparable", "title": "Comparable con la serie actual"}]}},
        ],
    }

    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "config": CONFIG,
        "datasets": {"p3": puntos, "p4": brecha, "p5": evolucion},
        "params": [
            {"name": "territorio", "value": "España",
             "bind": {"input": "radio", "options": ["España", "Comunitat Valenciana"], "name": "Territorio (P3)",
                      "element": "#control-territorio"}},
            {"name": "momento", "value": 4,
             "bind": {"input": "radio", "options": [4, 1], "labels": ["4 años", "1 año"],
                      "name": "Tiempo desde que terminaron", "element": "#control-momento"}},
            {"name": "campo", "value": "todos",
             "bind": {"input": "select", "options": ["todos"] + campos,
                      "labels": ["Todas"] + [CAMPO_CORTO[c] for c in campos],
                      "name": "Área de estudio (ISCED-F)", "element": "#control-campo"}},
            {"name": "brecha", "value": "tasa",
             "bind": {"input": "radio", "options": ["tasa", "sueldo"], "labels": ["en empleo", "en base de cotización"],
                      "name": "Brecha (P4)", "element": "#control-brecha"}},
        ],
        "vconcat": [{"hconcat": [p3_tasa, p3_sueldo],
                     "resolve": {"legend": {"color": "independent", "shape": "independent"}}}, p4, p5],
        "resolve": {"legend": {"color": "independent", "shape": "independent", "strokeDash": "independent"}},
    }

    intro = ("<p class='sub'>Visualización 2 de 2 · Responde a <strong>P3</strong> (¿grado o ciclo superior en cada área?), "
             "<strong>P4</strong> (diferencias entre mujeres y hombres) y <strong>P5</strong> (evolución entre promociones). "
             "Pensada para el estudiante y el orientador (CU1 y CU2), para la UA (CU3) y para periodistas e investigadores (CU4).</p>")
    controles = ("<div id='control-campo'></div><div id='control-momento'></div>"
                 "<div id='control-territorio'></div><div id='control-brecha'></div>")
    lectura = ("<ul><li><strong>Grado frente a FP (P3):</strong> cada fila es un área de estudio (campo ISCED-F, la "
               "clasificación común a universidad y FP). El círculo azul es el grado; cada cuadrado naranja, una familia "
               "profesional de ese campo. Si el círculo está a la derecha, el grado tiene más empleo o más base de cotización.</li>"
               "<li><strong>Brecha de género (P4):</strong> en empleo, la barra a la derecha del cero indica más afiliación "
               "de los hombres. En base de cotización, la barra indica cuánto menos cotizan las mujeres. En negrita, el total.</li>"
               "<li><strong>Evolución (P5):</strong> la línea discontinua vertical marca el cambio de criterio de UNIVbase: "
               "las promociones anteriores a 2014-2015 no se comparan con las posteriores. UNIVbase no publica las "
               "promociones 2010-2011 y 2011-2012, así que el grado salta de 2009-2010 a 2012-2013. La línea continua es "
               "España y la discontinua, la UA.</li>"
               "<li>El selector de <strong>área</strong> resalta ese campo en P3 y P4 y cambia las series de P5. Pasa el "
               "ratón por cualquier marca para ver sus datos.</li></ul>"
               "<p class='nota'>El sueldo es la base media anual de cotización a la Seguridad Social. Las tasas y las bases no se suman ni se promedian entre estudios: cada valor es el que "
               "publica la fuente. En P5 la universidad y la FP no miden exactamente igual la afiliación: compara la "
               "tendencia de cada línea, no su nivel exacto.</p>")
    html = pagina("¿Grado universitario o FP de grado superior?", intro, controles, spec, "".join(hallazgos), lectura,
                  FUENTES.format(fecha=date.today().strftime("%d/%m/%Y")))
    (VIZ / "v2_grado_frente_fp.html").write_text(html, encoding="utf-8")
    return len(puntos), len(brecha), len(evolucion)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    n_tit, n_enc = visualizacion_1()
    print(f"v1_carreras_ua.html: {n_tit} titulaciones (P1) y {n_enc} grados de la encuesta (P2)")
    n3, n4, n5 = visualizacion_2()
    print(f"v2_grado_frente_fp.html: {n3} puntos (P3), {n4} filas de brecha (P4) y {n5} puntos de evolución (P5)")
    print("Preguntas respondidas por las visualizaciones (métrica M8): 5 de 5")
