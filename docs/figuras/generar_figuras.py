"""Dibuja los diagramas del almacén de datos (apartado 3).

De un mismo modelo salen tres ficheros por figura:
  * .drawio : para retocarlo a mano en draw.io (diagrams.net), la herramienta de la asignatura
  * .svg    : la versión vectorial
  * .png    : la que va en la memoria

Figura 3.1: el modelo conceptual en UML. Cada caja dice qué papel tiene («Hecho», «Dimensión»
o «Nivel»), las flechas de roll-up dicen cómo se sube de un nivel al siguiente y con qué
multiplicidad, y el triángulo de generalización muestra que los estudios siguen un camino
distinto según sean de grado o de FP.
Figura 3.2: el esquema lógico, o sea, las tablas tal como están en MySQL (constelación de hechos).

Uso (desde la raíz del proyecto):
    py docs/figuras/generar_figuras.py
"""

from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf

DIR = Path(__file__).resolve().parent
FUENTE = "Helvetica, Arial, sans-serif"
COLORES = {  # cabecera, borde, fondo de la cabecera en draw.io
    "Hecho": ("#1F4E79", "#1F4E79"),
    "Agregado": ("#2E75B6", "#2E75B6"),
    "Dimensión": ("#38761D", "#38761D"),
    "Nivel": ("#93C47D", "#6AA84F"),
    "Puente": ("#B45F06", "#B45F06"),
}
GRIS, TINTA = "#7F7F7F", "#222222"
ALTO_LINEA, ALTO_CABECERA = 18, 42


class Caja:
    def __init__(self, ident, x, y, w, tipo, nombre, lineas, estereotipo=True):
        self.id, self.x, self.y, self.w = ident, x, y, w
        self.tipo, self.nombre, self.lineas, self.estereotipo = tipo, nombre, lineas, estereotipo
        self.cab = ALTO_CABECERA if estereotipo else 28
        self.h = self.cab + ALTO_LINEA * len(lineas) + (10 if lineas else 0)

    @property
    def centro(self):
        return self.x + self.w / 2, self.y + self.h / 2

    def borde(self, hacia):
        """Devuelve el punto del borde de la caja que mira hacia el punto 'hacia': ahí empieza o acaba la línea."""
        cx, cy = self.centro
        dx, dy = hacia[0] - cx, hacia[1] - cy
        if dx == 0 and dy == 0:
            return cx, cy
        t = min((self.w / 2) / abs(dx) if dx else float("inf"), (self.h / 2) / abs(dy) if dy else float("inf"))
        return cx + dx * t, cy + dy * t


