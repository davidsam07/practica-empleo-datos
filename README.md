# Empleo tras estudiar: universidad frente a FP

Práctica de reutilización de datos abiertos de la Universidad de Alicante (curso 2026-2027).

Al acabar el bachillerato toca elegir entre ir a la universidad o hacer un ciclo de FP, y casi nunca hay datos claros de qué salida tiene cada opción. Los datos existen, pero están repartidos entre dos ministerios y la propia universidad, en formatos distintos y con clasificaciones de estudios que no encajan entre sí. En este proyecto los juntamos en un mismo almacén para poder compararlos. Nos centramos en la Universidad de Alicante (UA) y en la Comunitat Valenciana, y lo comparamos con el resto de España.

**Las cinco preguntas que queremos responder**

1. ¿Qué carreras de la UA tienen mejor salida y mejor sueldo, y cuánto cuesta entrar en ellas?
2. ¿Cuánto se tarda en encontrar el primer empleo en cada grado de la UA?
3. ¿Cómo varía por área la afiliación del grado universitario y del ciclo de FP de grado superior en la Comunitat Valenciana, y cómo se comparan sus bases medias de cotización en España?
4. ¿Encuentran trabajo y cobran lo mismo mujeres y hombres con los mismos estudios?
5. ¿Cómo ha cambiado la inserción laboral entre promociones?

