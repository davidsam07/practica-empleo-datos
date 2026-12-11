-- =====================================================================
-- Almacén de datos: empleo tras estudiar (universidad frente a FP)
-- Base de datos: MySQL 8.0 (InnoDB, utf8mb4)
--
-- Seguimos el modelo dimensional de Kimball, con varios hechos que comparten
-- dimensiones (una constelación). El prefijo dice qué es cada tabla:
--   * hecho_*  : los hechos, con todo el detalle que da cada fuente.
--   * agg_*    : los agregados (por comunidad, por España...). Las fuentes solo
--                dan tasas y medias, sin el número de personas, así que no se
--                pueden recalcular desde el detalle: los guardamos tal como se
--                publican, una tabla por nivel.
--   * dim_*    : las dimensiones, compartidas por todos los hechos.
--   * puente_* : la tabla puente, porque un doble grado tiene dos ámbitos.
--   * ctl_*    : la auditoría, es decir, el registro de cada carga de Pentaho.
--
-- Bases de datos:
--   almacen_empleo : el modelo dimensional, la auditoría de cargas y las vistas
--   staging_empleo : las tablas intermedias de Pentaho (las crea sql/05_staging.sql)
--
-- Se puede ejecutar las veces que haga falta: borra las tablas y las vuelve a crear.
-- =====================================================================
SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS almacen_empleo CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS staging_empleo CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE almacen_empleo;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS hecho_encuesta_ua, hecho_titulacion,
                     agg_insercion_fp_comunidad, agg_insercion_fp_familia, hecho_insercion_fp,
                     agg_insercion_espana, agg_insercion_comunidad, hecho_insercion_universidad,
                     puente_titulacion_ambito, dim_estudio, dim_universidad, dim_tipo_universidad,
                     dim_territorio, dim_sexo, dim_momento, dim_curso,
                     ctl_etl_rechazo, ctl_etl_ejecucion;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
-- AUDITORÍA DE CARGAS: cada ejecución de Pentaho deja aquí una fila, y cada fila
-- rechazada, su motivo. De aquí sale la métrica M3 (hechos cargados frente a esperados).
-- ---------------------------------------------------------------------
CREATE TABLE ctl_etl_ejecucion (
    id_ejecucion     INT UNSIGNED NOT NULL AUTO_INCREMENT,
    proceso          VARCHAR(80)  NOT NULL COMMENT 'Transformación o trabajo de Pentaho (ETL_INI_..., JOB_INI_...)',
    fuente           ENUM('QEDU', 'UNIVbase', 'EDUCAbase', 'Informe UA', 'Wikidata', 'Referencia', 'Varias') NOT NULL,
    fichero_origen   VARCHAR(255),
    inicio           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fin              DATETIME,
    filas_leidas     INT UNSIGNED,
    filas_vacias     INT UNSIGNED COMMENT 'Casillas sin dato en la fuente: .., NC, N/D',
    filas_cargadas   INT UNSIGNED,
    filas_rechazadas INT UNSIGNED,
    estado           ENUM('en curso', 'correcta', 'con avisos', 'fallida') NOT NULL DEFAULT 'en curso',
    PRIMARY KEY (id_ejecucion)
) ENGINE = InnoDB COMMENT = 'Una fila por cada ejecución de una transformación de carga';

CREATE TABLE ctl_etl_rechazo (
    id_rechazo       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    id_ejecucion     INT UNSIGNED    NOT NULL,
    tabla_destino    VARCHAR(64)     NOT NULL,
    fila_original    TEXT            NOT NULL,
    motivo           VARCHAR(200)    NOT NULL,
    PRIMARY KEY (id_rechazo),
    KEY ix_rechazo_ejecucion (id_ejecucion),
    CONSTRAINT fk_rechazo_ejecucion FOREIGN KEY (id_ejecucion) REFERENCES ctl_etl_ejecucion (id_ejecucion)
) ENGINE = InnoDB COMMENT = 'Filas que el ETL no carga y por qué';

-- ---------------------------------------------------------------------
-- DIMENSIONES
-- ---------------------------------------------------------------------

-- Tiempo: el curso académico. La misma tabla hace varios papeles según el hecho:
-- la promoción (el curso en que terminan), el curso de la oferta o el de la nota de corte.
-- Jerarquía: curso -> serie de medida de UNIVbase.
CREATE TABLE dim_curso (
    id_curso        SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    anio_inicio     SMALLINT NOT NULL,
    anio_fin        SMALLINT AS (anio_inicio + 1) STORED,
    curso           CHAR(9)  AS (CONCAT(anio_inicio, '-', anio_inicio + 1)) STORED COMMENT 'Ejemplo: 2019-2020',
    serie_univbase  VARCHAR(30) AS (IF(anio_inicio < 2014, 'Alta el día 23 de marzo', 'Alta algún día de marzo')) STORED
                    COMMENT 'UNIVbase cambió de criterio en la promoción 2014-2015: las anteriores no son comparables',
    PRIMARY KEY (id_curso),
    UNIQUE KEY uq_curso (curso),
    CONSTRAINT ck_curso_anio CHECK (anio_inicio BETWEEN 2000 AND 2100)
) ENGINE = InnoDB COMMENT = 'Dimensión tiempo (curso académico), con roles de promoción, curso de oferta y curso de nota de corte';

