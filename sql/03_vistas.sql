-- =====================================================================
-- Lo que se consulta: una vista por cada pregunta del proyecto (P1-P5) y
-- unas vistas para vigilar la calidad (v_ctl_*).
-- Las visualizaciones (apartado 6) leen de aquí, nunca de las tablas.
-- Como todo son tasas y medias, las vistas no suman nada: solo las combinan
-- con un factor de peso explícito (dobles grados) o calculan diferencias.
-- =====================================================================
SET NAMES utf8mb4;
USE almacen_empleo;

-- P1 / CU1, CU2, CU3: cada titulación con su empleo, su nota de corte y la media
-- de su ámbito en España para la misma promoción y momento. Los dobles grados
-- se comparan con la media de sus dos ámbitos, pesada con la tabla puente.
CREATE OR REPLACE VIEW v_titulaciones AS
SELECT u.nombre                         AS universidad,
       e.nombre                         AS titulacion,
       t.nombre_centro,
       amb.ambitos,
       e.campo_isced_nombre,
       p.curso                          AS promocion_datos_empleo,
       t.tasa_afiliacion_media,
       t.base_media_cotizacion,
       t.pct_indefinidos,
       t.pct_cotizacion_universitaria,
       t.nota_corte,
       cn.curso                         AS curso_nota_corte,
       t.plazas,
       t.coste_total_matricula,
       ROUND(amb.tasa_media_ambito, 2)                 AS tasa_media_ambito_espana,
       ROUND(amb.base_media_ambito, 2)                 AS base_media_ambito_espana,
       ROUND(t.tasa_afiliacion_media - amb.tasa_media_ambito, 2) AS diferencia_tasa_con_ambito
FROM hecho_titulacion t
JOIN dim_estudio e      ON e.id_estudio = t.id_estudio
JOIN dim_universidad u  ON u.id_universidad = t.id_universidad
LEFT JOIN dim_curso p   ON p.id_curso = t.id_promocion
LEFT JOIN dim_curso cn  ON cn.id_curso = t.id_curso_nota_corte
LEFT JOIN LATERAL (
    SELECT GROUP_CONCAT(ea.nombre ORDER BY ea.nombre SEPARATOR ' / ') AS ambitos,
           SUM(pu.factor_peso * a.tasa_afiliacion_media)
               / NULLIF(SUM(IF(a.tasa_afiliacion_media IS NULL, 0, pu.factor_peso)), 0) AS tasa_media_ambito,
           SUM(pu.factor_peso * a.base_media_cotizacion)
               / NULLIF(SUM(IF(a.base_media_cotizacion IS NULL, 0, pu.factor_peso)), 0) AS base_media_ambito
    FROM puente_titulacion_ambito pu
    JOIN dim_estudio ea ON ea.id_estudio = pu.id_ambito
    LEFT JOIN (agg_insercion_espana a
               JOIN dim_sexo s              ON s.id_sexo = a.id_sexo AND s.es_total
               JOIN dim_tipo_universidad ti ON ti.id_tipo = a.id_tipo
                                           AND ti.titularidad = 'Total' AND ti.modalidad = 'Total')
           ON a.id_estudio = pu.id_ambito
          AND a.id_promocion = t.id_promocion
          AND a.id_momento = t.id_momento
    WHERE pu.id_titulacion = t.id_estudio
) AS amb ON TRUE;

-- P2 / CU3: meses hasta el primer empleo por grado de la UA, con su fiabilidad
CREATE OR REPLACE VIEW v_primer_empleo_ua AS
SELECT e.nombre AS grado,
       f.codigo_plan_ua,
       f.nombre_centro,
       f.edicion,
       CONCAT(cd.curso, ' a ', ch.curso) AS promociones,
       f.meses_primer_empleo,
       f.pct_empleo_o_estudios,
       f.pct_recomendaria,
       f.pct_mujeres,
       f.muestra_realizada,
       f.tasa_respuesta,
       f.error_muestral,
       f.es_poco_fiable
FROM hecho_encuesta_ua f
JOIN dim_estudio e ON e.id_estudio = f.id_estudio
JOIN dim_curso cd  ON cd.id_curso = f.id_promocion_desde
JOIN dim_curso ch  ON ch.id_curso = f.id_promocion_hasta;

