-- =====================================================================
-- Roles de acceso (principio de mínimo privilegio)
--   rol_lectura : visualizaciones y consultas; solo lee el almacén
--   rol_carga   : Pentaho; escribe en el almacén y gestiona staging
-- Para dar acceso a un usuario:
--   CREATE USER 'nombre'@'%' IDENTIFIED BY '...';
--   GRANT 'rol_lectura' TO 'nombre'@'%';
--   SET DEFAULT ROLE ALL TO 'nombre'@'%';
-- =====================================================================
CREATE ROLE IF NOT EXISTS 'rol_lectura', 'rol_carga';

GRANT SELECT, SHOW VIEW ON almacen_empleo.* TO 'rol_lectura';

GRANT SELECT, INSERT, UPDATE, DELETE ON almacen_empleo.* TO 'rol_carga';
GRANT ALL PRIVILEGES ON staging_empleo.* TO 'rol_carga';