-- Momento de la medida: cuántos años han pasado desde que terminaron. Jerarquía: años -> plazo.
CREATE TABLE dim_momento (
    id_momento      TINYINT UNSIGNED NOT NULL COMMENT 'Años desde el egreso (0 = antes de terminar)',
    descripcion     VARCHAR(30) NOT NULL,
    plazo           ENUM('Antes de terminar', 'Corto plazo', 'Medio plazo') NOT NULL,
    PRIMARY KEY (id_momento),
    UNIQUE KEY uq_momento_descripcion (descripcion),
    CONSTRAINT ck_momento CHECK (id_momento <= 4)
) ENGINE = InnoDB;

CREATE TABLE dim_sexo (
    id_sexo         TINYINT UNSIGNED NOT NULL,
    codigo          ENUM('T', 'M', 'H') NOT NULL,
    descripcion     VARCHAR(20) NOT NULL,
    es_total        BOOLEAN NOT NULL,
    PRIMARY KEY (id_sexo),
    UNIQUE KEY uq_sexo_codigo (codigo)
) ENGINE = InnoDB;

-- Comunidades autónomas (con su código INE) y las agrupaciones que usan las fuentes.
-- España no tiene fila aquí: sus datos están en las tablas agg_*_espana.
CREATE TABLE dim_territorio (
    id_territorio   TINYINT UNSIGNED NOT NULL AUTO_INCREMENT,
    codigo_ine      CHAR(2) COMMENT 'Nulo en las agrupaciones',
    nombre          VARCHAR(60) NOT NULL,
    tipo            ENUM('Comunidad autónoma', 'Ciudad autónoma', 'Agrupación') NOT NULL,
    wikidata_id     VARCHAR(20),
    PRIMARY KEY (id_territorio),
    UNIQUE KEY uq_territorio_ine (codigo_ine),
    UNIQUE KEY uq_territorio_nombre (nombre)
) ENGINE = InnoDB;

-- Dimensión basura (junk): junta en una sola tabla las combinaciones de titularidad y
-- modalidad, total incluido, en vez de tener dos dimensiones diminutas.
CREATE TABLE dim_tipo_universidad (
    id_tipo         TINYINT UNSIGNED NOT NULL,
    titularidad     ENUM('Total', 'Pública', 'Privada') NOT NULL,
    modalidad       ENUM('Total', 'Presencial', 'No presencial') NOT NULL,
    PRIMARY KEY (id_tipo),
    UNIQUE KEY uq_tipo (titularidad, modalidad)
) ENGINE = InnoDB;

-- Universidades. Desde una universidad se puede subir por dos caminos:
-- universidad -> comunidad autónoma -> España, y universidad -> tipo (titularidad y modalidad).
CREATE TABLE dim_universidad (
    id_universidad  SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    nombre          VARCHAR(120) NOT NULL COMMENT 'Nombre normalizado',
    nombre_univbase VARCHAR(120) COMMENT 'Nombre en UNIVbase (Alicante)',
    codigo_qedu     CHAR(3)      COMMENT 'Código en QEDU (001)',
    id_tipo         TINYINT UNSIGNED NOT NULL,
    id_territorio   TINYINT UNSIGNED NOT NULL,
    provincia       VARCHAR(60),
    latitud         DECIMAL(9, 6),
    longitud        DECIMAL(9, 6),
    anio_fundacion  SMALLINT,
    web             VARCHAR(200),
    wikidata_id     VARCHAR(20) COMMENT 'Enriquecimiento: identificador en Wikidata (Q2037040)',
    PRIMARY KEY (id_universidad),
    UNIQUE KEY uq_universidad_nombre (nombre),
    UNIQUE KEY uq_universidad_univbase (nombre_univbase),
    UNIQUE KEY uq_universidad_qedu (codigo_qedu),
    KEY ix_universidad_tipo (id_tipo),
    KEY ix_universidad_territorio (id_territorio),
    CONSTRAINT fk_universidad_tipo FOREIGN KEY (id_tipo) REFERENCES dim_tipo_universidad (id_tipo),
    CONSTRAINT fk_universidad_territorio FOREIGN KEY (id_territorio) REFERENCES dim_territorio (id_territorio),
    CONSTRAINT ck_universidad_coordenadas CHECK (latitud BETWEEN -90 AND 90 AND longitud BETWEEN -180 AND 180)
) ENGINE = InnoDB;