-- P3 / CU1, CU2: grado frente a FP de grado superior. Se emparejan los dos hechos
-- por campo ISCED-F, promoción y años desde que terminaron (un drill-across).
--   * España: las dos fuentes dan la tasa de afiliación media, así que se comparan directamente.
--   * Comunitat Valenciana: por comunidad, UNIVbase solo da la tasa de marzo y EDUCAbase
--     solo la media anual. Salen juntas, pero cada fila dice qué indicador es.
CREATE OR REPLACE VIEW v_grado_frente_fp AS
WITH grado_es AS (
    SELECT e.campo_isced_codigo, e.campo_isced_nombre, f.id_promocion, f.id_momento,
           f.tasa_afiliacion_media, f.base_media_cotizacion
    FROM agg_insercion_espana f
    JOIN dim_estudio e           ON e.id_estudio = f.id_estudio AND e.nivel_jerarquia = 'Campo ISCED-F'
    JOIN dim_sexo s              ON s.id_sexo = f.id_sexo AND s.es_total
    JOIN dim_tipo_universidad ti ON ti.id_tipo = f.id_tipo AND ti.titularidad = 'Total' AND ti.modalidad = 'Total'
), fp_es AS (
    SELECT e.campo_isced_codigo, e.nombre AS familia, f.id_promocion, f.id_momento,
           f.tasa_afiliacion_media, f.base_media_cotizacion, f.es_provisional, f.es_atipico
    FROM agg_insercion_fp_familia f
    JOIN dim_estudio e ON e.id_estudio = f.id_estudio
                      AND e.nivel_educativo = 'FP grado superior' AND e.nivel_jerarquia = 'Familia profesional'
    JOIN dim_sexo s    ON s.id_sexo = f.id_sexo AND s.es_total
), grado_cv AS (
    SELECT e.campo_isced_codigo, e.campo_isced_nombre, f.id_promocion, f.id_momento, f.tasa_afiliacion
    FROM agg_insercion_comunidad f
    JOIN dim_estudio e           ON e.id_estudio = f.id_estudio AND e.nivel_jerarquia = 'Campo ISCED-F'
    JOIN dim_territorio te       ON te.id_territorio = f.id_territorio AND te.codigo_ine = '10'
    JOIN dim_sexo s              ON s.id_sexo = f.id_sexo AND s.es_total
    JOIN dim_tipo_universidad ti ON ti.id_tipo = f.id_tipo AND ti.titularidad = 'Total' AND ti.modalidad = 'Total'
), fp_cv AS (
    SELECT e.campo_isced_codigo, e.nombre AS familia, f.id_promocion, f.id_momento,
           f.tasa_afiliacion_media, f.es_provisional
    FROM agg_insercion_fp_comunidad f
    JOIN dim_estudio e     ON e.id_estudio = f.id_estudio
                          AND e.nivel_educativo = 'FP grado superior' AND e.nivel_jerarquia = 'Familia profesional'
    JOIN dim_territorio te ON te.id_territorio = f.id_territorio AND te.codigo_ine = '10'
)
SELECT 'España'                         AS territorio,
       g.campo_isced_codigo, g.campo_isced_nombre,
       fp.familia                       AS familia_fp,
       c.curso                          AS promocion,
       m.descripcion                    AS momento,
       'Tasa de afiliación media'       AS indicador_grado,
       g.tasa_afiliacion_media          AS tasa_grado,
       'Tasa de afiliación media'       AS indicador_fp,
       fp.tasa_afiliacion_media         AS tasa_fp,
       TRUE                             AS mismo_indicador,
       g.base_media_cotizacion          AS base_media_grado,
       fp.base_media_cotizacion         AS base_media_fp,
       fp.es_provisional                AS fp_provisional,
       fp.es_atipico                    AS fp_atipico
FROM grado_es g
JOIN fp_es fp ON fp.campo_isced_codigo = g.campo_isced_codigo
             AND fp.id_promocion = g.id_promocion AND fp.id_momento = g.id_momento