**Ir a:** [Carpetas](#qué-hay-en-cada-carpeta) · [Almacén](#el-almacén-de-datos-apartado-3) · [ETL con Pentaho](#etl-con-pentaho-apartado-4) · [Job de carga](#el-job-que-lo-carga-todo-apartado-4-tarea-3) · [Datos enlazados](#datos-enlazados-apartado-5) · [Visualizaciones](#visualizaciones-apartado-6) · [Fidelidad](#son-fieles-los-datos-del-almacén-métrica-m4) · [Reproducirlo](#cómo-repetirlo-todo-desde-cero) · [Fuentes](#los-datos) · [Calidad](#problemas-de-calidad-que-nos-encontramos) · [Autores](#autores) · [Referencias](#referencias)

## ¿Qué hay en cada carpeta?

```
data/raw/        los datos tal como los descargamos, sin tocar
  qedu/          titulaciones de la UA, la UMH y la UV sacadas de QEDU (el JSON original y un CSV aplanado)
  univbase/      tablas de afiliación de los titulados universitarios (UNIVbase), comprimidas en .csv.gz
  fp/            tablas de inserción laboral de la FP (EDUCAbase) y su índice
  ua/            las tablas del informe de inserción de la UA de 2025, copiadas tal cual a CSV
                 (el PDF no lo subimos: se descarga con su script)
data/reference/  tablas de equivalencias hechas por nosotros (familias de FP → ISCED-F, ámbitos de QEDU →
                 UNIVbase, jerarquía de UNIVbase y nombres de ciclos, grados y universidades revisados a mano)
data/processed/  los datos ya limpios e integrados
scripts/         scripts de Python para descargar los datos y construir las tablas de referencia
sql/             scripts que crean el almacén en MySQL 8.0
etl/             transformaciones y job de Pentaho (.ktr y .kjb)
rdf/             todo lo de schema.org: generación de tripletas, reglas SHACL, consultas SPARQL y validación
viz/             las dos visualizaciones, su generador y los datos que dibujan
docs/            memoria en PDF, figuras, perfil de calidad y pruebas de fidelidad (M4) y de usabilidad (M9)
docker/          un script que solo usa el contenedor local
docker-compose.yml  la base de datos MySQL para trabajar en local
```

## El almacén de datos (apartado 3)

Lo diseñamos con el modelo dimensional de Kimball, como una constelación de hechos, y está montado en MySQL 8.0. Tiene tres tipos de tablas:

- **Hechos base**, con todo el detalle que da cada fuente: `hecho_insercion_universidad` (por universidad), `hecho_insercion_fp` (por ciclo), `hecho_titulacion` (QEDU) y `hecho_encuesta_ua`.
- **Agregados**, tal como los publican las fuentes: `agg_insercion_comunidad`, `agg_insercion_espana`, `agg_insercion_fp_familia` y `agg_insercion_fp_comunidad`. Los guardamos aparte porque las fuentes solo dan tasas y medias, sin el número de personas, y así no hay forma de recalcular los totales a partir del detalle.
- **Dimensiones compartidas** por todos los hechos: curso académico (que hace varios papeles), años desde que acabaron, sexo, estudio, universidad, territorio y tipo de universidad. Además hay una tabla puente, `puente_titulacion_ambito`, porque un doble grado pertenece a dos ámbitos a la vez.

Los diagramas están en `docs/figuras`: el modelo conceptual en UML y el esquema lógico, en PNG, SVG y `.drawio` (se pueden editar en draw.io). Se vuelven a generar con `py docs/figuras/generar_figuras.py`.

| Script | Qué crea |
|---|---|
| `sql/01_crear_almacen.sql` | Las bases de datos `almacen_empleo` y `staging_empleo`, con dimensiones, hechos, agregados, la tabla puente y las tablas que registran cada carga (`ctl_*`) |
| `sql/02_dimensiones_fijas.sql` | Los valores que no cambian: cursos, momento de la medida, sexo, tipo de universidad y territorios con su código INE |
| `sql/03_vistas.sql` | Una vista para cada pregunta (P1 a P5) y dos para vigilar la calidad (`v_ctl_*`) |
| `sql/04_seguridad.sql` | Dos roles: `rol_lectura` para las visualizaciones y `rol_carga` para Pentaho |
| `sql/05_staging.sql` | Las tablas intermedias (staging) que rellena Pentaho y el conjunto de datos `ds_titulaciones` |

Casi todo lo que medimos son tasas y medias, y eso no se puede sumar: no tiene sentido sumar dos porcentajes de afiliación. Por eso las vistas nunca los suman.

Lo más fácil para levantar la base de datos es Docker:

```bash
docker compose up -d
```

La primera vez ejecuta los cinco scripts de `sql/` y da los permisos al usuario local. Para conectarte desde Pentaho o MySQL Workbench: `localhost:3307`, base `almacen_empleo`, usuario y contraseña `practica` (es solo para usarla en local). Si quieres empezar de cero, `docker compose down -v` y otra vez `docker compose up -d`. También puedes ejecutar los scripts a mano, en orden, desde MySQL Workbench.

QEDU y UNIVbase usan códigos de ámbito distintos, así que hicimos una tabla para traducir unos a otros: `data/reference/equivalencias_ambitos_qedu_univbase.csv`. La genera `py scripts/construir_equivalencias_ambitos.py`, y cada equivalencia está comprobada con los datos: la media nacional de un ámbito tiene que ser la misma en QEDU que en UNIVbase.

## ETL con Pentaho (apartado 4)

Hace falta Pentaho Data Integration CE 10.2 (`pdi-ce-10.2.0.0-222`), Java de la 11 a la 18 y el conector `mysql-connector-java-8.0.17.jar` copiado en `data-integration/lib`. Las transformaciones se pueden abrir en Spoon o lanzar con Pan. Todas leen los datos en bruto de `data/raw`, tal como se descargaron, y escriben en la base `staging_empleo`.

| Transformación | Qué arregla | Qué sale |
|---|---|---|
| `etl/ETL_INI_limpieza_qedu.ktr` | Quita espacios de más, los símbolos (€, %) y los separadores de miles, y pasa la coma decimal a punto. `NC` y `N/D` pasan a vacío. Separa la nota de corte definitiva (la del curso anterior) de la provisional y aparta las titulaciones que salen repetidas en otro centro | 179 ofertas en `stg_qedu_oferta` y 163 titulaciones únicas en `stg_qedu_titulacion`; 16 repetidas apartadas |
| `etl/ETL_INI_limpieza_fp.ktr` | Junta tres tablas con columnas distintas (afiliación, bases de cotización y contratos) de grado medio y superior. Quita los `..` y `.` (datos ocultos por secreto estadístico), separa la marca `(p)` de provisional, limpia las llamadas a nota como `(1)` o `(3)` y pasa las etiquetas a códigos. También marca los atípicos y valida los datos (lo explicamos justo debajo) | 58.464 filas leídas, 13.289 sin valor publicado y 45.175 en `stg_fp_familia_sexo`; 52 marcadas como atípicas |
| `etl/ETL_INI_limpieza_fp_ciclo.ktr` | Lo mismo, pero por ciclo formativo. Aquí el lío son los nombres: el mismo ciclo no se escribe igual en la tabla de afiliación que en la de bases. Primero los normalizamos (mayúsculas, sin tildes ni llamadas a nota). Los que aun así no coinciden se comparan con **Jaro-Winkler** (*Fuzzy match*), que deja propuestas en `data/processed/revision/`. Las revisamos a mano, las guardamos en `data/reference/equivalencias_ciclos_fp.csv` y el ETL las aplica | 35.040 filas leídas, 7.603 sin valor publicado y 27.437 en `stg_fp_ciclo`; 52 atípicas; 6 nombres revisados (4 equivalencias y 2 sin pareja) |
| `etl/ETL_INI_limpieza_univbase_universidad.ktr` | Lee los `.csv.gz` directamente, sin descomprimirlos. Quita las filas `Total…` (repiten la tabla nacional) y el % de temporales (es 100 menos el de indefinidos), trata las casillas vacías y convierte textos como `24.147,35` o `4 años` en números | 950.400 filas leídas y 232.761 en `stg_univbase_universidad` |
| `etl/ETL_INI_limpieza_informe_ua.ktr` | La encuesta de la UA (el PDF pasado a CSV, lo contamos más abajo): porcentajes escritos como texto (`19 %`, `40,0%`), coma decimal, la errata `DOBEL GRADO` y la fila del total. **Control de la carga**: la suma de todos los grados tiene que dar el total que publica la UA. **String matching** con QEDU: la misma normalización en las dos fuentes, *Fuzzy match* para las propuestas y la tabla `data/reference/equivalencias_grados_ua_qedu.csv`. Marca como poco fiables los grados con más de un 10 % de error muestral y comprueba que mujeres + hombres = 100 y que los valores están en rango | 48 grados en `stg_ua_encuesta`, todos enlazados con su titulación de QEDU (43 coinciden al normalizar y 5 por la tabla de referencia); las sumas cuadran con el total (9.995 titulados y 2.732 encuestas); 18 grados poco fiables |
| `etl/ETL_INI_limpieza_univbase_agregados.ktr` | Las tablas de UNIVbase de toda España y por comunidad. Las mismas reglas que la de universidades, más los indicadores que solo existen para España (tasa media y tramos de sueldo, con euros y porcentajes mezclados en la misma columna). El nombre de la comunidad se arregla con expresiones regulares (`Madrid (Comunidad de)` → `Comunidad de Madrid`) para que coincida con `dim_territorio` | España: 505.440 filas leídas y 353.059 en `stg_univbase_espana`. Comunidades: 1.846.800 leídas, 97.200 totales nacionales repetidos y 431.448 en `stg_univbase_comunidad` |
| `etl/ETL_INI_limpieza_fp_comunidad.ktr` | La tasa media de afiliación de la FP por familia y comunidad (`afil_2_10` y `afil_3_10`): secreto estadístico, `(p)`, llamadas a nota y nombre de la comunidad (`Madrid, Comunidad de` → `Comunidad de Madrid`) | 28.711 filas en `stg_fp_comunidad` |
| `etl/ETL_INI_enriquecimiento_wikidata.ktr` | **Servicio web y enriquecimiento.** El paso *REST client* le pregunta al punto SPARQL de Wikidata por las universidades de España (coordenadas, año de fundación, web, si es pública o privada y comunidad), y *JSON input* lee la respuesta. Las universidades de QEDU, UNIVbase y Wikidata se emparejan por **string matching**, con la misma normalización en las tres, y con la tabla `data/reference/equivalencias_universidades_wikidata.csv`, porque Wikidata llama «Universidad Miguel Hernández» a la UMH | 179 universidades de Wikidata; las 3 del proyecto quedan en `stg_universidad` con su identificador (Q2037040, Q24676, Q383568), coordenadas, año de fundación y web |
| `etl/ETL_INI_caracteristicas_titulaciones.ktr` | Crea variables nuevas a partir de QEDU ya limpio:<br>• texto: detecta los dobles grados (PCEO) y saca un nombre corto con expresiones regulares;<br>• splitting: separa el curso de la oferta y los ámbitos de los dobles grados;<br>• binning: tramos de empleo, sueldo y nota de corte;<br>• one-hot: la universidad en tres columnas de 0 y 1;<br>• normalización Min-Max y Z-score, y un índice de empleo. | 179 filas en `ds_titulaciones` (también en `data/processed/ds_titulaciones.csv`) y 186 en `stg_qedu_titulacion_ambito`, que es la base de la tabla puente; se apartan 3 ámbitos repetidos dentro del mismo doble grado |

**Atípicos y validación en la FP.** Las bases de cotización raras no se borran: se marcan (`es_atipico`, `motivo_atipico`) para que se vea que están ahí. Usamos dos reglas:
- por debajo de 9.000 € al año a jornada completa es imposible (por ejemplo, la base media de 248 € de «Energía y agua» en 2019-2020);
- dentro de cada grupo de nivel, indicador y momento, quedar por debajo de Q1 − 3·RIQ o por encima de Q3 + 3·RIQ.

Después, el paso *Data validator* comprueba que los datos tienen sentido y manda lo que falla a `data/processed/rechazos/`: el nivel tiene que ser 2 o 3, la promoción tiene que tener formato `AAAA-AAAA`, el momento ir de 0 a 4, el indicador ser uno conocido, el valor no puede ser negativo y el sexo tiene que ser T, M o H. Los porcentajes por encima de 100 van a otro fichero de rechazos aparte.

**Cómo funcionan por dentro.** Las tablas intermedias se crean con `sql/05_staging.sql`. Cada transformación las vacía al empezar (opción *Truncate table*), manda a `data/processed/rechazos/` por un flujo de error las filas que no se pueden convertir o que están repetidas, y guarda en cada fila de qué fichero viene. Ojo con el orden: `ETL_INI_caracteristicas_titulaciones` y `ETL_INI_limpieza_informe_ua` usan lo que deja `ETL_INI_limpieza_qedu`, así que van después. La conexión se configura con los parámetros `DB_HOST`, `DB_PORT` (3307 por defecto), `DB_USER` y `DB_PASSWORD`. Para lanzar una transformación desde la carpeta de Pentaho:

```bash
Pan.bat /file:C:\ruta\al\proyecto\etl\ETL_INI_limpieza_qedu.ktr /level:Basic "/param:DB_PORT=3307"
```

Pon los parámetros entre comillas: si no, Windows corta `/param:DB_PORT=3307` por el `=` y Pentaho no lo entiende.

**¿Por qué hay un paso en Python antes del ETL de la UA?** Porque el informe solo existe en PDF y Pentaho no tiene ningún paso que lea tablas de un PDF. `scripts/extraer_tablas_informe_ua.py` copia las celdas tal cual a `data/raw/ua/informe_ua_2025_tablas.csv`, sin limpiar nada. Lo único que hace es deshacer la celda combinada del centro, que ocupa varias filas. Toda la limpieza se hace después en Pentaho.

## El job que lo carga todo (apartado 4, tarea 3)

`etl/JOB_INI_empleo.kjb` lanza el proceso entero, en orden y de principio a fin:

1. **Arranque y parámetros.** Empieza con `START` y *Set variables*. Los datos de conexión llegan como parámetros del job (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`), y *Set variables* fija los valores de QEDU que necesita la carga (`QEDU_PROMOCION_EMPLEO`, `QEDU_MOMENTO_EMPLEO`, `QEDU_FECHA_EXTRACCION`). Antes de seguir, comprueba que las dos bases de datos responden.
2. **Limpieza y preparación.** Las nueve transformaciones de la tabla de arriba: las siete `ETL_INI_limpieza_*`, la de características y la de Wikidata. El orden importa, porque la de características, la del informe de la UA y la de Wikidata usan lo que dejan QEDU y UNIVbase.
3. **Carga.** Una entrada SQL vacía los hechos y la tabla puente; después se cargan primero las dimensiones y luego los hechos.
4. **Registro.** Al final, otra entrada SQL cierra cada ejecución en `ctl_etl_ejecucion` y apunta las filas leídas y las cargadas.

Si algo falla, la ejecución se marca como fallida, el error queda en el registro y el job se para.

| Transformación de carga | Qué hace | Qué sale |
|---|---|---|
| `etl/ETL_INI_carga_dimensiones.ktr` | Carga las dimensiones con *Insert / update* por su clave natural, así que repetir la carga no duplica filas: estudios de grado (con la jerarquía de UNIVbase de `data/reference/ambitos_univbase_isced.csv` y las titulaciones de QEDU), familias y ciclos de FP (con su campo ISCED-F) y universidades (tipo y comunidad con *Database lookup*) | 352 estudios en `dim_estudio` (40 campos y ámbitos de grado, 163 titulaciones, 48 familias y 101 ciclos) y 3 universidades en `dim_universidad` |
| `etl/ETL_INI_carga_hechos_universidad.ktr` | *Row denormaliser* pasa de una fila por indicador a una columna por indicador (para eso la entrada tiene que ir ordenada, con *Sort rows* o con `ORDER BY`), y *Database lookup* busca las claves subrogadas | 4.318 filas en `hecho_insercion_universidad` (UA, UMH y UV), 143.058 en `agg_insercion_comunidad` y 33.512 en `agg_insercion_espana` |
| `etl/ETL_INI_carga_hechos_fp.ktr` | Lo mismo para la FP. Si alguno de los indicadores de una fila es atípico o provisional, se marca la fila entera; se calcula con una función de ventana antes de pivotar | 4.816 filas en `hecho_insercion_fp`, 7.212 en `agg_insercion_fp_familia` y 28.711 en `agg_insercion_fp_comunidad` |
| `etl/ETL_INI_carga_titulaciones_encuesta.ktr` | La tabla puente, la oferta de QEDU y la encuesta de la UA. Lee los parámetros de QEDU con *Get variables*. La nota de corte definitiva es la del curso anterior al de la oferta, así que se separa el curso (*splitting*) y se le resta uno | 186 filas en `puente_titulacion_ambito`, 179 en `hecho_titulacion` y 48 en `hecho_encuesta_ua` |

Cada transformación de carga abre una fila en `ctl_etl_ejecucion`, y su identificador va pegado a cada hecho (`id_ejecucion`), así siempre se sabe de qué carga viene cada dato. Las filas a las que les falta alguna clave van a `data/processed/rechazos/*_sin_clave.csv`; en la última ejecución no faltó ninguna. Para lanzar el job desde la carpeta de Pentaho:

```bash
Kitchen.bat /file:C:\ruta\al\proyecto\etl\JOB_INI_empleo.kjb /level:Basic "/param:DB_PORT=3307"
```

Un detalle: `data/reference/ambitos_univbase_isced.csv` guarda la jerarquía de estudios de UNIVbase (campo ISCED-F → ámbito). A qué campo pertenece cada ámbito solo se sabe por el orden de las filas en su tabla, así que lo sacamos con `py scripts/construir_ambitos_isced.py`.

## Datos enlazados (apartado 5)

En `rdf/`, `generar_rdf.py` convierte una parte del almacén en tripletas de schema.org (`rdf/salida/empleo_estudios.ttl`). Las universidades se enlazan con Wikidata (`owl:sameAs`) y las áreas de estudio usan la clasificación ISCED-F como vocabulario controlado. Después, `validar_rdf.py` comprueba que todo cuadra: la sintaxis, los recuentos, que todos los términos existen de verdad en schema.org, las reglas SHACL y que los datos coinciden con los del almacén. Más detalles en `rdf/README.md`.

## Visualizaciones (apartado 6)

Son dos páginas interactivas. Cada una funciona como un pequeño cuadro de mando: varios gráficos que cambian a la vez con los mismos controles. Se abren con doble clic en el navegador, porque los datos van dentro de la propia página. Eso sí, hace falta internet: [Vega-Lite](https://vega.github.io/vega-lite/), con licencia BSD-3, se carga desde un CDN.

| Página | Preguntas | Qué enseña | Para quién |
|---|---|---|---|
| `viz/v1_carreras_ua.html` | P1 y P2 | Un ranking de las titulaciones de la UA por el indicador que elijas (afiliación, base media de cotización, empleo de nivel universitario o diferencia con su ámbito en España), con la media del ámbito como referencia; la nota de corte frente al empleo; y los meses hasta el primer empleo, con los grados poco fiables en gris | CU1, CU2 y CU3 |
| `viz/v2_grado_frente_fp.html` | P3, P4 y P5 | El grado frente a la FP en cada campo ISCED-F, en afiliación (España o Comunitat Valenciana) y en base media de cotización (solo España); la brecha entre mujeres y hombres en empleo o en base de cotización; y la evolución por promoción, con el cambio de criterio de 2014-2015 marcado | CU1 a CU4 |

`viz/generar_visualizaciones.py` lee las vistas de P1 a P5 con el rol de solo lectura (`SET ROLE rol_lectura`), guarda en `viz/datos/` exactamente los datos que dibuja cada gráfico y genera las dos páginas. Los textos con las conclusiones también salen de esos datos; no están escritos a mano. Entre las dos páginas responden a las cinco preguntas (métrica M8: 5 de 5).

```bash
docker compose up -d
py viz/generar_visualizaciones.py
py viz/capturar_figuras.py        # figuras 6.1 y 6.2 de la memoria (necesita Chrome y Pillow)
```

Algunas decisiones de diseño:
- Cada gráfico es del tipo que pide su pregunta: ranking, correlación, comparación o evolución en el tiempo.
- Los colores son de la paleta de Okabe e Ito, que se distinguen bien con daltonismo. Además, el grado y la FP tienen forma distinta (círculo y cuadrado), así que no dependes solo del color.
- Las tasas y los sueldos nunca se suman ni se promedian entre estudios, porque no son medidas que se puedan sumar.

## ¿Son fieles los datos del almacén? (métrica M4)

Para comprobarlo, `scripts/comprobar_fidelidad.py` elige al azar 50 cifras del almacén, repartidas entre las cuatro fuentes. Usa una semilla fija, así que siempre salen las mismas. Busca cada cifra en su fichero original de `data/raw` y la lee tal como la escribe la fuente, sin pasar por el ETL. Resultado: 0 diferencias en 50 cifras (el detalle está en `docs/fidelidad_m4.md`).

Para asegurarnos de que el script de verdad detecta errores, con `--prueba` suma 0,01 a cada cifra. Las detecta todas.

```bash
py scripts/comprobar_fidelidad.py
```

## Cómo repetirlo todo desde cero

Si quieres reproducir el proyecto, sigue estos pasos en orden. Necesitas Python 3.10 o superior, Docker Desktop, [Pentaho Data Integration 10.2 CE](https://pentaho.com/pentaho-developer-edition/) con Java 17 y el conector `mysql-connector-java-8.0.17.jar` en su carpeta `lib`, y Google Chrome (solo para sacar las figuras de la memoria).

**1. Prepara Python.** En Windows (en macOS y Linux, usa `python3` y `source env/bin/activate`):

```bash
py -m venv env
env\Scripts\activate
py -m pip install -r requirements.txt
```

**2. Descarga las fuentes.** Esto escribe en `data/raw`. No hace falta repetirlo, porque los datos ya están en el repositorio, menos el PDF de la UA:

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

`perfilar_datos.py` mide la calidad de los datos originales (completitud, exactitud, consistencia y unicidad) y la escribe en `docs/perfil_de_datos.md`. En QEDU, cada universidad tiene un código: `001` Alicante, `055` Miguel Hernández y `018` València. Las tablas de UNIVbase están comprimidas con gzip porque sin comprimir ocupan más de 300 MB; el contenido no cambia y Pentaho las lee así directamente.

**3. Levanta el almacén.** `docker compose up -d` crea MySQL 8.0 en el puerto 3307 con los scripts de `sql/`.

**4. Ejecuta el ETL.** Desde la carpeta de Pentaho: `Kitchen.bat /file:<ruta del proyecto>\etl\JOB_INI_empleo.kjb /level:Basic "/param:DB_PORT=3307"` (o abre el job en Spoon y dale a Run). Tarda unos 6 minutos.

**5. Genera el RDF, las visualizaciones y las comprobaciones:**

```bash
py rdf/generar_rdf.py
py rdf/validar_rdf.py
py viz/generar_visualizaciones.py
py viz/capturar_figuras.py
py scripts/comprobar_fidelidad.py
```

## Los datos

### Fuentes que hemos usado

| Fuente | De quién es | Qué nos da | Condiciones de uso | Cuándo y cómo la bajamos |
|---|---|---|---|---|
| [QEDU](https://www.ciencia.gob.es/qedu.html) | Ministerio de Ciencia, Innovación y Universidades | Por titulación y universidad: tasa de afiliación, base media de cotización, contratos indefinidos, nota de corte, plazas y precio del crédito | Reutilización libre citando la fuente (Ley 37/2007 y RD 1495/2011) | 16/10/2026, desde el servicio JSON de la web |
| [UNIVbase: afiliación de egresados](https://www.ciencia.gob.es/Ministerio/Estadisticas/SIIU/Afiliacion.html) | Ministerio de Ciencia, Innovación y Universidades | Por universidad, comunidad, ámbito de estudio y sexo; promociones de 2009-2010 a 2019-2020 | Reutilización libre citando la fuente | 16/10/2026, en CSV |
| [Inserción laboral de graduados en FP](https://www.educacionfpydeportes.gob.es/servicios-al-ciudadano/estadisticas/laborales/insercion.html) (EDUCAbase) | Ministerio de Educación, Formación Profesional y Deportes | Por familia profesional, ciclo, comunidad autónoma y sexo; promociones de 2011-2012 a 2022-2023 | Reutilización libre citando la fuente | 16/10/2026, en CSV |
| [Informe de inserción laboral de grados de la UA 2025](https://utc.ua.es/it/documentos/observatorio-medida/informe-insercion-laboral-grados-ua-2025-web.pdf) | Unidad Técnica de Calidad, Universidad de Alicante | Por grado: meses hasta el primer empleo, porcentaje con empleo y porcentaje que recomendaría el grado | No tiene una licencia abierta explícita, así que lo citamos pero no subimos el PDF | 16/10/2026, en PDF (con las tablas copiadas a CSV) |
| [Wikidata](https://www.wikidata.org/) | Fundación Wikimedia | Identificador, coordenadas, año de fundación, web y titularidad de las universidades | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Con una consulta SPARQL cada vez que se ejecuta el ETL |
| [ISCED-F 2013](https://uis.unesco.org/sites/default/files/documents/isced-fields-of-education-and-training-2013-en.pdf) y [CNED-2014](https://www.ine.es/daco/daco42/clasificaciones/cned14/CNED14_resumen_metodologico.pdf) | UNESCO e INE | Una clasificación común de áreas de estudio para poder comparar grado y FP | Documentos públicos de referencia | — |

Los datos de los ministerios vienen del Ministerio de Ciencia, Innovación y Universidades y del Ministerio de Educación, Formación Profesional y Deportes; la elaboración es nuestra.

### Fuentes que miramos pero no usamos

| Fuente | De quién es | Por qué no la usamos |
|---|---|---|
| [Eurostat edat_lfse_33](https://ec.europa.eu/eurostat/databrowser/view/edat_lfse_33/default/table) | Comisión Europea | Da el empleo de los recién titulados por región, pero sin separar por estudios |
| [Dades obertes GVA](https://dadesobertes.gva.es/) | Generalitat Valenciana | Tiene la matrícula de FP y los centros, pero nada de inserción laboral |
| [ESCO](https://esco.ec.europa.eu/) | Comisión Europea | Son ocupaciones y competencias, pero ninguna de nuestras fuentes dice en qué trabajan los titulados, así que no había nada con qué enlazarlas |

### Datos que hemos generado nosotros

`data/reference` (tablas de referencia revisadas a mano), `data/processed/ds_titulaciones.csv`, `rdf/salida`, `viz/datos` y los informes de `docs`.

## Problemas de calidad que nos encontramos

- Números guardados como texto, y cada fuente a su manera: `36 968,3 €`, `81,59%`, `26.798`, `22.168,40`.
- En UNIVbase, las filas de totales van mezcladas con las de detalle (pone `Total` en las columnas de dimensión). Si sumas sin filtrarlas, cuentas todo dos veces.
- UNIVbase tiene dos versiones del mismo indicador: con y sin estudiantes internacionales.
- Cada fuente marca a su manera los datos que faltan: `NC` y `N/D` en QEDU, `..` en EDUCAbase (secreto estadístico).
- Las promociones provisionales llevan `(p)` pegado al propio valor.
- Hay titulaciones repetidas por centro con los mismos datos (Relaciones Laborales y Recursos Humanos).
- Los dobles grados tienen dos ámbitos metidos en el mismo campo (`380,319`).
- Cada fuente clasifica los estudios de una forma: códigos de ámbito antiguos en QEDU (480 = Informática), ámbitos ISCED-F 2013 en UNIVbase y familias profesionales en la FP.
- Los nombres de los ciclos van en mayúsculas en unas tablas y en minúsculas en otras.
- EDUCAbase dice que usa la codificación ISO-8859-15, pero en realidad envía UTF-8 con BOM.
- Euros y porcentajes en la misma columna (en la tabla nacional de sueldos de UNIVbase, la base media y los tramos de sueldo).
- Bases de cotización imposibles en la FP: una media de 248 € y límites de quintil por debajo de 1.000 €.
- La nota de corte del curso actual en QEDU todavía no es la definitiva: baja 2 puntos o más en 54 titulaciones y no sube en ninguna.
- En la promoción 2014-2015, UNIVbase cambió de criterio: antes contaba el alta el día 23 de marzo, y desde entonces vale cualquier día de marzo.

Todos los detalles y cifras están en `docs/perfil_de_datos.md`.

## Autores

Trabajo en pareja para la asignatura Adquisición y Preparación de Datos (33671) del Grado en Ingeniería en Inteligencia Artificial, Escuela Politécnica Superior, Universidad de Alicante, curso 2026-2027.

- José David Samaniego Guerrero
- Darío Sainz Bear

El código tiene licencia MIT ([`LICENSE`](LICENSE)) y los datos que hemos generado, CC BY 4.0 ([`LICENSE-DATOS.md`](LICENSE-DATOS.md)). Los datos de terceros de `data/raw` mantienen las condiciones de su fuente.

## Referencias

Lo que hemos consultado y usado para hacer el trabajo:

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
