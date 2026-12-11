# Apartado 5: datos enlazados con schema.org

La idea es sencilla: sacar una parte del almacén a un formato que cualquier máquina pueda entender y enlazar con otros datos de la web. Para eso escribimos los datos como tripletas RDF (frases del tipo «la titulación X tiene una tasa de empleo de Y») con el vocabulario de [schema.org](https://schema.org), que es el que usan los buscadores.

Hay dos scripts:

- `generar_rdf.py` lee el almacén (cuando ya se ha ejecutado `etl/JOB_INI_empleo.kjb`) y escribe las tripletas en `salida/empleo_estudios.ttl`, en formato Turtle.
- `validar_rdf.py` revisa que el resultado esté bien y lo cuenta todo en `salida/informe_validacion.md`.

```bash
py -m pip install -r requirements.txt
py rdf/generar_rdf.py
py rdf/validar_rdf.py
```

## ¿Qué pasamos a RDF?

No todo, solo lo que responde a P1, P2 y P3, que es lo que más se puede reutilizar:

- las 3 universidades;
- sus centros y sus 163 titulaciones de grado, con lo que ofrece cada centro (plazas y precio del crédito);
- el empleo de cada titulación según QEDU y la encuesta de la UA;
- el empleo de cada campo ISCED-F y de cada familia de FP en España (promoción 2019-2020, a los cuatro años), que es lo que nos deja comparar grado y FP.

Las series largas de UNIVbase y EDUCAbase se quedan en el almacén, que es donde mejor se consultan.

## Qué es cada cosa en schema.org

| Qué es | Clase de schema.org | URI de ejemplo | Propiedades principales |
|---|---|---|---|
| Conjunto de datos | `Dataset` | `ex:dataset` | `name`, `description`, `isBasedOn` (las fuentes), `variableMeasured`, `temporalCoverage`, `spatialCoverage` |
| Universidad | `CollegeOrUniversity` | `ex:universidad/001` | `name`, `alternateName` (nombre en UNIVbase), `url`, `foundingDate`, `geo` (`GeoCoordinates`), `address` (`PostalAddress`), `department`, `owl:sameAs` (Wikidata) |
| Centro | `EducationalOrganization` | `ex:centro/03011409` | `name`, `identifier`, `parentOrganization` |
| Titulación | `EducationalOccupationalProgram` | `ex:titulacion/2502196` | `name`, `identifier` (código de QEDU), `provider`, `educationalCredentialAwarded`, `numberOfCredits`, `about` (su ámbito) |
| Lo que ofrece un centro | `Offer` | `ex:oferta/2502196-03011409-2025-2026` | `itemOffered`, `offeredBy`, `priceSpecification` (`UnitPriceSpecification`: precio por crédito), `inventoryLevel` (plazas) |
| Campo ISCED-F, ámbito y familia de FP | `DefinedTerm` en un `DefinedTermSet` | `ex:isced/06`, `ex:ambito/informatica`, `ex:familia/fp-grado-superior/sanidad` | `name`, `termCode`, `inDefinedTermSet`, `skos:broader` (el campo ISCED-F) |
| Qué se mide | `StatisticalVariable` | `ex:variable/tasa_afiliacion_media` | `name`, `description`, `measurementTechnique`, `unitText` |
| Cada valor medido | `Observation` | `ex:observacion/...` | `observationAbout`, `variableMeasured`, `value`, `unitText`, `observationPeriod`, `marginOfError` (encuesta) |

## Enlaces con otros datos

- **Wikidata.** Cada universidad apunta a su ficha de Wikidata con `owl:sameAs` (la UA es `wd:Q2037040`), y la Comunitat Valenciana a la suya (`wd:Q5720`). Así, quien use nuestros datos puede tirar de ese hilo y encontrar todo lo que Wikidata sabe de ellas. El identificador, las coordenadas, el año de fundación y la web los trae Pentaho del servicio SPARQL de Wikidata (`etl/ETL_INI_enriquecimiento_wikidata.ktr`).
- **ISCED-F 2013** (la clasificación de estudios de la UNESCO). Es el idioma común entre grado y FP: los ámbitos de UNIVbase y las familias de FP apuntan a su campo con `skos:broader`. Gracias a eso, una sola consulta SPARQL pone un grado al lado de la FP de su mismo campo (`consultas/p3_grado_frente_fp.rq`).

Las URI usan el dominio de ejemplo `http://example.org/empleo/`, como en los ejemplos de la asignatura. Si algún día se publicaran de verdad, solo habría que cambiarlo por el dominio definitivo.

## ¿Cómo sabemos que está bien?

`validar_rdf.py` comprueba cinco cosas:
1. que el fichero Turtle se puede leer sin errores;
2. cuántas tripletas hay, cuántos recursos de cada clase y cuántas veces se usa cada propiedad;
3. que todas las clases y propiedades existen de verdad en el vocabulario oficial de schema.org (nada inventado);
4. las reglas SHACL de `formas_shacl.ttl`: campos obligatorios, coordenadas que tengan sentido, enlace a Wikidata, porcentajes entre 0 y 100, etc.;
5. que salen las mismas universidades, titulaciones, ofertas, centros y valores de la encuesta que en el almacén.

Y para terminar lanza las consultas de `consultas/` y mete sus resultados en el informe.