-- Estudios. Jerarquía generalizada: el camino hacia arriba depende de si es grado o FP.
--   Grado: titulación -> ámbito -> campo ISCED-F -> todos (un doble grado tiene dos
--          ámbitos, así que este paso no es estricto: ver la tabla puente)
--   FP:    ciclo -> familia profesional -> campo ISCED-F -> todos
-- Los dos caminos se juntan en el campo amplio ISCED-F 2013, y por eso es el nivel
-- que nos deja comparar grado y FP.
-- Cada fila es un miembro de un nivel; nivel_jerarquia dice de cuál.
CREATE TABLE dim_estudio (
    id_estudio          SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    nivel_educativo     ENUM('Grado universitario', 'FP grado superior', 'FP grado medio') NOT NULL,
    nivel_jerarquia     ENUM('Titulación', 'Ámbito', 'Ciclo', 'Familia profesional', 'Campo ISCED-F', 'Todos') NOT NULL,
    clave_origen        VARCHAR(120) NOT NULL COMMENT 'Código RUCT de la titulación o nombre normalizado del miembro',
    nombre              VARCHAR(200) NOT NULL,
    codigo_ambito_qedu  VARCHAR(10)  COMMENT 'Código de ámbito que usa QEDU (480)',
    familia             VARCHAR(100) COMMENT 'Familia profesional del ciclo',
    campo_isced_codigo  CHAR(2)      COMMENT 'Campo amplio ISCED-F 2013 (06)',
    campo_isced_nombre  VARCHAR(80),
    PRIMARY KEY (id_estudio),
    UNIQUE KEY uq_estudio (nivel_educativo, nivel_jerarquia, clave_origen),
    KEY ix_estudio_isced (campo_isced_codigo)
) ENGINE = InnoDB;

-- Tabla puente para los dobles grados, que pertenecen a dos ámbitos a la vez.
-- factor_peso reparte la titulación entre sus ámbitos (1/2 y 1/2): por titulación suman 1.
CREATE TABLE puente_titulacion_ambito (
    id_titulacion   SMALLINT UNSIGNED NOT NULL,
    id_ambito       SMALLINT UNSIGNED NOT NULL,
    factor_peso     DECIMAL(4, 3) NOT NULL DEFAULT 1.000,
    PRIMARY KEY (id_titulacion, id_ambito),
    KEY ix_puente_ambito (id_ambito),
    CONSTRAINT fk_puente_titulacion FOREIGN KEY (id_titulacion) REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_puente_ambito FOREIGN KEY (id_ambito) REFERENCES dim_estudio (id_estudio),
    CONSTRAINT ck_puente_peso CHECK (factor_peso > 0 AND factor_peso <= 1)
) ENGINE = InnoDB COMMENT = 'Tabla puente con factor de peso: una titulación puede pertenecer a varios ámbitos';

-- ---------------------------------------------------------------------
-- HECHOS DE UNIVERSIDAD (UNIVbase). Una tabla por nivel territorial:
--   universidad (base) -> comunidad autónoma (agg) -> España (agg)
-- Son tasas y medias, así que no se suman. El porcentaje de temporales no se
-- guarda porque es 100 - pct_indefinidos: lo calculan las vistas.
-- ---------------------------------------------------------------------

