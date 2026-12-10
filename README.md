# Empleo tras estudiar: universidad frente a FP

Práctica de reutilización de datos abiertos (Universidad de Alicante, curso 2026-2027).

El proyecto integra las estadísticas oficiales de inserción laboral de los titulados universitarios y de Formación Profesional para ayudar a decidir qué estudiar. Se centra en la Universidad de Alicante (UA) y la Comunitat Valenciana, y las compara con el resto de España.

**Preguntas que queremos responder**

1. ¿Qué carreras de la UA tienen mejor salida y mejor sueldo, y cuánto cuesta entrar en ellas?
2. ¿Cuánto se tarda en encontrar el primer empleo en cada grado de la UA?
3. ¿Cómo varía por área la afiliación del grado universitario y del ciclo de FP de grado superior en la Comunitat Valenciana, y cómo se comparan sus bases medias de cotización en España?
4. ¿Encuentran trabajo y cobran lo mismo mujeres y hombres con los mismos estudios?
5. ¿Cómo ha cambiado la inserción laboral entre promociones?

**Contenido:** [Estructura](#estructura) · [Almacén de datos](#almacén-de-datos) · [ETL con Pentaho](#etl-con-pentaho-apartado-4) · [Datos enlazados](#datos-enlazados-apartado-5) · [Visualizaciones](#visualizaciones-apartado-6) · [Instalación y reproducción](#instalación-y-reproducción) · [Datos](#datos) · [Autores](#autores) · [Cómo citar](#cómo-citar) · [Licencia](#licencia) · [Referencias](#referencias)

## Estructura

```
data/raw/        datos originales, sin modificar
  qedu/          titulaciones de la UA, la UMH y la UV (QEDU): respuestas JSON y CSV aplanado
  univbase/      tablas de afiliación de egresados universitarios (UNIVbase), en .csv.gz
  fp/            tablas de inserción laboral de FP (EDUCAbase) e índice de tablas
  ua/            informe de inserción de grados de la UA 2025 (el PDF no se publica, se descarga con su script)
                 y sus tablas copiadas tal cual a CSV (informe_ua_2025_tablas.csv)
data/reference/  tablas de referencia hechas por el grupo (familias FP → ISCED-F; ámbitos QEDU → UNIVbase; jerarquía
                 de UNIVbase; nombres de ciclo, de grado de la UA y de universidad revisados)
data/processed/  datos limpios e integrados
scripts/         extracción de datos y tablas de referencia (Python)
sql/             scripts de creación del almacén de datos (MySQL 8.0)
etl/             transformaciones y trabajos de Pentaho (.ktr, .kjb)
rdf/             tripletas schema.org: generación, reglas SHACL, consultas SPARQL y validación
viz/             visualizaciones (páginas HTML, su generador y los datos que dibujan)
docs/            perfil de calidad, fidelidad (M4), protocolo de usabilidad (M9), memoria en PDF y figuras
docker/          script que solo usa el contenedor local
docker-compose.yml  base de datos MySQL del almacén para desarrollo local
```

## Almacén de datos

Diseño dimensional (Kimball) en constelación de hechos, implementado en MySQL 8.0:

- **Hechos base** al nivel más detallado que publica cada fuente: `hecho_insercion_universidad` (por universidad), `hecho_insercion_fp` (por ciclo), `hecho_titulacion` (QEDU) y `hecho_encuesta_ua`.
- **Agregados por nivel**, tal como los publican las fuentes: `agg_insercion_comunidad`, `agg_insercion_espana`, `agg_insercion_fp_familia` y `agg_insercion_fp_comunidad`. Las fuentes solo dan tasas y medias, sin recuentos, así que los niveles superiores no se pueden recalcular desde la base.
- **Dimensiones conformadas**: curso académico (dimensión tiempo con varios papeles), años desde el egreso, sexo, estudio, universidad, territorio y tipo de universidad, más la tabla puente `puente_titulacion_ambito` para los dobles grados.

Las figuras del diseño están en `docs/figuras`: el modelo conceptual en notación UML y el esquema lógico, en PNG, SVG y `.drawio` (editable en draw.io). Se regeneran con `py docs/figuras/generar_figuras.py`.

| Script | Contenido |
|---|---|
| `sql/01_crear_almacen.sql` | Bases de datos `almacen_empleo` y `staging_empleo`; dimensiones, hechos, agregados, tabla puente y auditoría de cargas (`ctl_*`) |
| `sql/02_dimensiones_fijas.sql` | Cursos, momento de la medida, sexo, tipo de universidad y territorios con código INE |
| `sql/03_vistas.sql` | Una vista por pregunta del proyecto (P1 a P5) y dos vistas de control de calidad (`v_ctl_*`) |
| `sql/04_seguridad.sql` | Roles `rol_lectura` (visualizaciones) y `rol_carga` (Pentaho) |
| `sql/05_staging.sql` | Tablas de staging que llenan las transformaciones de Pentaho y el conjunto de datos `ds_titulaciones` |

Casi todas las medidas son no aditivas (tasas y medias): las vistas no las suman. Los scripts se pueden ejecutar en MySQL Workbench en orden, o levantar la base de datos con Docker:

```bash
docker compose up -d
```

La primera vez ejecuta los cinco scripts de `sql/` y da los roles al usuario local. Conexión (Pentaho, MySQL Workbench): `localhost:3307`, base `almacen_empleo`, usuario y contraseña `practica` (solo para uso local). Para borrarla y crearla de nuevo: `docker compose down -v` y otra vez `docker compose up -d`.

La tabla `data/reference/equivalencias_ambitos_qedu_univbase.csv` traduce los códigos de ámbito de QEDU a los ámbitos de UNIVbase. Se genera con `py scripts/construir_equivalencias_ambitos.py`, que comprueba cada equivalencia con los datos: la media nacional de cada ámbito publicada por QEDU tiene que coincidir con la de UNIVbase.

## ETL con Pentaho (apartado 4)

Requisitos: Pentaho Data Integration CE 10.2 (`pdi-ce-10.2.0.0-222`), Java 11 a 18 y `mysql-connector-java-8.0.17.jar` copiado en `data-integration/lib`. Las transformaciones se abren en Spoon o se ejecutan con Pan. Leen los datos en bruto de `data/raw` tal como se descargaron y escriben en la base `staging_empleo`.

| Transformación | Qué limpia | Resultado |
|---|---|---|
| `etl/ETL_INI_limpieza_qedu.ktr` | Espacios sobrantes y repetidos; símbolos (€, %), separador de miles y coma decimal; `NC` y `N/D` a nulo; nota de corte definitiva (curso anterior) y provisional; titulaciones repetidas en otro centro | 179 ofertas en `stg_qedu_oferta` y 163 titulaciones únicas en `stg_qedu_titulacion`; 16 repeticiones apartadas |
| `etl/ETL_INI_limpieza_fp.ktr` | Une tres tablas con columnas distintas (afiliación, bases, contratos) de grado medio y superior; `..` y `.` (secreto estadístico) fuera; marca `(p)` de provisional; llamadas a nota `(1)`, `(3)`; etiquetas a códigos; valores atípicos y validación (ver abajo) | 58.464 filas leídas, 13.289 sin valor publicado, 45.175 en `stg_fp_familia_sexo`, 52 de ellas marcadas como atípicas |
| `etl/ETL_INI_limpieza_fp_ciclo.ktr` | Lo mismo por ciclo formativo, más la **unificación de nombres**: los ciclos se normalizan (mayúsculas, sin tildes ni llamadas a nota). Los que siguen sin coincidir entre la tabla de afiliación y la de bases se comparan con **Jaro-Winkler** (*Fuzzy match*), que deja propuestas en `data/processed/revision/`. Las parejas revisadas a mano están en la tabla de referencia `data/reference/equivalencias_ciclos_fp.csv`, y el ETL las aplica | 35.040 filas leídas, 7.603 sin valor publicado, 27.437 en `stg_fp_ciclo`, 52 marcadas como atípicas; 6 nombres revisados (4 equivalencias, 2 sin pareja) |
| `etl/ETL_INI_limpieza_univbase_universidad.ktr` | Lee los `.csv.gz` directamente; quita las filas `Total…` (repiten la tabla nacional) y el % de temporales (100 − indefinidos); casillas vacías; `24.147,35` a número y `4 años` a 4 | 950.400 filas leídas, 232.761 en `stg_univbase_universidad` |
| `etl/ETL_INI_limpieza_informe_ua.ktr` | Encuesta de la UA (PDF pasado a CSV, ver abajo): porcentajes escritos como texto (`19 %`, `40,0%`), coma decimal, la errata `DOBEL GRADO`, la fila de total. **Control de la carga**: la suma de los grados tiene que dar el total que publica la UA. **String matching** con QEDU: la misma normalización en las dos fuentes, *Fuzzy match* para las propuestas y la tabla de referencia `data/reference/equivalencias_grados_ua_qedu.csv`. Marca como poco fiables los grados con un error muestral por encima del 10 % y valida la coherencia (mujeres + hombres = 100) y los rangos | 48 grados en `stg_ua_encuesta`, todos con su titulación de QEDU (43 coinciden tras normalizar y 5 por la tabla de referencia); las sumas cuadran con el total (9.995 titulados, 2.732 encuestas); 18 grados poco fiables |
| `etl/ETL_INI_limpieza_univbase_agregados.ktr` | Las tablas de UNIVbase de toda España y por comunidad: las mismas reglas que la de universidades, más los indicadores que solo tiene España (tasa media y tramos de sueldo, con euros y porcentajes en la misma columna). El nombre de la comunidad se normaliza con expresiones regulares (`Madrid (Comunidad de)` → `Comunidad de Madrid`) para que coincida con `dim_territorio` | España: 505.440 filas leídas, 353.059 en `stg_univbase_espana`. Comunidades: 1.846.800 leídas, 97.200 totales nacionales repetidos, 431.448 en `stg_univbase_comunidad` |
| `etl/ETL_INI_limpieza_fp_comunidad.ktr` | Tasa de afiliación media de FP por familia y comunidad (`afil_2_10` y `afil_3_10`): secreto estadístico, `(p)`, llamadas a nota y nombre de la comunidad (`Madrid, Comunidad de` → `Comunidad de Madrid`) | 28.711 filas en `stg_fp_comunidad` |
| `etl/ETL_INI_enriquecimiento_wikidata.ktr` | **Servicio web y enriquecimiento**: el paso *REST client* consulta el punto SPARQL de Wikidata (universidades de España con coordenadas, fundación, web, titularidad y comunidad) y el paso *JSON input* lee la respuesta. Las universidades de QEDU, UNIVbase y Wikidata se emparejan por **string matching** (misma normalización en las tres) y la tabla de referencia `data/reference/equivalencias_universidades_wikidata.csv` (Wikidata llama "Universidad Miguel Hernández" a la UMH) | 179 universidades de Wikidata; las 3 del proyecto en `stg_universidad` con su identificador (Q2037040, Q24676, Q383568), coordenadas, año de fundación y web |
| `etl/ETL_INI_caracteristicas_titulaciones.ktr` | Ingeniería de características sobre QEDU limpio:<br>• texto: dobles grados (PCEO) y nombre corto con expresiones regulares;<br>• splitting: curso de oferta y ámbitos de los dobles grados;<br>• binning: tramos de empleo, sueldo y nota de corte;<br>• one-hot: la universidad en tres columnas 0/1;<br>• normalización Min-Max y Z-score, e índice de empleo. | 179 filas en `ds_titulaciones` (también en `data/processed/ds_titulaciones.csv`) y 186 en `stg_qedu_titulacion_ambito`, la base de la tabla puente; 3 ámbitos repetidos en el mismo doble grado apartados |

**Valores atípicos y validación (FP).** Las bases de cotización se marcan como atípicas (`es_atipico`, `motivo_atipico`), sin borrarlas, con dos reglas:
- menos de 9.000 euros al año a jornada completa es imposible (por ejemplo, la base media de 248 € de "Energía y agua" en 2019-2020);
- por grupo de nivel, indicador y momento, quedar fuera de Q1 − 3·RIQ o de Q3 + 3·RIQ.

Después, el paso *Data validator* comprueba las reglas del dominio y envía lo que no las cumple a `data/processed/rechazos/`:
- nivel 2 o 3;
- promoción con formato `AAAA-AAAA`;
- momento de 0 a 4;
- indicador conocido;
- valor no negativo;
- sexo T, M o H.

Los porcentajes por encima de 100 van a otro fichero de rechazos.

Las tablas de staging se crean con `sql/05_staging.sql`. Cada transformación las vacía al arrancar con la opción *Truncate table* de su salida a tabla, envía las filas que no se pueden convertir o que se repiten por un flujo de error a `data/processed/rechazos/` y guarda el nombre del fichero de origen en cada fila. `ETL_INI_caracteristicas_titulaciones` y `ETL_INI_limpieza_informe_ua` leen lo que deja `ETL_INI_limpieza_qedu`, así que se ejecutan después. La conexión usa los parámetros `DB_HOST`, `DB_PORT` (3307 por defecto), `DB_USER` y `DB_PASSWORD`. Para ejecutar una transformación desde la carpeta de Pentaho:

```bash
Pan.bat /file:C:\ruta\al\proyecto\etl\ETL_INI_limpieza_qedu.ktr /level:Basic "/param:DB_PORT=3307"
```

Los parámetros van entre comillas: sin ellas, Windows parte `/param:DB_PORT=3307` por el `=` y Pentaho no lo reconoce.

**Por qué hay un paso en Python antes del ETL de la UA.** El informe solo se publica en PDF y Pentaho no tiene ningún paso que lea tablas de un PDF. `scripts/extraer_tablas_informe_ua.py` copia las celdas tal como están escritas a `data/raw/ua/informe_ua_2025_tablas.csv`, sin limpiar nada; solo deshace la celda combinada del centro, que abarca varias filas. Toda la limpieza se hace en Pentaho.

## Carga del almacén y job (apartado 4, tarea 3)

`etl/JOB_INI_empleo.kjb` es el flujo de trabajo que lo ejecuta todo en orden:
1. **Inicio y parámetros**: `START` y *Set variables*. Los datos de conexión llegan como parámetros del job (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`) y *Set variables* fija los valores de QEDU que necesita la carga (`QEDU_PROMOCION_EMPLEO`, `QEDU_MOMENTO_EMPLEO`, `QEDU_FECHA_EXTRACCION`). Después se comprueba que las dos bases de datos responden.
2. **Limpieza y preparación**: las nueve transformaciones `ETL_INI_limpieza_*`, la de características y la de Wikidata. El orden importa: características, el informe de la UA y Wikidata leen lo que dejan QEDU y UNIVbase.
3. **Carga del almacén**: una entrada SQL vacía los hechos y la tabla puente, y se cargan las dimensiones y después los hechos.
4. **Auditoría**: al final, otra entrada SQL cierra cada ejecución en `ctl_etl_ejecucion` con las filas leídas y cargadas.

Si un paso falla, se marca la ejecución como fallida, se escribe el error en el registro y el job se detiene.

| Transformación de carga | Qué hace | Resultado |
|---|---|---|
| `etl/ETL_INI_carga_dimensiones.ktr` | *Insert / update* por clave natural: estudios de grado (jerarquía de UNIVbase de `data/reference/ambitos_univbase_isced.csv` y titulaciones de QEDU), familias y ciclos de FP (con su campo ISCED-F) y universidades (tipo y comunidad con *Database lookup*). Repetir la carga no duplica filas | 352 estudios en `dim_estudio` (40 campos y ámbitos de grado, 163 titulaciones, 48 familias y 101 ciclos) y 3 universidades en `dim_universidad` |
| `etl/ETL_INI_carga_hechos_universidad.ktr` | *Row denormaliser* (una columna por indicador; la entrada va ordenada con *Sort rows* o con `ORDER BY`) y *Database lookup* de las claves subrogadas | 4.318 filas en `hecho_insercion_universidad` (UA, UMH y UV), 143.058 en `agg_insercion_comunidad` y 33.512 en `agg_insercion_espana` |
| `etl/ETL_INI_carga_hechos_fp.ktr` | Igual para FP. Una fila es atípica o provisional si lo es alguno de sus indicadores, lo que se calcula con una función de ventana antes de pivotar | 4.816 filas en `hecho_insercion_fp`, 7.212 en `agg_insercion_fp_familia` y 28.711 en `agg_insercion_fp_comunidad` |
| `etl/ETL_INI_carga_titulaciones_encuesta.ktr` | Tabla puente, oferta de QEDU y encuesta de la UA. Lee los parámetros de QEDU con *Get variables*. La nota de corte definitiva es la del curso anterior al de la oferta (*splitting* del curso y resta) | 186 filas en `puente_titulacion_ambito`, 179 en `hecho_titulacion` y 48 en `hecho_encuesta_ua` |

Cada transformación de carga abre una fila en `ctl_etl_ejecucion` y su identificador acompaña a cada hecho (`id_ejecucion`). Las filas a las que les falta alguna clave van a `data/processed/rechazos/*_sin_clave.csv`. En la última ejecución no ha faltado ninguna. Para ejecutar el job desde la carpeta de Pentaho:

```bash
Kitchen.bat /file:C:\ruta\al\proyecto\etl\JOB_INI_empleo.kjb /level:Basic "/param:DB_PORT=3307"
```

La tabla `data/reference/ambitos_univbase_isced.csv` guarda la jerarquía de estudios de UNIVbase (campo ISCED-F → ámbito). El campo de cada ámbito solo se deduce del orden de su tabla; la genera `py scripts/construir_ambitos_isced.py`.

## Datos enlazados (apartado 5)

En `rdf/`: `generar_rdf.py` pasa una parte del almacén a tripletas schema.org (`rdf/salida/empleo_estudios.ttl`), con las universidades enlazadas a Wikidata (`owl:sameAs`) y la clasificación ISCED-F como vocabulario controlado. `validar_rdf.py` comprueba la sintaxis, los recuentos, que los términos existen en schema.org, las reglas SHACL y la fidelidad con el almacén. Detalles en `rdf/README.md`.

## Visualizaciones (apartado 6)

Dos páginas interactivas, cada una un cuadro de mando con varios gráficos enlazados por los mismos controles. Se abren directamente en el navegador (los datos van dentro de la página; [Vega-Lite](https://vega.github.io/vega-lite/), licencia BSD-3, se carga desde un CDN):

| Página | Preguntas | Gráficos | Para quién |
|---|---|---|---|
| `viz/v1_carreras_ua.html` | P1 y P2 | Ranking de las titulaciones de la UA por el indicador elegido (afiliación, base media de cotización, empleo de nivel universitario o diferencia con su ámbito en España), con la media del ámbito como referencia; dispersión entre nota de corte y empleo; meses hasta el primer empleo, con los grados poco fiables en gris | CU1, CU2 y CU3 |
| `viz/v2_grado_frente_fp.html` | P3, P4 y P5 | Grado frente a FP por campo ISCED-F, en afiliación (España o Comunitat Valenciana) y base media de cotización (solo España); brecha entre mujeres y hombres en empleo o en base de cotización; evolución por promoción, con el cambio de criterio de 2014-2015 marcado | CU1 a CU4 |

`viz/generar_visualizaciones.py` lee las vistas de P1 a P5 con el rol de solo lectura (`SET ROLE rol_lectura`), guarda en `viz/datos/` los datos exactos que dibuja cada gráfico y escribe las dos páginas. Los textos con las conclusiones de cada página se calculan con esos mismos datos. Las dos visualizaciones responden a las cinco preguntas (métrica M8: 5 de 5).

```bash
docker compose up -d
py viz/generar_visualizaciones.py
py viz/capturar_figuras.py        # figuras 6.1 y 6.2 de la memoria (necesita Chrome y Pillow)
```

Decisiones de diseño: cada gráfico sigue el objetivo de su pregunta (ranking, correlación, comparación y evolución en el tiempo); los colores son de la paleta de Okabe e Ito, distinguibles con daltonismo, y grado y FP se distinguen también por la forma (círculo y cuadrado); las tasas y los sueldos no se suman ni se promedian entre estudios, porque son medidas no aditivas.

## Fidelidad del almacén (métrica M4)

`scripts/comprobar_fidelidad.py` elige al azar, con una semilla fija, 50 de las cifras del almacén repartidas entre las cuatro fuentes, busca cada una en su fichero de `data/raw` y lee el número tal como lo escribe la fuente, sin pasar por el ETL. El resultado está en `docs/fidelidad_m4.md`: 0 diferencias en 50 cifras. Con `--prueba` suma 0,01 a cada cifra para comprobar que el script detecta las diferencias (las detecta todas).

```bash
py scripts/comprobar_fidelidad.py
```

## Instalación y reproducción

Todo el trabajo se puede repetir desde cero en este orden. Requisitos: Python 3.10 o superior, Docker Desktop, [Pentaho Data Integration 10.2 CE](https://pentaho.com/pentaho-developer-edition/) con Java 17 y el conector `mysql-connector-java-8.0.17.jar` en su carpeta `lib`, y Google Chrome (solo para las figuras de la memoria).

**1. Entorno de Python.** En Windows (en macOS y Linux, `python3` y `source env/bin/activate`):

```bash
py -m venv env
env\Scripts\activate
py -m pip install -r requirements.txt
```

**2. Extracción de las fuentes** (escribe en `data/raw`; ya está hecha y guardada en el repositorio, salvo el PDF de la UA):

```bash
py scripts/extraer_qedu.py
py scripts/extraer_qedu.py --univ 055
py scripts/extraer_qedu.py --univ 018
py scripts/descargar_univbase.py
py scripts/descargar_fp.py
py scripts/descargar_informe_ua.py
py scripts/extraer_tablas_informe_ua.py
py scripts/perfilar_datos.py
```

`perfilar_datos.py` mide la calidad de los datos originales (completitud, exactitud, consistencia, unicidad) y escribe `docs/perfil_de_datos.md`. Códigos de universidad en QEDU: `001` Alicante, `055` Miguel Hernández, `018` València. Las tablas de UNIVbase se guardan comprimidas con gzip porque sin comprimir suman más de 300 MB; su contenido no se modifica y Pentaho las lee directamente.

**3. Almacén.** `docker compose up -d` crea MySQL 8.0 en el puerto 3307 con los scripts de `sql/`.

**4. ETL.** Desde la carpeta de Pentaho: `Kitchen.bat /file:<ruta del proyecto>\etl\JOB_INI_empleo.kjb /level:Basic "/param:DB_PORT=3307"` (o abrir el job en Spoon y pulsar Run). Tarda unos 6 minutos.

**5. Datos enlazados, visualizaciones y comprobaciones:**

```bash
py rdf/generar_rdf.py
py rdf/validar_rdf.py
py viz/generar_visualizaciones.py
py viz/capturar_figuras.py
py scripts/comprobar_fidelidad.py
```

## Datos

### Fuentes usadas

| Fuente | Propietario | Qué aporta | Licencia o condiciones | Descarga |
|---|---|---|---|---|
| [QEDU](https://www.ciencia.gob.es/qedu.html) | Ministerio de Ciencia, Innovación y Universidades | Por titulación y universidad: tasa de afiliación, base media de cotización, contratos indefinidos, nota de corte, plazas y precio del crédito | Reutilización libre citando la fuente (Ley 37/2007 y RD 1495/2011) | 16/10/2026, servicio JSON de la web |
| [UNIVbase: afiliación de egresados](https://www.ciencia.gob.es/Ministerio/Estadisticas/SIIU/Afiliacion.html) | Ministerio de Ciencia, Innovación y Universidades | Por universidad, comunidad, ámbito de estudio y sexo; promociones 2009-2010 a 2019-2020 | Reutilización libre citando la fuente | 16/10/2026, CSV |
| [Inserción laboral de graduados en FP](https://www.educacionfpydeportes.gob.es/servicios-al-ciudadano/estadisticas/laborales/insercion.html) (EDUCAbase) | Ministerio de Educación, Formación Profesional y Deportes | Por familia profesional, ciclo, comunidad autónoma y sexo; promociones 2011-2012 a 2022-2023 | Reutilización libre citando la fuente | 16/10/2026, CSV |
| [Informe de inserción laboral de grados de la UA 2025](https://utc.ua.es/it/documentos/observatorio-medida/informe-insercion-laboral-grados-ua-2025-web.pdf) | Unidad Técnica de Calidad, Universidad de Alicante | Por grado: meses hasta el primer empleo, porcentaje con empleo y porcentaje que recomendaría el grado | Sin licencia abierta explícita: se cita y no se redistribuye el PDF | 16/10/2026, PDF (tablas copiadas a CSV) |
| [Wikidata](https://www.wikidata.org/) | Fundación Wikimedia | Identificador, coordenadas, fundación, web y titularidad de las universidades | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Consulta SPARQL en cada ejecución del ETL |
| [ISCED-F 2013](https://uis.unesco.org/sites/default/files/documents/isced-fields-of-education-and-training-2013-en.pdf) y [CNED-2014](https://www.ine.es/daco/daco42/clasificaciones/cned14/CNED14_resumen_metodologico.pdf) | UNESCO e INE | Clasificación común de áreas de estudio para comparar grado y FP | Documentos públicos de referencia | — |

Origen de los datos de los ministerios: Ministerio de Ciencia, Innovación y Universidades; Ministerio de Educación, Formación Profesional y Deportes. Elaboración propia.

### Fuentes analizadas y no usadas

| Fuente | Propietario | Motivo |
|---|---|---|
| [Eurostat edat_lfse_33](https://ec.europa.eu/eurostat/databrowser/view/edat_lfse_33/default/table) | Comisión Europea | Empleo de recién titulados por región, sin distinguir estudios concretos |
| [Dades obertes GVA](https://dadesobertes.gva.es/) | Generalitat Valenciana | Matrícula de FP y centros docentes, no inserción laboral |
| [ESCO](https://esco.ec.europa.eu/) | Comisión Europea | Ocupaciones y competencias; ninguna fuente usada publica la ocupación de los titulados, así que no hay con qué enlazarlas |

### Datos generados por el proyecto

`data/reference` (tablas de referencia revisadas a mano), `data/processed/ds_titulaciones.csv`, `rdf/salida`, `viz/datos` y los informes de `docs`.

## Problemas de calidad detectados

- Números guardados como texto con formatos distintos: `36 968,3 €`, `81,59%`, `26.798`, `22.168,40`.
- Filas de totales mezcladas con las de detalle en UNIVbase (valores `Total` en las columnas de dimensión): sumarlas sin filtrar duplica las cifras.
- Dos versiones del mismo indicador en UNIVbase: con y sin estudiantes internacionales.
- Marcas de valor no disponible: `NC`, `N/D` (QEDU) y `..` (EDUCAbase, secreto estadístico).
- Promociones provisionales marcadas con `(p)` dentro del propio valor.
- Titulaciones repetidas por centro con los mismos datos (Relaciones Laborales y Recursos Humanos).
- Dobles grados con dos ámbitos en un mismo campo (`380,319`).
- Clasificaciones de estudios distintas: códigos de ámbito antiguos en QEDU (480 = Informática), ámbitos ISCED-F 2013 en UNIVbase y familias profesionales en FP.
- Nombres de ciclo en mayúsculas en unas tablas y en minúsculas en otras.
- EDUCAbase declara la codificación ISO-8859-15 pero sirve UTF-8 con BOM.
- Euros y porcentajes en la misma columna (tabla nacional de sueldos de UNIVbase: base media y tramos de sueldo).
- Bases de cotización imposibles en FP (una media de 248 € y límites de quintil por debajo de 1.000 €).
- La nota de corte del curso actual de QEDU no es definitiva: baja 2 puntos o más en 54 titulaciones y ninguna sube.
- Cambio de criterio en UNIVbase en la promoción 2014-2015 (alta el día 23 de marzo, después cualquier día de marzo).

Detalle y cifras en `docs/perfil_de_datos.md`.

## Autores

Trabajo en grupo de la asignatura Adquisición y Preparación de Datos (33671), Grado en Ingeniería en Inteligencia Artificial, Escuela Politécnica Superior, Universidad de Alicante, curso 2026-2027.

- José David Samaniego Guerrero
- Darío Sainz Bear

## Cómo citar

> Samaniego Guerrero, J. D. y Sainz Bear, D. (2026). *Empleo tras estudiar: universidad frente a FP*. Práctica de reutilización de datos abiertos, Universidad de Alicante. https://github.com/davidsam07/practica-empleo-datos

## Licencia

- **Código** (scripts de Python, SQL, transformaciones y job de Pentaho, generadores del RDF y de las visualizaciones): licencia MIT, en [`LICENSE`](LICENSE).
- **Datos y documentación generados por el proyecto** (tablas de referencia, datos procesados, tripletas RDF, datos de las visualizaciones, informes y figuras): [Creative Commons Reconocimiento 4.0 Internacional (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.es), en [`LICENSE-DATOS.md`](LICENSE-DATOS.md).
- **Datos de terceros** de `data/raw`: conservan sus propias condiciones, descritas en la tabla de fuentes. El PDF de la UA no se incluye.

## Referencias

- Eurostat (2024). *Over-qualification rates by citizenship* (lfsa_eoqgan). https://ec.europa.eu/eurostat/databrowser/view/lfsa_eoqgan/default/table
- Instituto Nacional de Estadística. *Clasificación Nacional de Educación 2014 (CNED-2014): resumen metodológico*. https://www.ine.es/daco/daco42/clasificaciones/cned14/CNED14_resumen_metodologico.pdf
- ISO/IEC 25012:2008. *Software engineering. Software product Quality Requirements and Evaluation (SQuaRE). Data quality model*. Ginebra: ISO.
- Kimball, R. y Ross, M. (2013). *The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling* (3.ª ed.). Indianápolis: Wiley.
- Ministerio de Ciencia, Innovación y Universidades (2026). *Estadística de afiliación a la Seguridad Social de los egresados universitarios (UNIVbase)*. https://www.ciencia.gob.es/Ministerio/Estadisticas/SIIU/Afiliacion.html
- Ministerio de Ciencia, Innovación y Universidades. *Qué estudiar y dónde en la universidad (QEDU)*. https://www.ciencia.gob.es/qedu.html
- Ministerio de Educación, Formación Profesional y Deportes (2025). *Estadística de inserción laboral de las personas graduadas en Formación Profesional*. https://www.educacionfpydeportes.gob.es/servicios-al-ciudadano/estadisticas/laborales/insercion.html
- Okabe, M. e Ito, K. (2008). *Color Universal Design (CUD): How to make figures and presentations that are friendly to colorblind people*. https://jfly.uni-koeln.de/color/
- Real Decreto 1495/2011, de 24 de octubre, por el que se desarrolla la Ley 37/2007, sobre reutilización de la información del sector público, para el ámbito del sector público estatal. *Boletín Oficial del Estado*, 269.
- Satyanarayan, A., Moritz, D., Wongsuphasawat, K. y Heer, J. (2017). Vega-Lite: A Grammar of Interactive Graphics. *IEEE Transactions on Visualization and Computer Graphics*, 23(1), 341-350.
- UNESCO Institute for Statistics (2014). *ISCED Fields of Education and Training 2013 (ISCED-F 2013)*. Montreal: UIS.
- Universidad de Alicante, Unidad Técnica de Calidad (2025). *Informe sobre inserción laboral del alumnado egresado en grados de la Universidad de Alicante*. https://utc.ua.es/it/documentos/observatorio-medida/informe-insercion-laboral-grados-ua-2025-web.pdf
- Herramientas: [Pentaho Data Integration](https://pentaho.com/), [MySQL](https://www.mysql.com/), [rdflib](https://rdflib.readthedocs.io/), [pySHACL](https://github.com/RDFLib/pySHACL), [schema.org](https://schema.org/) y [Vega-Lite](https://vega.github.io/vega-lite/).
