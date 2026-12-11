"""Apartado 5: convierte una parte del almacén en tripletas RDF con el vocabulario de schema.org.

Lee las tablas que ya ha cargado Pentaho en almacen_empleo, así que el contenedor de MySQL tiene
que estar en marcha (docker compose up -d). El resultado va a rdf/salida/empleo_estudios.ttl.

Qué clase de schema.org usamos para cada cosa (más detalle en rdf/README.md):
  - schema:Dataset                          el conjunto de datos y de dónde sale
  - schema:CollegeOrUniversity              las universidades, enlazadas con Wikidata (owl:sameAs)
  - schema:EducationalOrganization          los centros (facultades y escuelas)
  - schema:EducationalOccupationalProgram   las titulaciones de grado
  - schema:Offer                            lo que ofrece cada centro de cada titulación: plazas y precio del crédito
  - schema:DefinedTerm / DefinedTermSet     las listas cerradas de términos: campos ISCED-F 2013, ámbitos de UNIVbase
                                            y familias de FP (que apuntan a su campo ISCED-F con skos:broader)
  - schema:StatisticalVariable              qué se mide (tasa de afiliación, base de cotización, meses hasta el primer empleo...)
  - schema:Observation                      cada valor medido, sobre una titulación, una oferta, un ámbito o una familia

Uso (desde la raíz del proyecto):
    py rdf/generar_rdf.py
"""

import re
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, SKOS, XSD

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "rdf" / "salida" / "empleo_estudios.ttl"
CONTENEDOR = "almacen_empleo_mysql"

SCHEMA = Namespace("https://schema.org/")
EX = Namespace("http://example.org/empleo/")
WD = Namespace("http://www.wikidata.org/entity/")

PROMOCION, MOMENTO = "2019-2020", 4  # grado y FP se comparan en el mismo punto: la promoción 2019-2020, cuatro años después de acabar


def consulta(sql):
    """Lanza una consulta contra el almacén y devuelve una lista de diccionarios (los NULL pasan a None)."""
    orden = ["docker", "exec", "-i", CONTENEDOR, "mysql", "-upractica", "-ppractica", "-B", "--default-character-set=utf8mb4",
             "almacen_empleo", "-e", sql]
    r = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit("Error al consultar MySQL: " + r.stderr.strip())
    lineas = r.stdout.splitlines()
    cabecera = lineas[0].split("\t")
    return [{c: (None if v == "NULL" else v) for c, v in zip(cabecera, l.split("\t"))} for l in lineas[1:]]


def slug(texto):
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", texto).strip("-")


def dec(valor):
    return Literal(valor, datatype=XSD.decimal)