-- Grano (qué es cada fila): promoción x años desde que terminaron x sexo x estudio x universidad
CREATE TABLE hecho_insercion_universidad (
    id_promocion        SMALLINT UNSIGNED NOT NULL COMMENT 'Curso en que terminaron (rol de dim_curso)',
    id_momento          TINYINT  UNSIGNED NOT NULL,
    id_sexo             TINYINT  UNSIGNED NOT NULL,
    id_estudio          SMALLINT UNSIGNED NOT NULL,
    id_universidad      SMALLINT UNSIGNED NOT NULL,
    tasa_afiliacion                     DECIMAL(5, 2) COMMENT 'Porcentaje de egresados en alta en la Seguridad Social en marzo',
    tasa_afiliacion_sin_internacionales DECIMAL(5, 2) COMMENT 'Disponible desde la promoción 2016-2017',
    base_media_cotizacion               DECIMAL(9, 2) COMMENT 'Euros al año, cuenta ajena a tiempo completo; aproxima el sueldo bruto',
    pct_indefinidos                     DECIMAL(5, 2),
    id_ejecucion        INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_promocion, id_momento, id_sexo, id_estudio, id_universidad),
    KEY ix_hiu_momento (id_momento),
    KEY ix_hiu_sexo (id_sexo),
    KEY ix_hiu_estudio (id_estudio),
    KEY ix_hiu_universidad (id_universidad),
    KEY ix_hiu_ejecucion (id_ejecucion),
    CONSTRAINT fk_hiu_promocion   FOREIGN KEY (id_promocion)   REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_hiu_momento     FOREIGN KEY (id_momento)     REFERENCES dim_momento (id_momento),
    CONSTRAINT fk_hiu_sexo        FOREIGN KEY (id_sexo)        REFERENCES dim_sexo (id_sexo),
    CONSTRAINT fk_hiu_estudio     FOREIGN KEY (id_estudio)     REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_hiu_universidad FOREIGN KEY (id_universidad) REFERENCES dim_universidad (id_universidad),
    CONSTRAINT fk_hiu_ejecucion   FOREIGN KEY (id_ejecucion)   REFERENCES ctl_etl_ejecucion (id_ejecucion),
    CONSTRAINT ck_hiu_tasa   CHECK (tasa_afiliacion BETWEEN 0 AND 100),
    CONSTRAINT ck_hiu_tasa_s CHECK (tasa_afiliacion_sin_internacionales BETWEEN 0 AND 100),
    CONSTRAINT ck_hiu_base   CHECK (base_media_cotizacion >= 0),
    CONSTRAINT ck_hiu_indef  CHECK (pct_indefinidos BETWEEN 0 AND 100)
) ENGINE = InnoDB COMMENT = 'Hecho base de inserción de egresados de grado, por universidad (UNIVbase)';

-- Grano: promoción x años x sexo x estudio x comunidad autónoma x tipo de universidad
CREATE TABLE agg_insercion_comunidad (
    id_promocion        SMALLINT UNSIGNED NOT NULL,
    id_momento          TINYINT  UNSIGNED NOT NULL,
    id_sexo             TINYINT  UNSIGNED NOT NULL,
    id_estudio          SMALLINT UNSIGNED NOT NULL,
    id_territorio       TINYINT  UNSIGNED NOT NULL,
    id_tipo             TINYINT  UNSIGNED NOT NULL,
    tasa_afiliacion                     DECIMAL(5, 2),
    tasa_afiliacion_sin_internacionales DECIMAL(5, 2),
    base_media_cotizacion               DECIMAL(9, 2),
    pct_indefinidos                     DECIMAL(5, 2),
    id_ejecucion        INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_promocion, id_momento, id_sexo, id_estudio, id_territorio, id_tipo),
    KEY ix_aic_momento (id_momento),
    KEY ix_aic_sexo (id_sexo),
    KEY ix_aic_estudio (id_estudio),
    KEY ix_aic_territorio (id_territorio),
    KEY ix_aic_tipo (id_tipo),
    KEY ix_aic_ejecucion (id_ejecucion),
    CONSTRAINT fk_aic_promocion  FOREIGN KEY (id_promocion)  REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_aic_momento    FOREIGN KEY (id_momento)    REFERENCES dim_momento (id_momento),
    CONSTRAINT fk_aic_sexo       FOREIGN KEY (id_sexo)       REFERENCES dim_sexo (id_sexo),
    CONSTRAINT fk_aic_estudio    FOREIGN KEY (id_estudio)    REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_aic_territorio FOREIGN KEY (id_territorio) REFERENCES dim_territorio (id_territorio),
    CONSTRAINT fk_aic_tipo       FOREIGN KEY (id_tipo)       REFERENCES dim_tipo_universidad (id_tipo),
    CONSTRAINT fk_aic_ejecucion  FOREIGN KEY (id_ejecucion)  REFERENCES ctl_etl_ejecucion (id_ejecucion),
    CONSTRAINT ck_aic_tasa   CHECK (tasa_afiliacion BETWEEN 0 AND 100),
    CONSTRAINT ck_aic_tasa_s CHECK (tasa_afiliacion_sin_internacionales BETWEEN 0 AND 100),
    CONSTRAINT ck_aic_base   CHECK (base_media_cotizacion >= 0),
    CONSTRAINT ck_aic_indef  CHECK (pct_indefinidos BETWEEN 0 AND 100)
) ENGINE = InnoDB COMMENT = 'Agregado de inserción universitaria por comunidad autónoma (UNIVbase)';

