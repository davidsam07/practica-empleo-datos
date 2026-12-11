-- =====================================================================
-- Los valores fijos de las dimensiones pequeñas, que no dependen de los datos.
-- Los estudios y las universidades no van aquí: los carga Pentaho (apartado 4).
-- =====================================================================
SET NAMES utf8mb4;
USE almacen_empleo;

-- Cursos académicos de 2009-2010 a 2026-2027 (curso, año de fin y serie se calculan solos)
INSERT INTO dim_curso (anio_inicio)
WITH RECURSIVE anios (n) AS (
    SELECT 2009
    UNION ALL
    SELECT n + 1 FROM anios WHERE n < 2026
)
SELECT n FROM anios;

INSERT INTO dim_momento (id_momento, descripcion, plazo) VALUES
    (0, 'Antes de terminar', 'Antes de terminar'),
    (1, '1 año después',     'Corto plazo'),
    (2, '2 años después',    'Medio plazo'),
    (3, '3 años después',    'Medio plazo'),
    (4, '4 años después',    'Medio plazo');

INSERT INTO dim_sexo (id_sexo, codigo, descripcion, es_total) VALUES
    (1, 'T', 'Ambos sexos', TRUE),
    (2, 'M', 'Mujeres',     FALSE),
    (3, 'H', 'Hombres',     FALSE);

INSERT INTO dim_tipo_universidad (id_tipo, titularidad, modalidad) VALUES
    (1, 'Total',   'Total'),
    (2, 'Total',   'Presencial'),
    (3, 'Total',   'No presencial'),
    (4, 'Pública', 'Total'),
    (5, 'Pública', 'Presencial'),
    (6, 'Pública', 'No presencial'),
    (7, 'Privada', 'Total'),
    (8, 'Privada', 'Presencial'),
    (9, 'Privada', 'No presencial');

-- Códigos INE de comunidades y ciudades autónomas
INSERT INTO dim_territorio (codigo_ine, nombre, tipo) VALUES
    ('01', 'Andalucía',                  'Comunidad autónoma'),
    ('02', 'Aragón',                     'Comunidad autónoma'),
    ('03', 'Principado de Asturias',     'Comunidad autónoma'),
    ('04', 'Illes Balears',              'Comunidad autónoma'),
    ('05', 'Canarias',                   'Comunidad autónoma'),
    ('06', 'Cantabria',                  'Comunidad autónoma'),
    ('07', 'Castilla y León',            'Comunidad autónoma'),
    ('08', 'Castilla-La Mancha',         'Comunidad autónoma'),
    ('09', 'Cataluña',                   'Comunidad autónoma'),
    ('10', 'Comunitat Valenciana',       'Comunidad autónoma'),
    ('11', 'Extremadura',                'Comunidad autónoma'),
    ('12', 'Galicia',                    'Comunidad autónoma'),
    ('13', 'Comunidad de Madrid',        'Comunidad autónoma'),
    ('14', 'Región de Murcia',           'Comunidad autónoma'),
    ('15', 'Comunidad Foral de Navarra', 'Comunidad autónoma'),
    ('16', 'País Vasco',                 'Comunidad autónoma'),
    ('17', 'La Rioja',                   'Comunidad autónoma'),
    ('18', 'Ceuta',                      'Ciudad autónoma'),
    ('19', 'Melilla',                    'Ciudad autónoma');

-- Agrupaciones que usan las fuentes y no son una comunidad concreta
INSERT INTO dim_territorio (codigo_ine, nombre, tipo) VALUES
    (NULL, 'Ceuta y Melilla',                 'Agrupación'),   -- EDUCAbase las publica juntas
    (NULL, 'Universidades de ámbito estatal', 'Agrupación');   -- UNIVbase las llama 'Estado' (p. ej. la UNED)
