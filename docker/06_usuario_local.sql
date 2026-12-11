-- Solo para el contenedor de docker-compose: el usuario local 'practica' (lo crea
-- la imagen de MySQL) recibe los dos roles, para poder cargar con Pentaho y consultar.
GRANT 'rol_carga', 'rol_lectura' TO 'practica'@'%';
SET DEFAULT ROLE ALL TO 'practica'@'%';