-- Grano: promoción x años x sexo x estudio x tipo de universidad (toda España).
-- Es el único nivel que tiene de 1 a 4 años, la tasa media y los tramos de base de cotización.
CREATE TABLE agg_insercion_espana (
    id_promocion        SMALLINT UNSIGNED NOT NULL,
    id_momento          TINYINT  UNSIGNED NOT NULL,
    id_sexo             TINYINT  UNSIGNED NOT NULL,
    id_estudio          SMALLINT UNSIGNED NOT NULL,
    id_tipo             TINYINT  UNSIGNED NOT NULL,
    tasa_afiliacion                           DECIMAL(5, 2),
    tasa_afiliacion_media                     DECIMAL(5, 2) COMMENT 'Media de los meses del año',
    tasa_afiliacion_sin_internacionales       DECIMAL(5, 2),
    tasa_afiliacion_media_sin_internacionales DECIMAL(5, 2),
    base_media_cotizacion                     DECIMAL(9, 2),
    pct_indefinidos                           DECIMAL(5, 2),
    pct_base_6000_12000                       DECIMAL(5, 2) COMMENT 'Porcentaje de afiliados con base anual en el tramo',
    pct_base_12000_18000                      DECIMAL(5, 2),
    pct_base_18000_24000                      DECIMAL(5, 2),
    pct_base_24000_30000                      DECIMAL(5, 2),
    pct_base_30000_36000                      DECIMAL(5, 2),
    pct_base_mas_36000                        DECIMAL(5, 2),
    id_ejecucion        INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_promocion, id_momento, id_sexo, id_estudio, id_tipo),
    KEY ix_aie_momento (id_momento),
    KEY ix_aie_sexo (id_sexo),
    KEY ix_aie_estudio (id_estudio),
    KEY ix_aie_tipo (id_tipo),
    KEY ix_aie_ejecucion (id_ejecucion),
    CONSTRAINT fk_aie_promocion FOREIGN KEY (id_promocion) REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_aie_momento   FOREIGN KEY (id_momento)   REFERENCES dim_momento (id_momento),
    CONSTRAINT fk_aie_sexo      FOREIGN KEY (id_sexo)      REFERENCES dim_sexo (id_sexo),
    CONSTRAINT fk_aie_estudio   FOREIGN KEY (id_estudio)   REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_aie_tipo      FOREIGN KEY (id_tipo)      REFERENCES dim_tipo_universidad (id_tipo),
    CONSTRAINT fk_aie_ejecucion FOREIGN KEY (id_ejecucion) REFERENCES ctl_etl_ejecucion (id_ejecucion),
    CONSTRAINT ck_aie_tasa    CHECK (tasa_afiliacion BETWEEN 0 AND 100),
    CONSTRAINT ck_aie_tasa_m  CHECK (tasa_afiliacion_media BETWEEN 0 AND 100),
    CONSTRAINT ck_aie_tasa_s  CHECK (tasa_afiliacion_sin_internacionales BETWEEN 0 AND 100),
    CONSTRAINT ck_aie_tasa_ms CHECK (tasa_afiliacion_media_sin_internacionales BETWEEN 0 AND 100),
    CONSTRAINT ck_aie_base    CHECK (base_media_cotizacion >= 0),
    CONSTRAINT ck_aie_indef   CHECK (pct_indefinidos BETWEEN 0 AND 100),
    CONSTRAINT ck_aie_tramos  CHECK (pct_base_6000_12000 BETWEEN 0 AND 100 AND pct_base_12000_18000 BETWEEN 0 AND 100
                                     AND pct_base_18000_24000 BETWEEN 0 AND 100 AND pct_base_24000_30000 BETWEEN 0 AND 100
                                     AND pct_base_30000_36000 BETWEEN 0 AND 100 AND pct_base_mas_36000 BETWEEN 0 AND 100)
) ENGINE = InnoDB COMMENT = 'Agregado de inserción universitaria para toda España (UNIVbase)';

-- ---------------------------------------------------------------------
-- HECHOS DE FP (EDUCAbase). La fuente ya da los datos agregados de tres formas, y
-- cada una va a su tabla:
--   ciclo (base, España, ambos sexos) -> familia x sexo (España) -> familia x comunidad
-- ---------------------------------------------------------------------