class Generador:
    def __init__(self):
        self.g = Graph()
        for p, n in (("schema", SCHEMA), ("ex", EX), ("wd", WD), ("owl", OWL), ("skos", SKOS), ("xsd", XSD)):
            self.g.bind(p, n)
        self.n_obs = 0

    def add(self, s, p, o):
        if o is not None:
            self.g.add((s, p, o if isinstance(o, (URIRef, Literal, BNode)) else Literal(o)))

    # --------------------------------------------------------------- variables estadísticas
    def variable(self, clave, nombre, descripcion, tecnica, unidad):
        v = EX[f"variable/{clave}"]
        self.add(v, RDF.type, SCHEMA.StatisticalVariable)
        self.add(v, SCHEMA.name, Literal(nombre, lang="es"))
        self.add(v, SCHEMA.description, Literal(descripcion, lang="es"))
        self.add(v, SCHEMA.measurementTechnique, Literal(tecnica, lang="es"))
        self.add(v, SCHEMA.unitText, unidad)
        self.add(EX.dataset, SCHEMA.variableMeasured, v)
        return v

    def observacion(self, ident, sobre, variable, valor, unidad, periodo, error=None):
        if valor is None:
            return
        o = EX[f"observacion/{ident}"]
        self.add(o, RDF.type, SCHEMA.Observation)
        self.add(o, SCHEMA.observationAbout, sobre)
        self.add(o, SCHEMA.variableMeasured, variable)
        self.add(o, SCHEMA.value, dec(valor))
        self.add(o, SCHEMA.unitText, unidad)
        self.add(o, SCHEMA.observationPeriod, Literal(periodo, lang="es"))
        if error is not None:
            m = BNode()
            self.add(o, SCHEMA.marginOfError, m)
            self.add(m, RDF.type, SCHEMA.QuantitativeValue)
            self.add(m, SCHEMA.value, dec(error))
            self.add(m, SCHEMA.unitText, "%")
        self.n_obs += 1

    # --------------------------------------------------------------- partes del grafo
    def dataset(self):
        d = EX.dataset
        self.add(d, RDF.type, SCHEMA.Dataset)
        self.add(d, SCHEMA.name, Literal("Empleo tras estudiar: universidad frente a FP", lang="es"))
        self.add(d, SCHEMA.description, Literal(
            "Inserción laboral de los titulados universitarios de la UA, la UMH y la UV y de los titulados de FP: tasa de afiliación a la "
            "Seguridad Social, base media de cotización, contratos indefinidos y meses hasta el primer empleo.", lang="es"))
        self.add(d, SCHEMA.inLanguage, "es")
        self.add(d, SCHEMA.dateCreated, Literal(date.today().isoformat(), datatype=XSD.date))
        self.add(d, SCHEMA.temporalCoverage, "2009/2023")
        for url in ("https://www.ciencia.gob.es/qedu.html", "https://www.ciencia.gob.es/Ministerio/Estadisticas/SIIU/Afiliacion.html",
                    "https://www.educacionfpydeportes.gob.es/servicios-al-ciudadano/estadisticas/laborales/insercion.html",
                    "https://utc.ua.es/it/documentos/observatorio-medida/informe-insercion-laboral-grados-ua-2025-web.pdf",
                    "https://www.wikidata.org/"):
            self.add(d, SCHEMA.isBasedOn, URIRef(url))
        cv = EX["territorio/10"]
        self.add(cv, RDF.type, SCHEMA.AdministrativeArea)
        self.add(cv, SCHEMA.name, Literal("Comunitat Valenciana", lang="es"))
        self.add(cv, OWL.sameAs, WD.Q5720)
        self.add(d, SCHEMA.spatialCoverage, cv)

    def vocabularios(self):
        isced = EX["vocabulario/isced-f-2013"]
        self.add(isced, RDF.type, SCHEMA.DefinedTermSet)
        self.add(isced, SCHEMA.name, Literal("ISCED-F 2013: campos amplios de educación y formación", lang="es"))
        self.add(isced, SCHEMA.url, URIRef("https://uis.unesco.org/sites/default/files/documents/isced-fields-of-education-and-training-2013-en.pdf"))
        ambitos = EX["vocabulario/ambitos-univbase"]
        self.add(ambitos, RDF.type, SCHEMA.DefinedTermSet)
        self.add(ambitos, SCHEMA.name, Literal("Ámbitos de estudio de la estadística UNIVbase", lang="es"))
        familias = EX["vocabulario/familias-fp"]
        self.add(familias, RDF.type, SCHEMA.DefinedTermSet)
        self.add(familias, SCHEMA.name, Literal("Familias profesionales de la Formación Profesional", lang="es"))
        self.terminos = {}
        filas = consulta("SELECT nivel_jerarquia, clave_origen, nombre, codigo_ambito_qedu, campo_isced_codigo FROM dim_estudio "
                         "WHERE nivel_educativo = 'Grado universitario' AND nivel_jerarquia IN ('Campo ISCED-F', 'Ámbito') ORDER BY id_estudio")
        for f in filas:
            if f["nivel_jerarquia"] == "Campo ISCED-F":
                t = EX[f"isced/{f['campo_isced_codigo']}"]
                self.add(t, RDF.type, SCHEMA.DefinedTerm)
                self.add(t, SCHEMA.termCode, f["campo_isced_codigo"])
                self.add(t, SCHEMA.inDefinedTermSet, isced)
            else:
                t = EX[f"ambito/{slug(f['nombre'])}"]
                self.add(t, RDF.type, SCHEMA.DefinedTerm)
                self.add(t, SCHEMA.inDefinedTermSet, ambitos)
                self.add(t, SCHEMA.termCode, f["codigo_ambito_qedu"])
                self.add(t, SKOS.broader, EX[f"isced/{f['campo_isced_codigo']}"])
            self.add(t, SCHEMA.name, Literal(f["nombre"], lang="es"))
            self.terminos[("Grado universitario", f["clave_origen"])] = t
        for f in consulta("SELECT nivel_educativo, clave_origen, nombre, campo_isced_codigo FROM dim_estudio "
                          "WHERE nivel_jerarquia = 'Familia profesional' ORDER BY nivel_educativo, nombre"):
            t = EX[f"familia/{slug(f['nivel_educativo'])}/{slug(f['nombre'])}"]
            self.add(t, RDF.type, SCHEMA.DefinedTerm)
            self.add(t, SCHEMA.name, Literal(f"{f['nombre']} ({f['nivel_educativo']})", lang="es"))
            self.add(t, SCHEMA.inDefinedTermSet, familias)
            self.add(t, SCHEMA.educationalLevel, Literal(f["nivel_educativo"], lang="es"))
            if f["campo_isced_codigo"]:
                self.add(t, SKOS.broader, EX[f"isced/{f['campo_isced_codigo']}"])
            self.terminos[(f["nivel_educativo"], f["clave_origen"])] = t

    def universidades(self):
        self.univ = {}
        for f in consulta("SELECT u.codigo_qedu, u.nombre, u.nombre_univbase, u.provincia, u.latitud, u.longitud, u.anio_fundacion, u.web, "
                          "u.wikidata_id, t.nombre AS comunidad, ti.titularidad FROM dim_universidad u "
                          "JOIN dim_territorio t ON t.id_territorio = u.id_territorio JOIN dim_tipo_universidad ti ON ti.id_tipo = u.id_tipo"):
            u = EX[f"universidad/{f['codigo_qedu']}"]
            self.univ[f["nombre"]] = u
            self.add(u, RDF.type, SCHEMA.CollegeOrUniversity)
            self.add(u, SCHEMA.name, Literal(f["nombre"], lang="es"))
            self.add(u, SCHEMA.alternateName, Literal(f["nombre_univbase"], lang="es"))
            self.add(u, SCHEMA.identifier, f["codigo_qedu"])
            self.add(u, SCHEMA.url, URIRef(f["web"]) if f["web"] else None)
            self.add(u, SCHEMA.foundingDate, Literal(f["anio_fundacion"], datatype=XSD.gYear) if f["anio_fundacion"] else None)
            geo = BNode()
            self.add(u, SCHEMA.geo, geo)
            self.add(geo, RDF.type, SCHEMA.GeoCoordinates)
            self.add(geo, SCHEMA.latitude, dec(f["latitud"]))
            self.add(geo, SCHEMA.longitude, dec(f["longitud"]))
            dire = BNode()
            self.add(u, SCHEMA.address, dire)
            self.add(dire, RDF.type, SCHEMA.PostalAddress)
            self.add(dire, SCHEMA.addressRegion, Literal(f["provincia"], lang="es"))
            self.add(dire, SCHEMA.addressCountry, "ES")
            self.add(u, SCHEMA.areaServed, EX["territorio/10"] if f["comunidad"] == "Comunitat Valenciana" else None)
            self.add(u, SCHEMA.additionalType, Literal(f"Universidad {f['titularidad'].lower()}", lang="es"))
            self.add(u, OWL.sameAs, WD[f["wikidata_id"]])

    def titulaciones(self):
        ambitos = {}
        for f in consulta("SELECT t.clave_origen AS cod, a.clave_origen AS ambito FROM puente_titulacion_ambito p "
                          "JOIN dim_estudio t ON t.id_estudio = p.id_titulacion JOIN dim_estudio a ON a.id_estudio = p.id_ambito"):
            ambitos.setdefault(f["cod"], []).append(f["ambito"])
        variables = {
            "tasa": self.variable("tasa_afiliacion_media", "Tasa de afiliación media",
                                  "Porcentaje medio de titulados en alta en la Seguridad Social durante el año", "Registro de afiliación a la Seguridad Social", "%"),
            "base": self.variable("base_media_cotizacion", "Base media de cotización",
                                  "Base anual media de cotización por cuenta ajena a tiempo completo: aproxima el sueldo bruto", "Registro de afiliación a la Seguridad Social", "EUR"),
            "indef": self.variable("pct_indefinidos", "Contratos indefinidos", "Porcentaje de afiliados por cuenta ajena con contrato indefinido",
                                   "Registro de afiliación a la Seguridad Social", "%"),
            "univ": self.variable("pct_cotizacion_universitaria", "Empleo de nivel universitario",
                                  "Porcentaje de afiliados que cotizan en un grupo de nivel universitario", "Registro de afiliación a la Seguridad Social", "%"),
            "nota": self.variable("nota_corte", "Nota de corte", "Nota de admisión del último admitido (definitiva)", "Proceso de admisión", "puntos"),
        }
        self.variables = variables
        vistas = set()
        filas = consulta("SELECT e.clave_origen AS cod, e.nombre, u.nombre AS universidad, t.codigo_centro, t.nombre_centro, c.curso AS curso_oferta, "
                         "t.plazas, t.creditos, t.precio_credito, t.nota_corte, cn.curso AS curso_nota, t.tasa_afiliacion_media, "
                         "t.base_media_cotizacion, t.pct_indefinidos, t.pct_cotizacion_universitaria, p.curso AS promocion, t.id_momento "
                         "FROM hecho_titulacion t JOIN dim_estudio e ON e.id_estudio = t.id_estudio "
                         "JOIN dim_universidad u ON u.id_universidad = t.id_universidad JOIN dim_curso c ON c.id_curso = t.id_curso_oferta "
                         "LEFT JOIN dim_curso cn ON cn.id_curso = t.id_curso_nota_corte LEFT JOIN dim_curso p ON p.id_curso = t.id_promocion "
                         "ORDER BY e.clave_origen, t.codigo_centro")
        for f in filas:
            prog = EX[f"titulacion/{f['cod']}"]
            centro = EX[f"centro/{f['codigo_centro']}"]
            univ = self.univ[f["universidad"]]
            self.add(centro, RDF.type, SCHEMA.EducationalOrganization)
            self.add(centro, SCHEMA.name, Literal(f["nombre_centro"], lang="es"))
            self.add(centro, SCHEMA.identifier, f["codigo_centro"])
            self.add(centro, SCHEMA.parentOrganization, univ)
            self.add(univ, SCHEMA.department, centro)
            if f["cod"] not in vistas:
                vistas.add(f["cod"])
                self.add(prog, RDF.type, SCHEMA.EducationalOccupationalProgram)
                self.add(prog, SCHEMA.name, Literal(f["nombre"], lang="es"))
                self.add(prog, SCHEMA.identifier, f["cod"])
                self.add(prog, SCHEMA.provider, univ)
                self.add(prog, SCHEMA.educationalCredentialAwarded, Literal("Título de Grado", lang="es"))
                self.add(prog, SCHEMA.numberOfCredits, dec(f["creditos"]) if f["creditos"] else None)
                for a in ambitos.get(f["cod"], []):
                    self.add(prog, SCHEMA.about, self.terminos[("Grado universitario", a)])
                periodo = f"Promoción {f['promocion']}, {f['id_momento']} años después del egreso"
                for clave, campo in (("tasa", "tasa_afiliacion_media"), ("base", "base_media_cotizacion"), ("indef", "pct_indefinidos"),
                                     ("univ", "pct_cotizacion_universitaria")):
                    self.observacion(f"titulacion-{f['cod']}-{clave}", prog, variables[clave], f[campo],
                                     "EUR" if clave == "base" else "%", periodo)
            oferta = EX[f"oferta/{f['cod']}-{f['codigo_centro']}-{f['curso_oferta']}"]
            self.add(oferta, RDF.type, SCHEMA.Offer)
            self.add(oferta, SCHEMA.name, Literal(f"{f['nombre']} en {f['nombre_centro']}, curso {f['curso_oferta']}", lang="es"))
            self.add(oferta, SCHEMA.itemOffered, prog)
            self.add(oferta, SCHEMA.offeredBy, centro)
            if f["precio_credito"]:
                precio = BNode()
                self.add(oferta, SCHEMA.priceSpecification, precio)
                self.add(precio, RDF.type, SCHEMA.UnitPriceSpecification)
                self.add(precio, SCHEMA.price, dec(f["precio_credito"]))
                self.add(precio, SCHEMA.priceCurrency, "EUR")
                self.add(precio, SCHEMA.unitText, Literal("crédito ECTS", lang="es"))
            if f["plazas"]:
                plazas = BNode()
                self.add(oferta, SCHEMA.inventoryLevel, plazas)
                self.add(plazas, RDF.type, SCHEMA.QuantitativeValue)
                self.add(plazas, SCHEMA.value, Literal(int(f["plazas"])))
                self.add(plazas, SCHEMA.unitText, Literal("plazas de nuevo ingreso", lang="es"))
            self.observacion(f"oferta-{f['cod']}-{f['codigo_centro']}-nota", oferta, variables["nota"], f["nota_corte"], "puntos",
                             f"Curso {f['curso_nota']}")

    def encuesta_ua(self):
        v = {"meses": self.variable("meses_primer_empleo", "Meses hasta el primer empleo", "Meses que tardó en encontrar el primer empleo remunerado (media)",
                                    "Encuesta telefónica y por correo electrónico a los titulados (UA, 2025)", "meses"),
             "empleo": self.variable("pct_empleo_o_estudios", "Tiene empleo o continúa estudiando", "Porcentaje de titulados que trabajan o siguen estudiando",
                                     "Encuesta telefónica y por correo electrónico a los titulados (UA, 2025)", "%"),
             "recom": self.variable("pct_recomendaria", "Recomendaría el grado", "Porcentaje que recomendaría estudiar el grado en la UA",
                                    "Encuesta telefónica y por correo electrónico a los titulados (UA, 2025)", "%")}
        for f in consulta("SELECT f.codigo_plan_ua, e.clave_origen AS cod, f.edicion, cd.curso AS desde, ch.curso AS hasta, f.meses_primer_empleo, "
                          "f.pct_empleo_o_estudios, f.pct_recomendaria, f.error_muestral FROM hecho_encuesta_ua f "
                          "JOIN dim_estudio e ON e.id_estudio = f.id_estudio JOIN dim_curso cd ON cd.id_curso = f.id_promocion_desde "
                          "JOIN dim_curso ch ON ch.id_curso = f.id_promocion_hasta"):
            prog = EX[f"titulacion/{f['cod']}"]
            periodo = f"Promociones {f['desde']} a {f['hasta']} (encuesta de {f['edicion']}, plan {f['codigo_plan_ua']})"
            for clave, campo, unidad in (("meses", "meses_primer_empleo", "meses"), ("empleo", "pct_empleo_o_estudios", "%"),
                                         ("recom", "pct_recomendaria", "%")):
                self.observacion(f"encuesta-{f['edicion']}-{f['codigo_plan_ua']}-{clave}", prog, v[clave], f[campo], unidad, periodo,
                                 error=f["error_muestral"])

    def comparacion_grado_fp(self):
        """Valores de España de la misma promoción y momento para grado y FP: con ellos, P3 se responde desde el RDF."""
        periodo = f"Promoción {PROMOCION}, {MOMENTO} años después del egreso, España, ambos sexos"
        vs = self.variables
        for f in consulta("SELECT e.clave_origen, a.tasa_afiliacion_media, a.base_media_cotizacion, a.pct_indefinidos FROM agg_insercion_espana a "
                          "JOIN dim_estudio e ON e.id_estudio = a.id_estudio JOIN dim_curso c ON c.id_curso = a.id_promocion "
                          "JOIN dim_sexo s ON s.id_sexo = a.id_sexo JOIN dim_tipo_universidad ti ON ti.id_tipo = a.id_tipo "
                          f"WHERE c.curso = '{PROMOCION}' AND a.id_momento = {MOMENTO} AND s.codigo = 'T' AND ti.titularidad = 'Total' "
                          "AND ti.modalidad = 'Total' AND e.nivel_jerarquia IN ('Campo ISCED-F', 'Ámbito')"):
            t = self.terminos[("Grado universitario", f["clave_origen"])]
            base = slug(f["clave_origen"])
            self.observacion(f"grado-espana-{base}-tasa", t, vs["tasa"], f["tasa_afiliacion_media"], "%", periodo)
            self.observacion(f"grado-espana-{base}-base", t, vs["base"], f["base_media_cotizacion"], "EUR", periodo)
            self.observacion(f"grado-espana-{base}-indef", t, vs["indef"], f["pct_indefinidos"], "%", periodo)
        for f in consulta("SELECT e.nivel_educativo, e.clave_origen, a.tasa_afiliacion_media, a.base_media_cotizacion, a.pct_indefinidos "
                          "FROM agg_insercion_fp_familia a JOIN dim_estudio e ON e.id_estudio = a.id_estudio "
                          "JOIN dim_curso c ON c.id_curso = a.id_promocion JOIN dim_sexo s ON s.id_sexo = a.id_sexo "
                          f"WHERE c.curso = '{PROMOCION}' AND a.id_momento = {MOMENTO} AND s.codigo = 'T' AND e.nivel_jerarquia = 'Familia profesional'"):
            t = self.terminos[(f["nivel_educativo"], f["clave_origen"])]
            base = f"{slug(f['nivel_educativo'])}-{slug(f['clave_origen'])}"
            self.observacion(f"fp-espana-{base}-tasa", t, vs["tasa"], f["tasa_afiliacion_media"], "%", periodo)
            self.observacion(f"fp-espana-{base}-base", t, vs["base"], f["base_media_cotizacion"], "EUR", periodo)
            self.observacion(f"fp-espana-{base}-indef", t, vs["indef"], f["pct_indefinidos"], "%", periodo)


def main():
    gen = Generador()
    gen.dataset()
    gen.vocabularios()
    gen.universidades()
    gen.titulaciones()
    gen.encuesta_ua()
    gen.comparacion_grado_fp()
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    gen.g.serialize(SALIDA, format="turtle", encoding="utf-8")
    print(f"{len(gen.g)} tripletas y {gen.n_obs} observaciones en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
