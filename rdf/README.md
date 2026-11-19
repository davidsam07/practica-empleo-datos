# Apartado 5: datos enlazados con schema.org

`generar_rdf.py` lee el almacén (después de ejecutar `etl/JOB_INI_empleo.kjb`) y escribe una parte de los datos como tripletas RDF en Turtle: `salida/empleo_estudios.ttl`. `validar_rdf.py` comprueba el resultado y escribe `salida/informe_validacion.md`.

```bash
py -m pip install -r requirements.txt
py rdf/generar_rdf.py
py rdf/validar_rdf.py
```

## Qué se transforma

La parte que responde a las preguntas P1, P2 y P3 y que tiene más valor para reutilizar:

- las 3 universidades;
- sus centros y sus 163 titulaciones de grado, con la oferta de cada centro (plazas y precio del crédito);
- el empleo de cada titulación según QEDU y la encuesta de la UA;
- el empleo de cada campo ISCED-F y de cada familia de FP en España (promoción 2019-2020, a los cuatro años), que es lo que permite comparar grado y FP.

Las series largas de UNIVbase y EDUCAbase se quedan en el almacén.

## Diseño de clases

| Recurso | Clase de schema.org | URI | Propiedades principales |
|---|---|---|---|
| Conjunto de datos | `Dataset` | `ex:dataset` | `name`, `description`, `isBasedOn` (las fuentes), `variableMeasured`, `temporalCoverage`, `spatialCoverage` |
| Universidad | `CollegeOrUniversity` | `ex:universidad/001` | `name`, `alternateName` (nombre en UNIVbase), `url`, `foundingDate`, `geo` (`GeoCoordinates`), `address` (`PostalAddress`), `department`, `owl:sameAs` (Wikidata) |
| Centro | `EducationalOrganization` | `ex:centro/03011409` | `name`, `identifier`, `parentOrganization` |
| Titulación | `EducationalOccupationalProgram` | `ex:titulacion/2502196` | `name`, `identifier` (código de QEDU), `provider`, `educationalCredentialAwarded`, `numberOfCredits`, `about` (su ámbito) |
| Oferta en un centro | `Offer` | `ex:oferta/2502196-03011409-2025-2026` | `itemOffered`, `offeredBy`, `priceSpecification` (`UnitPriceSpecification`: precio por crédito), `inventoryLevel` (plazas) |
| Campo ISCED-F, ámbito y familia de FP | `DefinedTerm` en un `DefinedTermSet` | `ex:isced/06`, `ex:ambito/informatica`, `ex:familia/fp-grado-superior/sanidad` | `name`, `termCode`, `inDefinedTermSet`, `skos:broader` (el campo ISCED-F) |
| Qué se mide | `StatisticalVariable` | `ex:variable/tasa_afiliacion_media` | `name`, `description`, `measurementTechnique`, `unitText` |
| Cada valor medido | `Observation` | `ex:observacion/...` | `observationAbout`, `variableMeasured`, `value`, `unitText`, `observationPeriod`, `marginOfError` (encuesta) |

## Enriquecimiento y vocabularios controlados

- **Wikidata.** Cada universidad enlaza con su entidad mediante `owl:sameAs`, por ejemplo `wd:Q2037040` para la UA, y la Comunitat Valenciana con `wd:Q5720`. El identificador, las coordenadas, la fundación y la web los obtiene Pentaho del servicio SPARQL de Wikidata (`etl/ETL_INI_enriquecimiento_wikidata.ktr`).
- **ISCED-F 2013** (UNESCO). Es el vocabulario común: los ámbitos de UNIVbase y las familias de FP apuntan a su campo con `skos:broader`. Así, una consulta SPARQL compara un grado con la FP del mismo campo (`consultas/p3_grado_frente_fp.rq`).

Las URI usan el espacio de nombres de ejemplo `http://example.org/empleo/`, como en los ejemplos de la asignatura. Si se publicaran, se cambiaría por el dominio definitivo.

## Comprobaciones

`validar_rdf.py` comprueba:
1. que el Turtle se puede leer;
2. el número de tripletas, de recursos por clase y de usos de cada propiedad;
3. que todas las clases y propiedades existen en el vocabulario oficial de schema.org;
4. las reglas SHACL de `formas_shacl.ttl`: campos obligatorios, coordenadas en rango, enlace a Wikidata, porcentajes de 0 a 100, etc.;
5. que el número de universidades, titulaciones, ofertas, centros y valores de la encuesta coincide con el almacén.

Por último ejecuta las consultas de `consultas/`.