JOIN dim_curso c   ON c.id_curso = g.id_promocion
JOIN dim_momento m ON m.id_momento = g.id_momento
UNION ALL
SELECT 'Comunitat Valenciana',
       g.campo_isced_codigo, g.campo_isced_nombre,
       fp.familia,
       c.curso,
       m.descripcion,
       'Tasa de afiliación en marzo',
       g.tasa_afiliacion,
       'Tasa de afiliación media',
       fp.tasa_afiliacion_media,
       FALSE,
       NULL,
       NULL,
       fp.es_provisional,
       FALSE
FROM grado_cv g
JOIN fp_cv fp ON fp.campo_isced_codigo = g.campo_isced_codigo
             AND fp.id_promocion = g.id_promocion AND fp.id_momento = g.id_momento
JOIN dim_curso c   ON c.id_curso = g.id_promocion
JOIN dim_momento m ON m.id_momento = g.id_momento;

-- P4 / CU4: diferencia entre mujeres y hombres (la dimensión sexo pasa a columnas).
-- brecha_tasa: puntos de diferencia; brecha_base_pct: cuánto menos cobran ellas, en %.
CREATE OR REPLACE VIEW v_brecha_genero AS
SELECT b.*,
       ROUND(b.tasa_hombres - b.tasa_mujeres, 2)                            AS brecha_tasa,
       ROUND(100 * (b.base_hombres - b.base_mujeres) / b.base_hombres, 2)   AS brecha_base_pct
FROM (
    SELECT 'Grado universitario' AS nivel, u.nombre AS ambito_territorial,
           e.nombre AS estudio, e.nivel_jerarquia, c.curso AS promocion, f.id_momento AS anios_desde_egreso,
           MAX(CASE WHEN s.codigo = 'M' THEN f.tasa_afiliacion END)       AS tasa_mujeres,
           MAX(CASE WHEN s.codigo = 'H' THEN f.tasa_afiliacion END)       AS tasa_hombres,
           MAX(CASE WHEN s.codigo = 'M' THEN f.base_media_cotizacion END) AS base_mujeres,
           MAX(CASE WHEN s.codigo = 'H' THEN f.base_media_cotizacion END) AS base_hombres
    FROM hecho_insercion_universidad f
    JOIN dim_sexo s        ON s.id_sexo = f.id_sexo
    JOIN dim_estudio e     ON e.id_estudio = f.id_estudio
    JOIN dim_universidad u ON u.id_universidad = f.id_universidad
    JOIN dim_curso c       ON c.id_curso = f.id_promocion
    WHERE NOT s.es_total
    GROUP BY u.nombre, e.nombre, e.nivel_jerarquia, c.curso, f.id_momento
    UNION ALL
    SELECT 'Grado universitario', 'España',
           e.nombre, e.nivel_jerarquia, c.curso, f.id_momento,
           MAX(CASE WHEN s.codigo = 'M' THEN f.tasa_afiliacion END),
           MAX(CASE WHEN s.codigo = 'H' THEN f.tasa_afiliacion END),
           MAX(CASE WHEN s.codigo = 'M' THEN f.base_media_cotizacion END),
           MAX(CASE WHEN s.codigo = 'H' THEN f.base_media_cotizacion END)
    FROM agg_insercion_espana f
    JOIN dim_sexo s              ON s.id_sexo = f.id_sexo
    JOIN dim_estudio e           ON e.id_estudio = f.id_estudio
    JOIN dim_curso c             ON c.id_curso = f.id_promocion
    JOIN dim_tipo_universidad ti ON ti.id_tipo = f.id_tipo AND ti.titularidad = 'Total' AND ti.modalidad = 'Total'
    WHERE NOT s.es_total
    GROUP BY e.nombre, e.nivel_jerarquia, c.curso, f.id_momento
    UNION ALL
    SELECT e.nivel_educativo, 'España',
           e.nombre, e.nivel_jerarquia, c.curso, f.id_momento,
           MAX(CASE WHEN s.codigo = 'M' THEN f.tasa_afiliacion END),
           MAX(CASE WHEN s.codigo = 'H' THEN f.tasa_afiliacion END),
           MAX(CASE WHEN s.codigo = 'M' THEN f.base_media_cotizacion END),
           MAX(CASE WHEN s.codigo = 'H' THEN f.base_media_cotizacion END)
    FROM agg_insercion_fp_familia f
    JOIN dim_sexo s    ON s.id_sexo = f.id_sexo
    JOIN dim_estudio e ON e.id_estudio = f.id_estudio
    JOIN dim_curso c   ON c.id_curso = f.id_promocion
    WHERE NOT s.es_total AND NOT f.es_atipico
    GROUP BY e.nivel_educativo, e.nombre, e.nivel_jerarquia, c.curso, f.id_momento
) AS b;