-- Grano: promoción x momento x ciclo (España, ambos sexos)
CREATE TABLE hecho_insercion_fp (
    id_promocion          SMALLINT UNSIGNED NOT NULL,
    id_momento            TINYINT  UNSIGNED NOT NULL,
    id_estudio            SMALLINT UNSIGNED NOT NULL COMMENT 'Ciclo formativo',
    tasa_afiliacion       DECIMAL(5, 2),
    tasa_afiliacion_media DECIMAL(5, 2),
    base_media_cotizacion DECIMAL(9, 2),
    base_limite_q2        DECIMAL(9, 2) COMMENT 'Límite inferior de cada quintil de la base de cotización',
    base_limite_q3        DECIMAL(9, 2),
    base_limite_q4        DECIMAL(9, 2),
    base_limite_q5        DECIMAL(9, 2),
    es_provisional        BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'La fuente marca el dato con (p)',
    es_atipico            BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'Marcado en el ETL; no se borra',
    id_ejecucion          INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_promocion, id_momento, id_estudio),
    KEY ix_hfp_momento (id_momento),
    KEY ix_hfp_estudio (id_estudio),
    KEY ix_hfp_ejecucion (id_ejecucion),
    CONSTRAINT fk_hfp_promocion FOREIGN KEY (id_promocion) REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_hfp_momento   FOREIGN KEY (id_momento)   REFERENCES dim_momento (id_momento),
    CONSTRAINT fk_hfp_estudio   FOREIGN KEY (id_estudio)   REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_hfp_ejecucion FOREIGN KEY (id_ejecucion) REFERENCES ctl_etl_ejecucion (id_ejecucion),
    CONSTRAINT ck_hfp_tasa   CHECK (tasa_afiliacion BETWEEN 0 AND 100),
    CONSTRAINT ck_hfp_tasa_m CHECK (tasa_afiliacion_media BETWEEN 0 AND 100),
    CONSTRAINT ck_hfp_base   CHECK (base_media_cotizacion >= 0)
) ENGINE = InnoDB COMMENT = 'Hecho base de inserción de titulados de FP, por ciclo (EDUCAbase)';

-- Grano: promoción x momento x sexo x familia profesional (España)
CREATE TABLE agg_insercion_fp_familia (
    id_promocion          SMALLINT UNSIGNED NOT NULL,
    id_momento            TINYINT  UNSIGNED NOT NULL,
    id_sexo               TINYINT  UNSIGNED NOT NULL,
    id_estudio            SMALLINT UNSIGNED NOT NULL COMMENT 'Familia profesional o total del nivel',
    tasa_afiliacion       DECIMAL(5, 2),
    tasa_afiliacion_media DECIMAL(5, 2),
    base_media_cotizacion DECIMAL(9, 2),
    base_limite_q2        DECIMAL(9, 2),
    base_limite_q3        DECIMAL(9, 2),
    base_limite_q4        DECIMAL(9, 2),
    base_limite_q5        DECIMAL(9, 2),
    pct_indefinidos       DECIMAL(5, 2),
    es_provisional        BOOLEAN NOT NULL DEFAULT FALSE,
    es_atipico            BOOLEAN NOT NULL DEFAULT FALSE,
    id_ejecucion          INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_promocion, id_momento, id_sexo, id_estudio),
    KEY ix_afa_momento (id_momento),
    KEY ix_afa_sexo (id_sexo),
    KEY ix_afa_estudio (id_estudio),
    KEY ix_afa_ejecucion (id_ejecucion),
    CONSTRAINT fk_afa_promocion FOREIGN KEY (id_promocion) REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_afa_momento   FOREIGN KEY (id_momento)   REFERENCES dim_momento (id_momento),
    CONSTRAINT fk_afa_sexo      FOREIGN KEY (id_sexo)      REFERENCES dim_sexo (id_sexo),
    CONSTRAINT fk_afa_estudio   FOREIGN KEY (id_estudio)   REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_afa_ejecucion FOREIGN KEY (id_ejecucion) REFERENCES ctl_etl_ejecucion (id_ejecucion),
    CONSTRAINT ck_afa_tasa   CHECK (tasa_afiliacion BETWEEN 0 AND 100),
    CONSTRAINT ck_afa_tasa_m CHECK (tasa_afiliacion_media BETWEEN 0 AND 100),
    CONSTRAINT ck_afa_base   CHECK (base_media_cotizacion >= 0),
    CONSTRAINT ck_afa_indef  CHECK (pct_indefinidos BETWEEN 0 AND 100)
) ENGINE = InnoDB COMMENT = 'Agregado de inserción en FP por familia profesional y sexo (EDUCAbase)';

