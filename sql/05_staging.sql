-- =====================================================================
-- Tablas intermedias (staging), donde Pentaho deja los datos limpios antes de
-- cargarlos en el almacén. Se crean aquí, antes de lanzar el ETL, y cada
-- transformación las vacía al empezar (opción "Truncate table" de su salida a tabla).
-- =====================================================================
SET NAMES utf8mb4;
USE staging_empleo;

-- ETL_INI_limpieza_qedu: una fila por titulación, centro y curso de oferta
CREATE TABLE IF NOT EXISTS stg_qedu_oferta (
    fichero                      VARCHAR(255),
    cod_titulacion               VARCHAR(10)  NOT NULL,
    titulacion                   VARCHAR(250) NOT NULL,
    nivel                        VARCHAR(10),
    universidad                  VARCHAR(150),
    cod_centro                   VARCHAR(10)  NOT NULL,
    centro                       VARCHAR(200),
    provincia                    VARCHAR(60),
    curso_oferta                 CHAR(9)      NOT NULL,
    ambito                       VARCHAR(20),
    nota_corte                   DECIMAL(5, 3) COMMENT 'Definitiva (curso anterior)',
    nota_corte_provisional       DECIMAL(5, 3) COMMENT 'Curso actual, todavía no definitiva',
    nota_admision                DECIMAL(5, 3),
    plazas                       INT,
    creditos                     DECIMAL(5, 1),
    precio_credito               DECIMAL(6, 2),
    modalidad                    VARCHAR(30),
    tasa_afiliacion_media        DECIMAL(5, 2),
    base_media_cotizacion        DECIMAL(9, 2),
    pct_indefinidos              DECIMAL(5, 2),
    pct_autonomos                DECIMAL(5, 2),
    pct_cotizacion_universitaria DECIMAL(5, 2),
    PRIMARY KEY (cod_titulacion, cod_centro, curso_oferta)
) ENGINE = InnoDB;

-- ETL_INI_limpieza_qedu: una fila por titulación (sin las repetidas en otro centro)
CREATE TABLE IF NOT EXISTS stg_qedu_titulacion (
    cod_titulacion VARCHAR(10)  NOT NULL PRIMARY KEY,
    titulacion     VARCHAR(250) NOT NULL,
    nivel          VARCHAR(10),
    universidad    VARCHAR(150),
    ambito         VARCHAR(20)
) ENGINE = InnoDB;

-- ETL_INI_limpieza_fp: formato largo, una fila por indicador
CREATE TABLE IF NOT EXISTS stg_fp_familia_sexo (
    fichero        VARCHAR(255),
    nivel          TINYINT      NOT NULL COMMENT '2 = grado medio, 3 = grado superior',
    cohorte        CHAR(9)      NOT NULL,
    es_provisional BOOLEAN      NOT NULL,
    momento        TINYINT      NOT NULL,
    sexo           CHAR(1)      NOT NULL,
    familia        VARCHAR(120) NOT NULL,
    indicador      VARCHAR(40)  NOT NULL,
    valor          DECIMAL(12, 2) NOT NULL,
    es_atipico     BOOLEAN      NOT NULL DEFAULT FALSE,
    motivo_atipico VARCHAR(120),
    PRIMARY KEY (nivel, cohorte, momento, sexo, familia, indicador)
) ENGINE = InnoDB;

-- ETL_INI_limpieza_fp_ciclo: formato largo, una fila por indicador y ciclo (nombres unificados entre tablas)
CREATE TABLE IF NOT EXISTS stg_fp_ciclo (
    fichero             VARCHAR(255),
    origen              VARCHAR(5)   NOT NULL COMMENT 'afil = tabla de afiliación; bcc = tabla de bases de cotización',
    nivel               TINYINT      NOT NULL COMMENT '2 = grado medio, 3 = grado superior',
    cohorte             CHAR(9)      NOT NULL,
    es_provisional      BOOLEAN      NOT NULL,
    momento             TINYINT      NOT NULL,
    ciclo               VARCHAR(150) NOT NULL COMMENT 'Clave normalizada y unificada con la tabla de referencia',
    ciclo_nombre_fuente VARCHAR(150) COMMENT 'Nombre tal como venía en la fuente',
    indicador           VARCHAR(40)  NOT NULL,
    valor               DECIMAL(12, 2) NOT NULL,
    es_atipico          BOOLEAN      NOT NULL DEFAULT FALSE,
    motivo_atipico      VARCHAR(120),
    PRIMARY KEY (nivel, cohorte, momento, ciclo, indicador)
) ENGINE = InnoDB;