-- P5 / CU3: evolución por promoción. Marca las promociones anteriores al cambio de
-- criterio de UNIVbase (2014-2015), que no se pueden comparar con las de después.
CREATE OR REPLACE VIEW v_evolucion AS
SELECT 'Grado universitario' AS nivel, u.nombre AS ambito_territorial,
       e.nombre AS estudio, e.nivel_jerarquia, c.curso AS promocion, c.anio_inicio,
       f.id_momento AS anios_desde_egreso,
       f.tasa_afiliacion, f.base_media_cotizacion, f.pct_indefinidos,
       100 - f.pct_indefinidos AS pct_temporales,
       c.serie_univbase,
       c.anio_inicio >= 2014   AS comparable_serie_actual
FROM hecho_insercion_universidad f
JOIN dim_sexo s        ON s.id_sexo = f.id_sexo AND s.es_total
JOIN dim_estudio e     ON e.id_estudio = f.id_estudio
JOIN dim_universidad u ON u.id_universidad = f.id_universidad
JOIN dim_curso c       ON c.id_curso = f.id_promocion
UNION ALL
SELECT 'Grado universitario', 'España',
       e.nombre, e.nivel_jerarquia, c.curso, c.anio_inicio, f.id_momento,
       f.tasa_afiliacion, f.base_media_cotizacion, f.pct_indefinidos, 100 - f.pct_indefinidos,
       c.serie_univbase, c.anio_inicio >= 2014
FROM agg_insercion_espana f
JOIN dim_sexo s              ON s.id_sexo = f.id_sexo AND s.es_total
JOIN dim_estudio e           ON e.id_estudio = f.id_estudio
JOIN dim_curso c             ON c.id_curso = f.id_promocion
JOIN dim_tipo_universidad ti ON ti.id_tipo = f.id_tipo AND ti.titularidad = 'Total' AND ti.modalidad = 'Total'
UNION ALL
SELECT e.nivel_educativo, 'España',
       e.nombre, e.nivel_jerarquia, c.curso, c.anio_inicio, f.id_momento,
       f.tasa_afiliacion, f.base_media_cotizacion, f.pct_indefinidos, 100 - f.pct_indefinidos,
       NULL, TRUE
FROM agg_insercion_fp_familia f
JOIN dim_sexo s    ON s.id_sexo = f.id_sexo AND s.es_total
JOIN dim_estudio e ON e.id_estudio = f.id_estudio
JOIN dim_curso c   ON c.id_curso = f.id_promocion;

-- Control M3: en cada carga, qué porcentaje de los hechos esperados desde staging llegó al almacén
CREATE OR REPLACE VIEW v_ctl_calidad_cargas AS
SELECT fuente, proceso, inicio, filas_leidas, filas_vacias, filas_cargadas, filas_rechazadas,
       ROUND(100 * filas_cargadas / NULLIF(CAST(filas_leidas AS SIGNED) - CAST(filas_vacias AS SIGNED), 0), 2)
           AS pct_registros_validos,
       estado
FROM ctl_etl_ejecucion;

-- Control de la tabla puente: busca titulaciones sin ámbito, con pesos que no suman 1
-- o enlazadas con algo que no es un ámbito. Si todo va bien, sale vacía.
CREATE OR REPLACE VIEW v_ctl_puente_incoherente AS
SELECT t.id_estudio, t.nombre AS titulacion,
       SUM(pu.factor_peso)                AS suma_pesos,
       SUM(a.nivel_jerarquia <> 'Ámbito') AS enlaces_no_ambito
FROM dim_estudio t
LEFT JOIN puente_titulacion_ambito pu ON pu.id_titulacion = t.id_estudio
LEFT JOIN dim_estudio a               ON a.id_estudio = pu.id_ambito
WHERE t.nivel_jerarquia = 'Titulación'
GROUP BY t.id_estudio, t.nombre
HAVING suma_pesos IS NULL OR ABS(suma_pesos - 1) > 0.001 OR enlaces_no_ambito > 0;