class Figura:
    def __init__(self, nombre, ancho, alto):
        self.nombre, self.ancho, self.alto = nombre, ancho, alto
        self.cajas, self.enlaces, self.notas, self.textos = {}, [], [], []

    def caja(self, *args, **kw):
        c = Caja(*args, **kw)
        self.cajas[c.id] = c
        return c

    def enlace(self, a, b, tipo="asociacion", etiqueta=None, mult=None, puntos=(), inicio=None, fin=None):
        """Une dos cajas. tipo: asociacion (una línea), rollup (flecha abierta hacia b) o generalizacion
        (triángulo hacia b). puntos: codos intermedios para no atravesar otras cajas; inicio y fin: puntos
        fijos del borde, por si la línea tiene que salir por un sitio concreto."""
        self.enlaces.append((a, b, tipo, etiqueta, mult, list(puntos), inicio, fin))

    def nota(self, x, y, w, lineas):
        self.notas.append((x, y, w, lineas))

    def texto(self, x, y, t, tam=13):
        self.textos.append((x, y, t, tam))

    # ------------------------------------------------------------------ SVG
    def svg(self):
        fondo, medio, frente = [], [], []
        for a, b, tipo, etiqueta, mult, puntos, inicio, fin in self.enlaces:
            ca, cb = self.cajas[a], self.cajas[b]
            x1, y1 = inicio or ca.borde(puntos[0] if puntos else cb.centro)
            x2, y2 = fin or cb.borde(puntos[-1] if puntos else ca.centro)
            trazo = [(x1, y1)] + puntos + [(x2, y2)]
            fondo.append("<polyline points='" + " ".join(f"{x:.1f},{y:.1f}" for x, y in trazo) +
                         f"' fill='none' stroke='{GRIS}' stroke-width='1.5'/>")
            x1, y1 = trazo[-2]
            largo = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1
            ux, uy = (x2 - x1) / largo, (y2 - y1) / largo
            if tipo == "rollup":
                for giro in (1, -1):
                    px, py = x2 - 12 * ux + 6 * giro * uy, y2 - 12 * uy - 6 * giro * ux
                    fondo.append(f"<line x1='{x2:.1f}' y1='{y2:.1f}' x2='{px:.1f}' y2='{py:.1f}' stroke='{GRIS}' stroke-width='1.5'/>")
            elif tipo == "generalizacion":
                p1 = (x2 - 14 * ux + 8 * uy, y2 - 14 * uy - 8 * ux)
                p2 = (x2 - 14 * ux - 8 * uy, y2 - 14 * uy + 8 * ux)
                fondo.append(f"<polygon points='{x2:.1f},{y2:.1f} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}' "
                             f"fill='white' stroke='{GRIS}' stroke-width='1.5'/>")
            if mult:
                mx, my = x2 - 30 * ux - 15 * uy, y2 - 30 * uy + 15 * ux
                frente.append(f"<text x='{mx:.1f}' y='{my + 4:.1f}' text-anchor='middle' font-family='{FUENTE}' font-size='13' "
                              f"font-weight='bold' fill='{TINTA}'>{escape(mult)}</text>")
            if etiqueta:  # la etiqueta va en el tramo más largo, donde mejor se lee
                (sx, sy), (ex, ey) = max(zip(trazo, trazo[1:]), key=lambda s: (s[1][0] - s[0][0]) ** 2 + (s[1][1] - s[0][1]) ** 2)
                mx, my = (sx + ex) / 2, (sy + ey) / 2
                ancho = 7.4 * len(etiqueta) + 12
                medio.append(f"<rect x='{mx - ancho / 2:.1f}' y='{my - 11:.1f}' width='{ancho}' height='17' fill='white'/>")
                medio.append(f"<text x='{mx:.1f}' y='{my + 2:.1f}' text-anchor='middle' font-family='{FUENTE}' font-size='12' "
                             f"font-style='italic' fill='{GRIS}'>{escape(etiqueta)}</text>")
        for c in self.cajas.values():
            cab, borde = COLORES[c.tipo]
            frente.append(f"<rect x='{c.x}' y='{c.y}' width='{c.w}' height='{c.h}' fill='white' stroke='{borde}' stroke-width='1.6'/>")
            frente.append(f"<rect x='{c.x}' y='{c.y}' width='{c.w}' height='{c.cab}' fill='{cab}' stroke='{borde}' stroke-width='1.6'/>")
            if c.estereotipo:
                frente.append(f"<text x='{c.x + c.w / 2}' y='{c.y + 16}' text-anchor='middle' font-family='{FUENTE}' font-size='12' "
                              f"fill='white'>«{escape(c.tipo)}»</text>")
                yn = c.y + 34
            else:
                yn = c.y + 19
            frente.append(f"<text x='{c.x + c.w / 2}' y='{yn}' text-anchor='middle' font-family='{FUENTE}' font-size='15' "
                          f"font-weight='bold' fill='white'>{escape(c.nombre)}</text>")
            for i, linea in enumerate(c.lineas):
                frente.append(f"<text x='{c.x + 8}' y='{c.y + c.cab + 17 + ALTO_LINEA * i}' font-family='{FUENTE}' font-size='14' "
                              f"fill='{TINTA}'>{escape(linea)}</text>")
        for x, y, w, lineas in self.notas:
            h = 14 + 17 * len(lineas)
            frente.append(f"<path d='M{x},{y} h{w - 14} l14,14 v{h - 14} h{-w} z' fill='#FFF2CC' stroke='#D6B656' stroke-width='1.2'/>")
            for i, linea in enumerate(lineas):
                frente.append(f"<text x='{x + 8}' y='{y + 20 + 17 * i}' font-family='{FUENTE}' font-size='13' fill='{TINTA}'>{escape(linea)}</text>")
        for x, y, t, tam in self.textos:
            frente.append(f"<text x='{x}' y='{y}' font-family='{FUENTE}' font-size='{tam}' fill='{GRIS}'>{escape(t)}</text>")
        return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.ancho}' height='{self.alto}' viewBox='0 0 {self.ancho} {self.alto}'>"
                f"<rect width='100%' height='100%' fill='white'/>" + "".join(fondo) + "".join(medio) + "".join(frente) + "</svg>")

    # --------------------------------------------------------------- draw.io
    def drawio(self):
        celdas = ["<mxCell id='0'/>", "<mxCell id='1' parent='0'/>"]
        for c in self.cajas.values():
            cab, borde = COLORES[c.tipo]
            titulo = (f"«{c.tipo}»&lt;br&gt;&lt;b&gt;{escape(c.nombre)}&lt;/b&gt;" if c.estereotipo
                      else f"&lt;b&gt;{escape(c.nombre)}&lt;/b&gt;")
            estilo = (f"swimlane;html=1;fontStyle=0;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;"
                      f"startSize={c.cab};horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=0;"
                      f"marginBottom=0;fillColor={cab};strokeColor={borde};fontColor=#FFFFFF;swimlaneFillColor=#FFFFFF;fontSize=13;")
            celdas.append(f"<mxCell id='{c.id}' value='{titulo}' style='{estilo}' vertex='1' parent='1'>"
                          f"<mxGeometry x='{c.x}' y='{c.y}' width='{c.w}' height='{c.h}' as='geometry'/></mxCell>")
            if c.lineas:
                cuerpo = "&lt;br&gt;".join(escape(l) for l in c.lineas)
                celdas.append(f"<mxCell id='{c.id}_attr' value='{cuerpo}' style='text;html=1;strokeColor=none;fillColor=none;align=left;"
                              f"verticalAlign=top;spacingLeft=6;fontSize=13;fontColor=#222222;' vertex='1' parent='{c.id}'>"
                              f"<mxGeometry y='{c.cab}' width='{c.w}' height='{c.h - c.cab}' as='geometry'/></mxCell>")
        for n, (a, b, tipo, etiqueta, mult, puntos, inicio, final) in enumerate(self.enlaces):
            fin = {"asociacion": "endArrow=none;", "rollup": "endArrow=open;endSize=10;",
                   "generalizacion": "endArrow=block;endFill=0;endSize=12;"}[tipo]
            ca, cb = self.cajas[a], self.cajas[b]
            if inicio:
                fin += f"exitX={(inicio[0] - ca.x) / ca.w:.3f};exitY={(inicio[1] - ca.y) / ca.h:.3f};exitPerimeter=0;"
            if final:
                fin += f"entryX={(final[0] - cb.x) / cb.w:.3f};entryY={(final[1] - cb.y) / cb.h:.3f};entryPerimeter=0;"
            valor = escape(etiqueta) if etiqueta else ""
            celdas.append(f"<mxCell id='e{n}' value='{valor}' style='{fin}html=1;rounded=0;strokeColor={GRIS};fontColor={GRIS};"
                          f"fontStyle=2;fontSize=12;labelBackgroundColor=#FFFFFF;' edge='1' parent='1' source='{a}' target='{b}'>"
                          "<mxGeometry relative='1' as='geometry'>" +
                          ("<Array as='points'>" + "".join(f"<mxPoint x='{x}' y='{y}'/>" for x, y in puntos) + "</Array>" if puntos else "") +
                          "</mxGeometry></mxCell>")
            if mult:
                celdas.append(f"<mxCell id='e{n}_m' value='{escape(mult)}' style='edgeLabel;html=1;resizable=0;fontStyle=1;fontSize=13;"
                              f"labelBackgroundColor=none;' vertex='1' connectable='0' parent='e{n}'>"
                              f"<mxGeometry x='0.8' y='12' relative='1' as='geometry'><mxPoint as='offset'/></mxGeometry></mxCell>")
        for n, (x, y, w, lineas) in enumerate(self.notas):
            cuerpo = "&lt;br&gt;".join(escape(l) for l in lineas)
            celdas.append(f"<mxCell id='n{n}' value='{cuerpo}' style='shape=note;html=1;size=14;whiteSpace=wrap;align=left;verticalAlign=top;"
                          f"spacingLeft=6;fillColor=#FFF2CC;strokeColor=#D6B656;fontSize=13;' vertex='1' parent='1'>"
                          f"<mxGeometry x='{x}' y='{y}' width='{w}' height='{14 + 17 * len(lineas)}' as='geometry'/></mxCell>")
        for n, (x, y, t, tam) in enumerate(self.textos):
            celdas.append(f"<mxCell id='t{n}' value='{escape(t)}' style='text;html=1;align=left;fontSize={tam};fontColor={GRIS};' "
                          f"vertex='1' parent='1'><mxGeometry x='{x}' y='{y - 14}' width='{self.ancho - x - 10}' height='20' as='geometry'/></mxCell>")
        return ("<mxfile host='app.diagrams.net'><diagram name='" + escape(self.nombre) + "' id='" + self.nombre + "'>"
                f"<mxGraphModel grid='1' gridSize='10' guides='1' tooltips='1' connect='1' arrows='1' page='1' pageScale='1' "
                f"pageWidth='{self.ancho}' pageHeight='{self.alto}'><root>" + "".join(celdas) + "</root></mxGraphModel></diagram></mxfile>")

    def guardar(self):
        svg = self.svg()
        (DIR / f"{self.nombre}.svg").write_text(svg, encoding="utf-8")
        (DIR / f"{self.nombre}.drawio").write_text(self.drawio(), encoding="utf-8")
        doc = pymupdf.open(stream=svg.encode("utf-8"), filetype="svg")
        doc[0].get_pixmap(dpi=200).save(DIR / f"{self.nombre}.png")
        print("generada", self.nombre)