-- ETL_INI_limpieza_univbase_universidad: formato largo, una fila por indicador
CREATE TABLE IF NOT EXISTS stg_univbase_universidad (
    fichero     VARCHAR(255),
    universidad VARCHAR(120) NOT NULL,
    ambito      VARCHAR(120) NOT NULL,
    momento     TINYINT      NOT NULL,
    sexo        CHAR(1)      NOT NULL,
    promocion   CHAR(9)      NOT NULL,
    indicador   VARCHAR(50)  NOT NULL,
    valor       DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (universidad, ambito, momento, sexo, promocion, indicador)
) ENGINE = InnoDB;

-- ETL_INI_limpieza_informe_ua: una fila por grado de la UA (encuesta de inserción, edición 2025)
CREATE TABLE IF NOT EXISTS stg_ua_encuesta (
    fichero                VARCHAR(255),
    edicion                SMALLINT     NOT NULL COMMENT 'Año de la encuesta',
    promocion_desde        CHAR(9)      NOT NULL,
    promocion_hasta        CHAR(9)      NOT NULL,
    centro                 VARCHAR(120) COMMENT 'Nulo si el informe no lo indica (doble grado C161)',
    codigo_plan_ua         CHAR(4)      NOT NULL,
    grado                  VARCHAR(200) NOT NULL COMMENT 'Nombre del informe, con la errata DOBEL corregida',
    grado_clave            VARCHAR(200) NOT NULL COMMENT 'Clave normalizada y unificada con la tabla de referencia',
    cod_titulacion_qedu    VARCHAR(10)  COMMENT 'Nulo si no tiene pareja en QEDU',
    titulados_contactables INT          NOT NULL,
    muestra_teorica        INT          NOT NULL,
    muestra_realizada      INT          NOT NULL,
    error_muestral         DECIMAL(5, 2) NOT NULL,
    pct_mujeres            DECIMAL(5, 2),
    pct_hombres            DECIMAL(5, 2),
    meses_primer_empleo    DECIMAL(4, 1),
    pct_empleo_o_estudios  DECIMAL(5, 2),
    pct_recomendaria       DECIMAL(5, 2),
    es_poco_fiable         BOOLEAN      NOT NULL DEFAULT FALSE,
    motivo_poco_fiable     VARCHAR(120),
    PRIMARY KEY (codigo_plan_ua)
) ENGINE = InnoDB;

-- ETL_INI_limpieza_univbase_agregados: España (todas las universidades), formato largo
CREATE TABLE IF NOT EXISTS stg_univbase_espana (
    fichero            VARCHAR(255),
    titularidad        VARCHAR(20)  NOT NULL,
    modalidad          VARCHAR(20)  NOT NULL,
    ambito             VARCHAR(120) NOT NULL,
    momento            TINYINT      NOT NULL,
    sexo               CHAR(1)      NOT NULL,
    promocion          CHAR(9)      NOT NULL,
    indicador          VARCHAR(50)  NOT NULL,
    valor              DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (titularidad, modalidad, ambito, momento, sexo, promocion, indicador)
) ENGINE = InnoDB;

-- ETL_INI_limpieza_univbase_agregados: por comunidad autónoma, formato largo
CREATE TABLE IF NOT EXISTS stg_univbase_comunidad (
    fichero            VARCHAR(255),
    comunidad          VARCHAR(60)  NOT NULL COMMENT 'Nombre normalizado, el de dim_territorio',
    titularidad        VARCHAR(20)  NOT NULL,
    modalidad          VARCHAR(20)  NOT NULL,
    ambito             VARCHAR(120) NOT NULL,
    momento            TINYINT      NOT NULL,
    sexo               CHAR(1)      NOT NULL,
    promocion          CHAR(9)      NOT NULL,
    indicador          VARCHAR(50)  NOT NULL,
    valor              DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (comunidad, titularidad, modalidad, ambito, momento, sexo, promocion, indicador)
) ENGINE = InnoDB;

