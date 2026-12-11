-- =====================================================================
-- Roles de acceso: cada uno puede hacer solo lo que necesita (mínimo privilegio)
--   rol_lectura : para las visualizaciones y las consultas; solo puede leer el almacén
--   rol_carga   : para Pentaho; escribe en el almacén y gestiona staging
-- Para dar acceso a alguien:
--   CREATE USER 'nombre'@'%' IDENTIFIED BY '...';
--   GRANT 'rol_lectura' TO 'nombre'@'%';
--   SET DEFAULT ROLE ALL TO 'nombre'@'%';
-- =====================================================================
CREATE ROLE IF NOT EXISTS 'rol_lectura', 'rol_carga';

GRANT SELECT, SHOW VIEW ON almacen_empleo.* TO 'rol_lectura';

GRANT SELECT, INSERT, UPDATE, DELETE ON almacen_empleo.* TO 'rol_carga';
GRANT ALL PRIVILEGES ON staging_empleo.* TO 'rol_carga';
