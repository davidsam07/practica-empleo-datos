# Perfil de calidad de los datos originales

Generado por `scripts/perfilar_datos.py` sobre `data/raw`. Dimensiones de calidad según ISO/IEC 25012.

## UNIVbase

- Filas: 3.302.640
- Completitud: 41.0 % de casillas con valor (1.947.214 vacías)
- Exactitud: 0 porcentajes fuera del rango 0-100
- base media de cotización (€): 220.302 valores, de 9.644,29 a 55.797,68, mediana 24.519,24
- Atípicos extremos de la base media (fuera de Q1 - 3·RIQ y Q3 + 3·RIQ): 5 ['53.798,38', '53.902,09', '53.913,38', '55.745,91', '55.797,68']
- Bases medias imposibles para jornada completa (menos de 9.000 € al año): 0 []
- porcentaje: 1.135.124 valores, de 0,00 a 100,00, mediana 52,38
- Etiquetas de «Años después de egresar» (4): 1 año; 2 años; 3 años; 4 años
- Etiquetas de «Comunidad autónoma» (19): Andalucía; Aragón; Asturias (Principado de); Balears (Illes); Canarias; Cantabria; Castilla y León; Castilla-La Mancha; Cataluña; Comunitat Valenciana; Estado; Extremadura; Galicia; Madrid (Comunidad de); Murcia (Región de); Navarra (Comunidad Foral de); País Vasco; Rioja (La); Total
- Etiquetas de «Sexo» (3): Ambos sexos; Hombres; Mujeres

## EDUCAbase (FP)

- Filas: 297.180
- Completitud: 79.3 % de casillas con valor (61.639 vacías)
- Exactitud: 0 porcentajes fuera del rango 0-100
- base media de cotización (€): 16.742 valores, de 248,00 a 37.663,00, mediana 19.154,00
- Atípicos extremos de la base media (fuera de Q1 - 3·RIQ y Q3 + 3·RIQ): 6 ['248,00', '35.804,00', '36.157,00', '36.220,00', '37.095,00', '37.663,00']
- Bases medias imposibles para jornada completa (menos de 9.000 € al año): 1 ['248,00']
- límite de quintil de la base (€): 64.607 valores, de 211,00 a 52.367,00, mediana 18.108,00
- porcentaje: 154.192 valores, de 0,00 a 100,00, mediana 49,30
- Etiquetas de «Comunidad autónoma» (19): Andalucía; Aragón; Asturias, Principado de; Balears, Illes; Canarias; Cantabria; Castilla y León; Castilla-La Mancha; Cataluña; Ceuta y Melilla; Comunitat Valenciana; Extremadura; Galicia; Madrid, Comunidad de; Murcia, Región de; Navarra, Comunidad Foral de; País Vasco; Rioja, La; TOTAL
- Etiquetas de «Periodo de análisis» (5): Cuarto año; Previo a la graduación; Primer año; Segundo año; Tercer año
- Etiquetas de «Sexo» (3): AMBOS SEXOS; Hombres; Mujeres

## QEDU

- Titulaciones: 179 (UA, UMH y UV); con datos de inserción: 117 (65 %)
- Valores no disponibles (NC, N/D) entre las que tienen inserción: base_media_cotizacion 24, pct_indefinidos 23, pct_autonomos 3, pct_cotizacion_universitaria 3
- Unicidad: 13 titulaciones repetidas en varios centros
- Exactitud: 54 titulaciones con un salto de 2 o más puntos en la nota de corte entre cursos (54 bajan, ninguna sube) y 59 con nota de corte 5,0 en el curso actual: la del curso actual no parece definitiva
- Consistencia: separador decimal de la nota de corte en la ficha: {'coma': 170, 'punto': 9}