-- Grano: promoción x momento x familia profesional x comunidad autónoma (ambos sexos).
-- Por comunidad la fuente solo publica la tasa de afiliación media.
CREATE TABLE agg_insercion_fp_comunidad (
    id_promocion          SMALLINT UNSIGNED NOT NULL,
    id_momento            TINYINT  UNSIGNED NOT NULL,
    id_estudio            SMALLINT UNSIGNED NOT NULL,
    id_territorio         TINYINT  UNSIGNED NOT NULL,
    tasa_afiliacion_media DECIMAL(5, 2),
    es_provisional        BOOLEAN NOT NULL DEFAULT FALSE,
    id_ejecucion          INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_promocion, id_momento, id_estudio, id_territorio),
    KEY ix_afc_momento (id_momento),
    KEY ix_afc_estudio (id_estudio),
    KEY ix_afc_territorio (id_territorio),
    KEY ix_afc_ejecucion (id_ejecucion),
    CONSTRAINT fk_afc_promocion  FOREIGN KEY (id_promocion)  REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_afc_momento    FOREIGN KEY (id_momento)    REFERENCES dim_momento (id_momento),
    CONSTRAINT fk_afc_estudio    FOREIGN KEY (id_estudio)    REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_afc_territorio FOREIGN KEY (id_territorio) REFERENCES dim_territorio (id_territorio),
    CONSTRAINT fk_afc_ejecucion  FOREIGN KEY (id_ejecucion)  REFERENCES ctl_etl_ejecucion (id_ejecucion),
    CONSTRAINT ck_afc_tasa_m CHECK (tasa_afiliacion_media BETWEEN 0 AND 100)
) ENGINE = InnoDB COMMENT = 'Agregado de inserción en FP por familia y comunidad autónoma (EDUCAbase)';

-- ---------------------------------------------------------------------
-- OFERTA DE TITULACIONES (QEDU). Es una foto del curso de oferta; los datos de
-- empleo son de la promoción 2019-2020 a los 4 años. Lo comprobamos con UNIVbase:
-- la media de cada ámbito en QEDU es la misma que la tasa de afiliación MEDIA y
-- que la base media de cotización de UNIVbase para esa promoción y momento.
-- ---------------------------------------------------------------------
CREATE TABLE hecho_titulacion (
    id_estudio              SMALLINT UNSIGNED NOT NULL COMMENT 'Titulación',
    id_universidad          SMALLINT UNSIGNED NOT NULL,
    codigo_centro           CHAR(8)      NOT NULL COMMENT 'Dimensión degenerada',
    nombre_centro           VARCHAR(150) NOT NULL,
    id_curso_oferta         SMALLINT UNSIGNED NOT NULL COMMENT 'Rol de dim_curso: curso de la oferta',
    id_promocion            SMALLINT UNSIGNED COMMENT 'Rol de dim_curso: promoción de los datos de empleo',
    id_momento              TINYINT  UNSIGNED COMMENT 'Años desde el egreso de los datos de empleo',
    id_curso_nota_corte     SMALLINT UNSIGNED COMMENT 'Rol de dim_curso: curso de la nota de corte definitiva',
    fecha_extraccion        DATE         NOT NULL,
    plazas                  SMALLINT UNSIGNED COMMENT 'Aditiva',
    creditos                DECIMAL(5, 1) COMMENT 'Algunos dobles grados tienen medios créditos (388,5)',
    precio_credito          DECIMAL(6, 2),
    coste_total_matricula   DECIMAL(8, 2) AS (creditos * precio_credito) STORED COMMENT 'Medida derivada',
    nota_corte              DECIMAL(5, 3) COMMENT 'Definitiva, del curso id_curso_nota_corte',
    nota_corte_provisional  DECIMAL(5, 3) COMMENT 'Del curso de oferta; no es definitiva',
    tasa_afiliacion_media           DECIMAL(5, 2) COMMENT 'QEDU la llama tasa de afiliación; equivale a la tasa media de UNIVbase',
    base_media_cotizacion           DECIMAL(9, 2),
    pct_indefinidos                 DECIMAL(5, 2),
    pct_autonomos                   DECIMAL(5, 2),
    pct_cotizacion_universitaria    DECIMAL(5, 2) COMMENT 'Porcentaje que cotiza en un grupo de nivel universitario',
    id_ejecucion            INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_estudio, id_universidad, codigo_centro, id_curso_oferta),
    KEY ix_ht_universidad (id_universidad),
    KEY ix_ht_curso_oferta (id_curso_oferta),
    KEY ix_ht_promocion (id_promocion),
    KEY ix_ht_momento (id_momento),
    KEY ix_ht_curso_nota (id_curso_nota_corte),
    KEY ix_ht_ejecucion (id_ejecucion),
    CONSTRAINT fk_ht_estudio     FOREIGN KEY (id_estudio)          REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_ht_universidad FOREIGN KEY (id_universidad)      REFERENCES dim_universidad (id_universidad),
    CONSTRAINT fk_ht_curso       FOREIGN KEY (id_curso_oferta)     REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_ht_promocion   FOREIGN KEY (id_promocion)        REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_ht_momento     FOREIGN KEY (id_momento)          REFERENCES dim_momento (id_momento),
    CONSTRAINT fk_ht_curso_nota  FOREIGN KEY (id_curso_nota_corte) REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_ht_ejecucion   FOREIGN KEY (id_ejecucion)        REFERENCES ctl_etl_ejecucion (id_ejecucion),
    CONSTRAINT ck_ht_nota    CHECK (nota_corte BETWEEN 5 AND 14),
    CONSTRAINT ck_ht_nota_p  CHECK (nota_corte_provisional BETWEEN 5 AND 14),
    CONSTRAINT ck_ht_precio  CHECK (precio_credito >= 0),
    CONSTRAINT ck_ht_tasa    CHECK (tasa_afiliacion_media BETWEEN 0 AND 100),
    CONSTRAINT ck_ht_base    CHECK (base_media_cotizacion >= 0),
    CONSTRAINT ck_ht_indef   CHECK (pct_indefinidos BETWEEN 0 AND 100),
    CONSTRAINT ck_ht_auton   CHECK (pct_autonomos BETWEEN 0 AND 100),
    CONSTRAINT ck_ht_univ    CHECK (pct_cotizacion_universitaria BETWEEN 0 AND 100)
) ENGINE = InnoDB COMMENT = 'Oferta y empleo de cada titulación según QEDU';

