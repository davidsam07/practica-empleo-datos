# Empleo tras estudiar: universidad frente a FP

Práctica de reutilización de datos abiertos (Universidad de Alicante, curso 2026-2027).

El proyecto integra las estadísticas oficiales de inserción laboral de los titulados universitarios y de Formación Profesional para ayudar a decidir qué estudiar. Se centra en la Universidad de Alicante (UA) y la Comunitat Valenciana, y las compara con el resto de España.

**Preguntas que queremos responder**

1. ¿Qué carreras de la UA tienen mejor salida y mejor sueldo, y cuánto cuesta entrar en ellas?
2. ¿Cuánto se tarda en encontrar el primer empleo en cada grado de la UA?
3. En la Comunitat Valenciana, ¿ofrece mejor inserción un grado universitario o un ciclo de FP de grado superior de la misma área?
4. ¿Encuentran trabajo y cobran lo mismo mujeres y hombres con los mismos estudios?
5. ¿Cómo ha cambiado la inserción laboral entre promociones?

## Estructura

```
data/raw/        datos originales, sin modificar
  qedu/          titulaciones de la UA, la UMH y la UV (QEDU): respuestas JSON y CSV aplanado
  univbase/      tablas de afiliación de egresados universitarios (UNIVbase), en .csv.gz
  fp/            tablas de inserción laboral de FP (EDUCAbase) e índice de tablas
  ua/            informe de inserción de grados de la UA 2025 (PDF; no se publica, se descarga con su script)
data/reference/  tablas de referencia hechas por el grupo (familias FP → ISCED-F; ámbitos QEDU → UNIVbase)
data/processed/  datos limpios e integrados
scripts/         extracción de datos y tablas de referencia (Python)
sql/             scripts de creación del almacén de datos (MySQL 8.0)
etl/             transformaciones y trabajos de Pentaho (.ktr, .kjb)
rdf/             generación de tripletas schema.org
viz/             visualizaciones
docs/            memoria, perfil de calidad de los datos, chuleta de fuentes y figuras del diseño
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

Casi todas las medidas son no aditivas (tasas y medias): las vistas no las suman. Los scripts se pueden ejecutar en MySQL Workbench en orden, o levantar la base de datos con Docker:

```bash
docker compose up -d
```

La primera vez ejecuta los cuatro scripts de `sql/` y da los roles al usuario local. Conexión (Pentaho, MySQL Workbench): `localhost:3307`, base `almacen_empleo`, usuario y contraseña `practica` (solo para uso local). Para borrarla y crearla de nuevo: `docker compose down -v` y otra vez `docker compose up -d`.

La tabla `data/reference/equivalencias_ambitos_qedu_univbase.csv` traduce los códigos de ámbito de QEDU a los ámbitos de UNIVbase. Se genera con `py scripts/construir_equivalencias_ambitos.py`, que comprueba cada equivalencia con los datos: la media nacional de cada ámbito publicada por QEDU tiene que coincidir con la de UNIVbase.

## ETL con Pentaho (apartado 4)

Requisitos: Pentaho Data Integration CE 10.2 (`pdi-ce-10.2.0.0-222`), Java 11 a 18 y `mysql-connector-java-8.0.17.jar` copiado en `data-integration/lib`. Las transformaciones se abren en Spoon o se ejecutan con Pan. Leen los datos en bruto de `data/raw` tal como se descargaron y escriben en la base `staging_empleo`.

| Transformación | Qué limpia | Resultado |
|---|---|---|
| `etl/ETL_INI_limpieza_qedu.ktr` | Espacios sobrantes y repetidos; símbolos (€, %), separador de miles y coma decimal; `NC` y `N/D` a nulo; nota de corte definitiva (curso anterior) y provisional; titulaciones repetidas en otro centro | 179 ofertas en `stg_qedu_oferta` y 163 titulaciones únicas en `stg_qedu_titulacion`; 16 repeticiones apartadas |
| `etl/ETL_INI_limpieza_fp.ktr` | Une tres tablas con columnas distintas (afiliación, bases, contratos) de grado medio y superior; `..` y `.` (secreto estadístico) fuera; marca `(p)` de provisional; llamadas a nota `(1)`, `(3)`; etiquetas a códigos | 58.464 filas leídas, 13.289 sin valor publicado, 45.175 en `stg_fp_familia_sexo` |
| `etl/ETL_INI_limpieza_univbase_universidad.ktr` | Lee los `.csv.gz` directamente; quita las filas `Total…` (repiten la tabla nacional) y el % de temporales (100 − indefinidos); casillas vacías; `24.147,35` a número y `4 años` a 4 | 950.400 filas leídas, 232.761 en `stg_univbase_universidad` |

Cada transformación crea y vacía sus tablas de staging al empezar, envía las filas que no se pueden convertir o que se repiten por un flujo de error a `data/processed/rechazos/` y guarda el nombre del fichero de origen en cada fila. La conexión usa los parámetros `DB_HOST`, `DB_PORT` (3307 por defecto), `DB_USER` y `DB_PASSWORD`. Para ejecutar una transformación desde la carpeta de Pentaho:

```bash
Pan.bat /file:C:\ruta\al\proyecto\etl\ETL_INI_limpieza_qedu.ktr /level:Basic /param:DB_PORT=3307
```

## Cómo reproducir la extracción

Requiere Python 3.10 o superior.

```bash
py -m pip install -r requirements.txt
py scripts/extraer_qedu.py
py scripts/extraer_qedu.py --univ 055
py scripts/extraer_qedu.py --univ 018
py scripts/descargar_univbase.py
py scripts/descargar_fp.py
py scripts/descargar_informe_ua.py
py scripts/perfilar_datos.py
```

`perfilar_datos.py` mide la calidad de los datos originales (completitud, exactitud, consistencia, unicidad) y escribe `docs/perfil_de_datos.md`.

Códigos de universidad en QEDU: `001` Alicante, `055` Miguel Hernández, `018` València, `027` Politècnica de València, `040` Jaume I.

Las tablas de UNIVbase se guardan comprimidas con gzip porque cada una trae el producto completo de sus dimensiones (sin comprimir suman más de 300 MB). El contenido no se modifica; Pentaho las lee directamente con el paso Text file input y la compresión GZip.

## Fuentes de datos

| Fuente | Organismo | Qué aporta | Acceso |
|---|---|---|---|
| [QEDU](https://www.ciencia.gob.es/qedu.html) | Ministerio de Ciencia, Innovación y Universidades | Por titulación y universidad: tasa de afiliación, base media de cotización, contratos indefinidos, autónomos, nota de corte, plazas y precio del crédito | Servicio JSON de la web (no documentado) |
| [UNIVbase: afiliación de egresados](https://www.ciencia.gob.es/Ministerio/Estadisticas/SIIU/Afiliacion.html) | Ministerio de Ciencia, Innovación y Universidades | Por universidad, ámbito de estudio y sexo; promociones 2009-10 a 2019-20 | PC-Axis, Excel, CSV |
| [Inserción laboral de graduados en FP](https://www.educacionfpydeportes.gob.es/servicios-al-ciudadano/estadisticas/laborales/insercion.html) | Ministerio de Educación, FP y Deportes | Por familia profesional, ciclo, comunidad autónoma y sexo; promociones 2011-12 a 2022-23 | CSV, XLSX, PC-Axis (EDUCAbase) |
| [Informe de inserción laboral de grados UA 2025](https://utc.ua.es/it/documentos/observatorio-medida/informe-insercion-laboral-grados-ua-2025-web.pdf) | Unidad Técnica de Calidad, UA | Por grado: meses hasta el primer empleo, porcentaje con empleo, porcentaje que recomendaría el grado | PDF |
| [Dades obertes GVA](https://dadesobertes.gva.es/) | Generalitat Valenciana | Alumnado de FP por centro y ciclo (2014-2025) y centros docentes con coordenadas | CSV, API CKAN, WFS |
| [Wikidata](https://www.wikidata.org/) | Wikimedia | Universidades y municipios | SPARQL |
| [ESCO](https://esco.ec.europa.eu/en/use-esco/use-esco-services-api) | Comisión Europea | Ocupaciones y competencias (vocabulario controlado) | API REST |
| [Eurostat edat_lfse_33](https://ec.europa.eu/eurostat/databrowser/view/edat_lfse_33/default/table) | Comisión Europea | Empleo de recién titulados por región NUTS 2 | API |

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

## Licencias y condiciones de uso

- Datos de los ministerios (QEDU, UNIVbase, EDUCAbase): reutilización permitida citando la fuente, sin alterar su sentido e indicando la fecha de actualización (Ley 37/2007 y Real Decreto 1495/2011). Origen de los datos: Ministerio de Ciencia, Innovación y Universidades; Ministerio de Educación, Formación Profesional y Deportes. Elaboración propia.
- Informe de inserción de la UA: sin licencia abierta explícita; se cita la fuente y no se redistribuye el PDF.
- Wikidata: CC0.

## Pendiente

- Validar el tema con el profesorado.
- Añadir autores y licencia.