def conceptual():
    f = Figura("fig_3_1_modelo_conceptual", 1190, 920)
    # Dimensiones de la fila superior
    f.caja("sexo", 15, 15, 185, "Dimensión", "Sexo", ["mujeres, hombres"])
    f.caja("momento", 240, 15, 225, "Dimensión", "Años desde el egreso", ["de 0 a 4"])
    f.caja("plazo", 495, 15, 165, "Nivel", "Plazo", ["antes, corto, medio"])
    f.caja("curso", 700, 15, 215, "Dimensión", "Curso académico", ["curso, año de inicio"])
    f.caja("serie", 955, 15, 220, "Nivel", "Serie de UNIVbase", ["criterio de alta (marzo)"])
    # Hechos
    f.caja("ifp", 15, 180, 265, "Hecho", "Inserción en FP",
           ["tasa_afiliación", "tasa_afiliación_media", "base_media_cotización", "límites_de_quintil", "pct_indefinidos"])
    f.caja("iu", 300, 180, 280, "Hecho", "Inserción universitaria",
           ["tasa_afiliación (marzo)", "tasa_afiliación_media", "tasa_sin_internacionales", "base_media_cotización",
            "pct_indefinidos", "/pct_temporales", "pct_por_tramo_de_base"])
    f.caja("ofe", 600, 180, 285, "Hecho", "Oferta de titulación",
           ["plazas {A}", "nota_corte", "créditos, precio_crédito", "/coste_total_matrícula", "tasa_afiliación_media",
            "base_media_cotización", "pct_indefinidos, pct_autónomos", "pct_nivel_universitario", "centro {DD}"])
    f.caja("enc", 905, 180, 270, "Hecho", "Encuesta de la UA",
           ["muestra_realizada {A}", "/tasa_respuesta", "error_muestral", "meses_primer_empleo",
            "pct_empleo_o_estudios", "pct_recomendaria", "edición {DD}", "plan_estudios {DD}"])
    # Universidad y territorio (abajo a la izquierda)
    f.caja("univ", 300, 500, 240, "Dimensión", "Universidad", ["nombre, coordenadas", "identificador de Wikidata"])
    f.caja("tipo", 300, 650, 240, "Nivel", "Tipo de universidad", ["titularidad, modalidad"])
    f.caja("ca", 15, 650, 230, "Nivel", "Comunidad autónoma", ["código INE"])
    f.caja("espana", 15, 790, 230, "Nivel", "España", [])
    f.nota(300, 775, 240, ["Medidas sin marca: no aditivas", "(tasas y medias)", "{A} aditiva    / derivada",
                            "{DD} dimensión degenerada", "1..* jerarquía no estricta"])
    # Estudio: jerarquía generalizada (abajo a la derecha)
    f.caja("estudio", 700, 500, 210, "Dimensión", "Estudio", ["nombre"])
    f.caja("niveled", 950, 500, 225, "Nivel", "Nivel educativo", ["grado, FP superior, FP medio"])
    f.caja("tit", 590, 625, 230, "Nivel", "Titulación", ["código RUCT, nombre"])
    f.caja("cic", 900, 625, 230, "Nivel", "Ciclo formativo", ["nombre"])
    f.caja("amb", 590, 745, 230, "Nivel", "Ámbito", ["nombre"])
    f.caja("fam", 900, 745, 230, "Nivel", "Familia profesional", ["nombre"])
    f.caja("campo", 745, 860, 230, "Nivel", "Campo ISCED-F 2013", [])
    f.enlace("ifp", "curso", etiqueta="promoción", puntos=[(230, 130), (705, 130)])
    for h, rol in [("iu", "promoción"), ("ofe", "oferta, nota, promoción"), ("enc", "promociones")]:
        f.enlace(h, "curso", etiqueta=rol)
    for h in ("ifp", "iu", "ofe"):
        f.enlace(h, "momento")
    for h in ("ifp", "iu"):
        f.enlace(h, "sexo")
    f.enlace("ifp", "estudio", puntos=[(230, 440), (735, 440)])
    for h in ("iu", "ofe", "enc"):
        f.enlace(h, "estudio")
    for h in ("iu", "ofe"):
        f.enlace(h, "univ")
    f.enlace("enc", "univ", puntos=[(960, 465), (515, 465)])
    f.enlace("ifp", "ca", etiqueta="territorio")
    f.enlace("curso", "serie", "rollup", mult="1")
    f.enlace("momento", "plazo", "rollup", mult="1")
    f.enlace("estudio", "niveled", "rollup", mult="1")
    f.enlace("tit", "estudio", "generalizacion")
    f.enlace("cic", "estudio", "generalizacion")
    f.enlace("tit", "amb", "rollup", mult="1..*")
    f.enlace("cic", "fam", "rollup", mult="1")
    f.enlace("amb", "campo", "rollup", mult="1")
    f.enlace("fam", "campo", "rollup", mult="1")
    f.enlace("univ", "tipo", "rollup", mult="1")
    f.enlace("univ", "ca", "rollup", mult="1")
    f.enlace("ca", "espana", "rollup", mult="1")
    f.guardar()