-- ---------------------------------------------------------------------
-- ENCUESTA DE INSERCIÓN DE LA UA. Grano: plan de estudios de la UA x edición.
-- Un mismo grado puede tener dos planes (Relaciones Laborales en Alicante, C104,
-- y en Elda, C404), así que el código de plan se guarda en el propio hecho, sin
-- tabla de dimensión: es lo que se llama una dimensión degenerada.
-- ---------------------------------------------------------------------
CREATE TABLE hecho_encuesta_ua (
    id_estudio              SMALLINT UNSIGNED NOT NULL,
    edicion                 SMALLINT NOT NULL COMMENT 'Año de la encuesta (dimensión degenerada)',
    codigo_plan_ua          CHAR(4)  NOT NULL COMMENT 'Código del plan en el informe de la UA (C203); dimensión degenerada',
    nombre_centro           VARCHAR(120) COMMENT 'Centro según el informe; nulo si no lo indica',
    id_universidad          SMALLINT UNSIGNED NOT NULL,
    id_promocion_desde      SMALLINT UNSIGNED NOT NULL COMMENT 'Rol de dim_curso: primera promoción encuestada',
    id_promocion_hasta      SMALLINT UNSIGNED NOT NULL COMMENT 'Rol de dim_curso: última promoción encuestada',
    titulados_contactables  INT UNSIGNED COMMENT 'Aditiva',
    muestra_teorica         INT UNSIGNED COMMENT 'Aditiva',
    muestra_realizada       INT UNSIGNED COMMENT 'Aditiva',
    tasa_respuesta          DECIMAL(5, 2) AS (ROUND(100 * muestra_realizada / NULLIF(titulados_contactables, 0), 2)) STORED
                            COMMENT 'Medida derivada',
    error_muestral          DECIMAL(5, 2),
    pct_mujeres             DECIMAL(5, 2),
    pct_hombres             DECIMAL(5, 2),
    meses_primer_empleo     DECIMAL(4, 1),
    pct_empleo_o_estudios   DECIMAL(5, 2),
    pct_recomendaria        DECIMAL(5, 2),
    es_poco_fiable          BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'Error muestral alto; lo marca el ETL',
    id_ejecucion            INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_estudio, edicion, codigo_plan_ua),
    KEY ix_heu_universidad (id_universidad),
    KEY ix_heu_desde (id_promocion_desde),
    KEY ix_heu_hasta (id_promocion_hasta),
    KEY ix_heu_ejecucion (id_ejecucion),
    CONSTRAINT fk_heu_estudio     FOREIGN KEY (id_estudio)         REFERENCES dim_estudio (id_estudio),
    CONSTRAINT fk_heu_universidad FOREIGN KEY (id_universidad)     REFERENCES dim_universidad (id_universidad),
    CONSTRAINT fk_heu_desde       FOREIGN KEY (id_promocion_desde) REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_heu_hasta       FOREIGN KEY (id_promocion_hasta) REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_heu_ejecucion   FOREIGN KEY (id_ejecucion)       REFERENCES ctl_etl_ejecucion (id_ejecucion),
    CONSTRAINT ck_heu_muestra  CHECK (muestra_realizada <= titulados_contactables),
    CONSTRAINT ck_heu_error    CHECK (error_muestral >= 0),
    CONSTRAINT ck_heu_pct      CHECK (pct_mujeres BETWEEN 0 AND 100 AND pct_hombres BETWEEN 0 AND 100
                                      AND pct_empleo_o_estudios BETWEEN 0 AND 100 AND pct_recomendaria BETWEEN 0 AND 100),
    CONSTRAINT ck_heu_meses    CHECK (meses_primer_empleo >= 0)
) ENGINE = InnoDB COMMENT = 'Encuesta de inserción laboral de la UA por grado';
