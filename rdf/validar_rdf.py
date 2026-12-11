"""Comprueba que las tripletas de rdf/salida/empleo_estudios.ttl están bien y escribe rdf/salida/informe_validacion.md.

Qué mira:
  1. Sintaxis: que el fichero Turtle se pueda leer.
  2. Recuentos: cuántas tripletas hay, cuántos recursos de cada clase y cuántas veces se usa cada
     propiedad (es lo que pide el enunciado).
  3. Vocabulario: que todas las clases y propiedades schema: existan de verdad en schema.org. Se
     compara con el vocabulario oficial, que se descarga una vez en rdf/vocabulario/ (no se sube al repo).
  4. Reglas de calidad (SHACL): las de rdf/formas_shacl.ttl, con pyshacl.
  5. Fidelidad: que los recuentos del RDF coincidan con los del almacén.
  Al final ejecuta las consultas SPARQL de rdf/consultas/ y mete sus resultados en el informe.

Uso (desde la raíz del proyecto, con el contenedor de MySQL en marcha):
    py rdf/validar_rdf.py
"""

import sys
import urllib.request
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import RDF, RDFS

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_rdf import RAIZ, SALIDA, consulta  # noqa: E402

SCHEMA = Namespace("https://schema.org/")
VOCABULARIO = RAIZ / "rdf" / "vocabulario" / "schemaorg-current-https.ttl"
URL_VOCABULARIO = "https://schema.org/version/latest/schemaorg-current-https.ttl"
FORMAS = RAIZ / "rdf" / "formas_shacl.ttl"
INFORME = RAIZ / "rdf" / "salida" / "informe_validacion.md"