def logico():
    f = Figura("fig_3_2_esquema_logico", 1350, 850)
    sin = dict(estereotipo=False)
    # Dimensiones en la columna central
    f.caja("curso", 505, 15, 340, "Dimensión", "dim_curso", ["id_curso (PK)", "anio_inicio, curso*, serie_univbase*"], **sin)
    f.caja("momento", 505, 115, 340, "Dimensión", "dim_momento", ["id_momento (PK, 0 a 4)", "descripcion, plazo"], **sin)
    f.caja("sexo", 505, 215, 340, "Dimensión", "dim_sexo", ["id_sexo (PK)", "codigo, descripcion, es_total"], **sin)
    f.caja("estudio", 505, 315, 340, "Dimensión", "dim_estudio",
           ["id_estudio (PK)", "nivel_educativo, nivel_jerarquia", "clave_origen, nombre, familia",
            "codigo_ambito_qedu", "campo_isced_codigo, campo_isced_nombre"], **sin)
    f.caja("puente", 505, 470, 340, "Puente", "puente_titulacion_ambito",
           ["id_titulacion, id_ambito (PK, FK)", "factor_peso"], **sin)
    f.caja("univ", 505, 575, 340, "Dimensión", "dim_universidad",
           ["id_universidad (PK)", "nombre, nombre_univbase, codigo_qedu", "id_tipo (FK), id_territorio (FK)",
            "latitud, longitud, wikidata_id"], **sin)
    f.caja("tipo", 505, 712, 165, "Dimensión", "dim_tipo_univ.", ["id_tipo (PK)", "titularidad, modalidad"], **sin)
    f.caja("terr", 680, 740, 165, "Dimensión", "dim_territorio", ["id_territorio (PK)", "codigo_ine, nombre"], **sin)
    # Hechos de universidad (izquierda) y de FP y encuesta (derecha)
    f.caja("hiu", 15, 15, 330, "Hecho", "hecho_insercion_universidad",
           ["PK: promoción, momento, sexo, estudio,", "      universidad", "tasa_afiliacion, tasa_sin_internac.",
            "base_media_cotizacion, pct_indefinidos", "4.318 filas (UA, UMH y UV) · UNIVbase"], **sin)
    f.caja("aic", 15, 195, 330, "Agregado", "agg_insercion_comunidad",
           ["PK: promoción, momento, sexo, estudio,", "      territorio, tipo", "mismas medidas",
            "143.058 filas · UNIVbase"], **sin)
    f.caja("aie", 15, 360, 330, "Agregado", "agg_insercion_espana",
           ["PK: promoción, momento, sexo, estudio, tipo", "+ tasas medias y % por tramo de base",
            "33.512 filas · UNIVbase"], **sin)
    f.caja("ht", 15, 505, 330, "Hecho", "hecho_titulacion",
           ["PK: estudio, universidad, codigo_centro,", "      curso_oferta", "FK: promoción, momento, curso_nota_corte",
            "plazas, nota_corte, precio, coste*", "tasa_media, base_media, pct_...", "179 filas · QEDU"], **sin)
    f.caja("hfp", 1005, 15, 330, "Hecho", "hecho_insercion_fp",
           ["PK: promoción, momento, estudio (ciclo)", "tasa, tasa_media, base_media,", "límites de quintil",
            "es_provisional, es_atipico", "4.816 filas · EDUCAbase"], **sin)
    f.caja("afa", 1005, 195, 330, "Agregado", "agg_insercion_fp_familia",
           ["PK: promoción, momento, sexo, estudio", "mismas medidas + pct_indefinidos", "7.212 filas · EDUCAbase"], **sin)
    f.caja("afc", 1005, 340, 330, "Agregado", "agg_insercion_fp_comunidad",
           ["PK: promoción, momento, estudio,", "      territorio", "tasa_afiliacion_media", "28.711 filas · EDUCAbase"], **sin)
    f.caja("heu", 1005, 505, 330, "Hecho", "hecho_encuesta_ua",
           ["PK: estudio, edicion, codigo_plan_ua", "FK: universidad, promoción desde y hasta", "muestra, tasa_respuesta*, error",
            "meses_primer_empleo, pct_recomendaria", "48 filas · informe de la UA"], **sin)
    usos = {"hiu": ["curso", "momento", "sexo", "estudio", "univ"],
            "aic": ["curso", "momento", "sexo", "estudio", "terr", "tipo"],
            "aie": ["curso", "momento", "sexo", "estudio", "tipo"],
            "ht": ["curso", "momento", "estudio", "univ"],
            "hfp": ["curso", "momento", "estudio"],
            "afa": ["curso", "momento", "sexo", "estudio"],
            "afc": ["curso", "momento", "estudio", "terr"],
            "heu": ["curso", "estudio", "univ"]}
    # Para que las líneas no se crucen por todas partes, cada dimensión tiene un carril vertical
    # a cada lado: la clave foránea sale del hecho en horizontal, recorre el carril y entra en la dimensión.
    orden = ["curso", "momento", "sexo", "estudio", "univ", "tipo", "terr"]
    carril_izq = {d: 365 + 19 * i for i, d in enumerate(orden)}
    carril_der = {d: 985 - 19 * i for i, d in enumerate(orden)}
    for h, dims in usos.items():
        caja = f.cajas[h]
        izquierda = caja.x < 500
        for i, d in enumerate(dims):
            dim = f.cajas[d]
            yh = caja.y + 22 + 15 * i
            yd = dim.y + 14
            if izquierda:
                x_c = carril_izq[d]
                inicio, fin = (caja.x + caja.w, yh), (dim.x, yd)
            else:
                x_c = carril_der[d]
                inicio, fin = (caja.x, yh), (dim.x + dim.w, yd)
            if d == "terr" and izquierda:  # entra por abajo y rodea dim_tipo_univ para no cruzarla
                fondo_y = dim.y + dim.h + 12
                f.enlace(h, d, puntos=[(x_c, yh), (x_c, fondo_y), (dim.x + 20, fondo_y)],
                         inicio=inicio, fin=(dim.x + 20, dim.y + dim.h))
                continue
            f.enlace(h, d, puntos=[(x_c, yh), (x_c, yd)], inicio=inicio, fin=fin)
    f.enlace("puente", "estudio")
    f.enlace("univ", "tipo", inicio=(587, 575 + f.cajas["univ"].h), fin=(587, 712))
    f.enlace("univ", "terr", inicio=(762, 575 + f.cajas["univ"].h), fin=(762, 740))
    f.texto(15, 700, "Azul oscuro: hechos base. Azul claro: agregados por nivel.")
    f.texto(15, 720, "Verde: dimensiones conformadas. Naranja: tabla puente.")
    f.texto(15, 740, "Las líneas son claves foráneas. * columna calculada.")
    f.texto(15, 760, "Cada hecho guarda id_ejecucion (FK a ctl_etl_ejecucion).")
    f.guardar()


if __name__ == "__main__":
    conceptual()
    logico()
