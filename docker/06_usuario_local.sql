-- Solo para el contenedor de docker-compose: el usuario local 'practica' (que crea
-- la imagen de MySQL) recibe los dos roles para cargar con Pentaho y consultar.
GRANT 'rol_carga', 'rol_lectura' TO 'practica'@'%';
SET DEFAULT ROLE ALL TO 'practica'@'%';