def tabla(filas, cabecera):
    lineas = ["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
    lineas += ["| " + " | ".join(str(c) for c in f) + " |" for f in filas]
    return "\n".join(lineas)


def corto(valor):
    texto = str(valor)
    for largo, prefijo in (("https://schema.org/", "schema:"), ("http://example.org/empleo/", "ex:"),
                           ("http://www.wikidata.org/entity/", "wd:"), ("http://www.w3.org/2002/07/owl#", "owl:"),
                           ("http://www.w3.org/2004/02/skos/core#", "skos:"), ("http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdf:")):
        texto = texto.replace(largo, prefijo)
    try:
        numero = float(texto)
        return f"{numero:,.2f}".replace(",", " ").replace(".", ",") if "." in texto else texto
    except ValueError:
        return texto


def main():
    informe = ["# Validación de las tripletas RDF (schema.org)", ""]
    ok = True

    g = Graph()
    g.parse(SALIDA, format="turtle")
    informe += ["## 1. Sintaxis", "", f"`{SALIDA.relative_to(RAIZ).as_posix()}` se lee sin errores: **{len(g)} tripletas**.", ""]

    clases = g.query("SELECT ?c (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s a ?c } GROUP BY ?c ORDER BY DESC(?n)")
    props = g.query("SELECT ?p (COUNT(*) AS ?n) WHERE { ?s ?p ?o } GROUP BY ?p ORDER BY DESC(?n)")
    informe += ["## 2. Recuento", "", f"{len(clases)} clases y {len(props)} propiedades distintas.", "",
                tabla([(corto(c), n) for c, n in clases], ["Clase", "Recursos"]), "",
                tabla([(corto(p), n) for p, n in props], ["Propiedad", "Usos"]), ""]

    if not VOCABULARIO.exists():
        VOCABULARIO.parent.mkdir(parents=True, exist_ok=True)
        peticion = urllib.request.Request(URL_VOCABULARIO, headers={"User-Agent": "practica-empleo-datos/1.0 (proyecto universitario)"})
        VOCABULARIO.write_bytes(urllib.request.urlopen(peticion, timeout=120).read())
    vocab = Graph()
    vocab.parse(VOCABULARIO, format="turtle")
    clases_schema = set(vocab.subjects(RDF.type, RDFS.Class))
    props_schema = set(vocab.subjects(RDF.type, RDF.Property))
    usadas_c = {c for c, _ in clases if str(c).startswith(str(SCHEMA))}
    usadas_p = {p for p, _ in props if str(p).startswith(str(SCHEMA))}
    faltan = sorted(corto(x) for x in (usadas_c - clases_schema) | (usadas_p - props_schema))
    ok &= not faltan
    informe += ["## 3. Vocabulario", "",
                f"Se usan {len(usadas_c)} clases y {len(usadas_p)} propiedades de schema.org; se han comparado con el vocabulario oficial "
                f"({URL_VOCABULARIO}).", "",
                "Todas existen en schema.org." if not faltan else "No existen en schema.org: " + ", ".join(faltan), ""]

    formas = Graph()
    formas.parse(FORMAS, format="turtle")
    conforme, _, texto = validate(g, shacl_graph=formas, inference="none", advanced=True)
    ok &= conforme
    informe += ["## 4. Reglas de calidad (SHACL)", "", f"Reglas: `{FORMAS.relative_to(RAIZ).as_posix()}`.", "",
                "Resultado: **todas las reglas se cumplen**." if conforme else "Resultado: **hay incumplimientos**:\n\n```\n" + texto[:4000] + "\n```", ""]

    cuenta = lambda clase: len(set(g.subjects(RDF.type, SCHEMA[clase])))
    almacen = consulta("SELECT (SELECT COUNT(*) FROM dim_universidad) AS universidades, "
                       "(SELECT COUNT(DISTINCT id_estudio) FROM hecho_titulacion) AS titulaciones, "
                       "(SELECT COUNT(*) FROM hecho_titulacion) AS ofertas, "
                       "(SELECT COUNT(DISTINCT codigo_centro) FROM hecho_titulacion) AS centros, "
                       "(SELECT COUNT(meses_primer_empleo) + COUNT(pct_empleo_o_estudios) + COUNT(pct_recomendaria) FROM hecho_encuesta_ua) AS encuesta")[0]
    encuesta_rdf = len(list(g.query("SELECT ?o WHERE { ?o a <https://schema.org/Observation> ; <https://schema.org/variableMeasured> ?v . "
                                    "FILTER(?v IN (<http://example.org/empleo/variable/meses_primer_empleo>, "
                                    "<http://example.org/empleo/variable/pct_empleo_o_estudios>, <http://example.org/empleo/variable/pct_recomendaria>)) }")))
    pares = [("Universidades", int(almacen["universidades"]), cuenta("CollegeOrUniversity")),
             ("Titulaciones", int(almacen["titulaciones"]), cuenta("EducationalOccupationalProgram")),
             ("Ofertas (titulación y centro)", int(almacen["ofertas"]), cuenta("Offer")),
             ("Centros", int(almacen["centros"]), cuenta("EducationalOrganization")),
             ("Valores de la encuesta de la UA", int(almacen["encuesta"]), encuesta_rdf)]
    ok &= all(a == b for _, a, b in pares)
    informe += ["## 5. Fidelidad con el almacén", "",
                tabla([(n, a, b, "sí" if a == b else "**no**") for n, a, b in pares], ["Qué", "Almacén (MySQL)", "RDF", "Coincide"]), ""]

    informe += ["## Consultas SPARQL de ejemplo", ""]
    for rq in sorted((RAIZ / "rdf" / "consultas").glob("*.rq")):
        res = g.query(rq.read_text(encoding="utf-8"))
        filas = [[corto(v) if v is not None else "" for v in fila] for fila in res]
        informe += [f"### `{rq.name}`", "", rq.read_text(encoding="utf-8").splitlines()[0].lstrip("# "), "",
                    tabla(filas[:12], [str(v) for v in res.vars]) if filas else "Sin resultados.", ""]

    INFORME.write_text("\n".join(informe), encoding="utf-8")
    print(f"{len(g)} tripletas | vocabulario {'correcto' if not faltan else 'con términos que no existen: ' + ', '.join(faltan)} | "
          f"SHACL {'conforme' if conforme else 'NO conforme'} | fidelidad {'correcta' if all(a == b for _, a, b in pares) else 'NO coincide'}")
    print(f"Informe: {INFORME.relative_to(RAIZ)}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
