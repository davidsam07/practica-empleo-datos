# Validación de las tripletas RDF (schema.org)

## 1. Sintaxis

`rdf/salida/empleo_estudios.ttl` se lee sin errores: **10196 tripletas**.

## 2. Recuento

14 clases y 44 propiedades distintas.

| Clase | Recursos |
|---|---|
| schema:Observation | 936 |
| schema:QuantitativeValue | 315 |
| schema:Offer | 179 |
| schema:EducationalOccupationalProgram | 163 |
| schema:UnitPriceSpecification | 142 |
| schema:DefinedTerm | 85 |
| schema:EducationalOrganization | 40 |
| schema:StatisticalVariable | 8 |
| schema:DefinedTermSet | 3 |
| schema:CollegeOrUniversity | 3 |
| schema:PostalAddress | 3 |
| schema:GeoCoordinates | 3 |
| schema:Dataset | 1 |
| schema:AdministrativeArea | 1 |

| Propiedad | Usos |
|---|---|
| rdf:type | 1882 |
| schema:unitText | 1401 |
| schema:value | 1251 |
| schema:variableMeasured | 944 |
| schema:observationPeriod | 936 |
| schema:observationAbout | 936 |
| schema:name | 483 |
| schema:identifier | 206 |
| schema:about | 186 |
| schema:itemOffered | 179 |
| schema:offeredBy | 179 |
| schema:inventoryLevel | 171 |
| schema:provider | 163 |
| schema:educationalCredentialAwarded | 163 |
| schema:numberOfCredits | 163 |
| schema:marginOfError | 144 |
| schema:priceSpecification | 142 |
| schema:price | 142 |
| schema:priceCurrency | 142 |
| schema:inDefinedTermSet | 85 |
| skos:broader | 70 |
| schema:educationalLevel | 46 |
| schema:department | 40 |
| schema:parentOrganization | 40 |
| schema:termCode | 38 |
| schema:description | 9 |
| schema:measurementTechnique | 8 |
| schema:isBasedOn | 5 |
| schema:url | 4 |
| owl:sameAs | 4 |
| schema:longitude | 3 |
| schema:areaServed | 3 |
| schema:latitude | 3 |
| schema:alternateName | 3 |
| schema:foundingDate | 3 |
| schema:address | 3 |
| schema:addressRegion | 3 |
| schema:addressCountry | 3 |
| schema:geo | 3 |
| schema:additionalType | 3 |
| schema:spatialCoverage | 1 |
| schema:dateCreated | 1 |
| schema:temporalCoverage | 1 |
| schema:inLanguage | 1 |

## 3. Vocabulario

Se usan 14 clases y 41 propiedades de schema.org; se han comparado con el vocabulario oficial (https://schema.org/version/latest/schemaorg-current-https.ttl).

Todas existen en schema.org.

## 4. Reglas de calidad (SHACL)

Reglas: `rdf/formas_shacl.ttl`.

Resultado: **todas las reglas se cumplen**.

## 5. Fidelidad con el almacén

| Qué | Almacén (MySQL) | RDF | Coincide |
|---|---|---|---|
| Universidades | 3 | 3 | sí |
| Titulaciones | 163 | 163 | sí |
| Ofertas (titulación y centro) | 179 | 179 | sí |
| Centros | 40 | 40 | sí |
| Valores de la encuesta de la UA | 144 | 144 | sí |

## Consultas SPARQL de ejemplo

### `p1_titulaciones_ua.rq`

P1: titulaciones de la Universidad de Alicante con más empleo, su sueldo y su nota de corte

| titulacion | tasa | sueldo | nota_corte |
|---|---|---|---|
| Grado en Ingeniería Robótica | 93,55 | 32 041,23 | 10,95 |
| Grado en Ingeniería en Sonido e Imagen en Telecomunicación | 92,50 | 31 082,75 | 7,00 |
| Grado en Óptica y Optometría | 90,00 | 26 089,19 | 9,79 |
| Grado en Ingeniería Informática | 89,04 | 35 029,60 | 9,53 |
| Grado en Ingeniería Civil | 87,26 | 34 583,20 | 8,48 |
| Grado en Arquitectura Técnica | 84,44 |  | 8,31 |
| Grado en Administración y Dirección de Empresas | 83,39 | 25 958,97 | 7,88 |
| Grado en Maestro en Educación Primaria | 82,94 | 32 802,37 | 9,73 |
| Grado en Ingeniería Multimedia | 82,69 | 33 757,59 | 8,47 |
| Grado en Enfermería | 81,59 | 36 968,30 | 12,29 |

### `p3_grado_frente_fp.rq`

P3: grado universitario frente a FP de grado superior en el mismo campo ISCED-F

| campo | tasa_grado | familia_fp | tasa_fp | diferencia |
|---|---|---|---|---|
| Agricultura, ganadería, silvicultura, pesca, y veterinaria | 77,36 | Agraria (FP grado superior) | 66,10 | 11,26 |
| Agricultura, ganadería, silvicultura, pesca, y veterinaria | 77,36 | Marítimo-Pesquera (FP grado superior) | 61,90 | 15,46 |
| Artes y humanidades | 65,76 | Artes Gráficas (FP grado superior) | 67,80 | -2,04 |
| Artes y humanidades | 65,76 | Imagen y Sonido (FP grado superior) | 60,30 | 5,46 |
| Informática | 87,95 | Informática y Comunicaciones (FP grado superior) | 77,30 | 10,65 |
| Ingeniería, industria y construcción | 83,26 | Fabricación Mecánica (FP grado superior) | 77,90 | 5,36 |
| Ingeniería, industria y construcción | 83,26 | Instalación y Mantenimiento (FP grado superior) | 76,10 | 7,16 |
| Ingeniería, industria y construcción | 83,26 | Electricidad y Electrónica (FP grado superior) | 73,20 | 10,06 |
| Ingeniería, industria y construcción | 83,26 | Transp. y Manten. de Vehículos (FP grado superior) | 73,20 | 10,06 |
| Ingeniería, industria y construcción | 83,26 | Química (FP grado superior) | 72,30 | 10,96 |
| Ingeniería, industria y construcción | 83,26 | Energía y Agua (FP grado superior) | 69,00 | 14,26 |
| Ingeniería, industria y construcción | 83,26 | Industrias Alimentarias (FP grado superior) | 69,00 | 14,26 |

### `universidades_wikidata.rq`

Enriquecimiento: universidades con su enlace a Wikidata (owl:sameAs), coordenadas y año de fundación

| universidad | wikidata | latitud | longitud | fundacion | titulaciones |
|---|---|---|---|---|---|
| Universidad Miguel Hernández de Elche | wd:Q24676 | 38,27 | -0,68 | 1997 | 41 |
| Universidad de Alicante | wd:Q2037040 | 38,38 | -0,51 | 1979 | 53 |
| Universitat de València (Estudi General) | wd:Q383568 | 39,48 | -0,36 | 1499 | 69 |