-- ETL_INI_limpieza_fp_comunidad: tasa de afiliación media por familia y comunidad
CREATE TABLE IF NOT EXISTS stg_fp_comunidad (
    fichero            VARCHAR(255),
    nivel              TINYINT      NOT NULL,
    cohorte            CHAR(9)      NOT NULL,
    es_provisional     BOOLEAN      NOT NULL,
    momento            TINYINT      NOT NULL,
    familia            VARCHAR(120) NOT NULL,
    comunidad          VARCHAR(60)  NOT NULL COMMENT 'Nombre normalizado, el de dim_territorio',
    tasa_afiliacion_media DECIMAL(5, 2) NOT NULL,
    PRIMARY KEY (nivel, cohorte, momento, familia, comunidad)
) ENGINE = InnoDB;

-- ETL_INI_enriquecimiento_wikidata: universidades del proyecto enriquecidas con Wikidata
CREATE TABLE IF NOT EXISTS stg_universidad (
    codigo_qedu        CHAR(3)      NOT NULL,
    nombre             VARCHAR(120) NOT NULL COMMENT 'Nombre en QEDU',
    nombre_univbase    VARCHAR(120) COMMENT 'Nombre en UNIVbase (string matching)',
    provincia          VARCHAR(60),
    wikidata_id        VARCHAR(20),
    nombre_wikidata    VARCHAR(150),
    latitud            DECIMAL(9, 6),
    longitud           DECIMAL(9, 6),
    anio_fundacion     SMALLINT,
    web                VARCHAR(200),
    titularidad        VARCHAR(20)  COMMENT 'Pública si en Wikidata es una universidad pública (Q875538)',
    comunidad          VARCHAR(60)  COMMENT 'Comunidad autónoma según Wikidata, con el nombre de dim_territorio',
    PRIMARY KEY (codigo_qedu)
) ENGINE = InnoDB;

-- ETL_INI_caracteristicas_titulaciones: un ámbito por fila, con su factor de peso (alimenta la tabla puente)
CREATE TABLE IF NOT EXISTS stg_qedu_titulacion_ambito (
    cod_titulacion     VARCHAR(10)  NOT NULL,
    ambito_qedu        VARCHAR(10)  NOT NULL,
    orden_ambito       TINYINT      NOT NULL,
    ambito_univbase    VARCHAR(120) COMMENT 'Nulo si el código no está en la tabla de referencia',
    campo_isced_codigo CHAR(2),
    campo_isced_nombre VARCHAR(80),
    n_ambitos          TINYINT      NOT NULL,
    factor_peso        DECIMAL(4, 3) NOT NULL,
    PRIMARY KEY (cod_titulacion, ambito_qedu)
) ENGINE = InnoDB;

-- ETL_INI_caracteristicas_titulaciones: conjunto de datos de titulaciones listo para análisis
CREATE TABLE IF NOT EXISTS ds_titulaciones (
    cod_titulacion        VARCHAR(10)  NOT NULL,
    nombre_corto          VARCHAR(250),
    titulacion            VARCHAR(250) NOT NULL,
    es_doble_grado        BOOLEAN,
    universidad           VARCHAR(150),
    es_ua                 TINYINT COMMENT 'One-hot de la universidad',
    es_umh                TINYINT,
    es_uv                 TINYINT,
    cod_centro            VARCHAR(10)  NOT NULL,
    anio_inicio_oferta    SMALLINT     NOT NULL,
    anio_fin_oferta       SMALLINT,
    ambito                VARCHAR(20),
    plazas                INT,
    precio_credito        DECIMAL(6, 2),
    nota_corte            DECIMAL(5, 3),
    tramo_nota            VARCHAR(20),
    nota_minmax           DECIMAL(6, 4),
    nota_z                DECIMAL(7, 4),
    tasa_afiliacion_media DECIMAL(5, 2),
    tramo_empleo          VARCHAR(30),
    tasa_minmax           DECIMAL(6, 4),
    tasa_z                DECIMAL(7, 4),
    base_media_cotizacion DECIMAL(9, 2),
    tramo_sueldo          VARCHAR(30),
    base_minmax           DECIMAL(6, 4),
    base_z                DECIMAL(7, 4),
    pct_indefinidos       DECIMAL(5, 2),
    indice_empleo         DECIMAL(6, 4) COMMENT 'Media del Min-Max de la tasa de empleo y del sueldo',
    PRIMARY KEY (cod_titulacion, cod_centro, anio_inicio_oferta)
) ENGINE = InnoDB;
