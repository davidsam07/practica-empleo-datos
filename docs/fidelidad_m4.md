# Métrica M4: fidelidad del almacén frente a las fuentes

Comprobación del 27/11/2026 con `scripts/comprobar_fidelidad.py` (semilla 2026). Se eligen al azar 50 de las 842.767 cifras del almacén, repartidas entre las cuatro fuentes, y cada una se busca en su fichero de `data/raw` leyendo el número tal como lo escribe la fuente, sin pasar por el ETL.

**Resultado: 0 diferencias en 50 cifras** (objetivo de la métrica: 0).

| N.º | Fuente | Qué es | Medida | Almacén | Fuente (tal cual) | ¿Igual? |
|---|---|---|---|---|---|---|
| 1 | QEDU | Grado en Estudios Franceses (2502411, centro 03009579) | nota_corte_provisional | 5 | 5,0 | Sí |
| 2 | QEDU | Grado en Economía (2501407, centro 46035215) | precio_credito | 12.79 | 12,79 € | Sí |
| 3 | QEDU | Grado en Podología (2501612, centro 03010557) | precio_credito | 18 | 18 € | Sí |
| 4 | QEDU | Grado en Comunicación y Relaciones Públicas (2501615, centro 46035070) | nota_corte | 5.53 | 5,53 | Sí |
| 5 | QEDU | Grado en Maestro en Educación Infantil (2502200, centro 03009464) | precio_credito | 12.79 | 12,79 € | Sí |
| 6 | QEDU | Grado en Farmacia (2500767, centro 46014583) | nota_corte_provisional | 10.8 | 10,8 | Sí |
| 7 | QEDU | PCEO Grado en Ciencias Políticas y Gestión Pública / Grado en Derecho (semipresencial) (7001341, centro 03023096) | plazas | 10 | 10 | Sí |
| 8 | QEDU | Grado en Ingeniería Informática en Tecnologías de la Información (2502181, centro 03023072) | plazas | 50 | 50 | Sí |
| 9 | QEDU | Grado en Ciencias Políticas y de la Administración Pública (2502260, centro 46014558) | base_media_cotizacion | 26250.07 | 26 250,07 € | Sí |
| 10 | QEDU | Grado en Terapia Ocupacional (2502360, centro 03010557) | precio_credito | 18 | 18 € | Sí |
| 11 | UNIVbase, universidad | València (Estudi General) · Ingenierías · Mujeres · 2009-2010 · 4 años | tasa_afiliacion | 66.67 | 66,67 | Sí |
| 12 | UNIVbase, universidad | València (Estudi General) · Formación de docentes de enseñanza infantil · Ambos sexos · 2017-2018 · 4 años | tasa_afiliacion | 74.3 | 74,30 | Sí |
| 13 | UNIVbase, universidad | València (Estudi General) · Ciencias de la vida · Ambos sexos · 2019-2020 · 4 años | pct_indefinidos | 76.79 | 76,79 | Sí |
| 14 | UNIVbase, universidad | València (Estudi General) · 10 - Servicios · Hombres · 2016-2017 · 1 año | base_media_cotizacion | 17745.72 | 17.745,72 | Sí |
| 15 | UNIVbase, universidad | València (Estudi General) · Otra Educación comercial y empresarial · Ambos sexos · 2018-2019 · 4 años | pct_indefinidos | 92.31 | 92,31 | Sí |
| 16 | UNIVbase, universidad | València (Estudi General) · Periodismo e información · Mujeres · 2015-2016 · 4 años | tasa_afiliacion | 74.32 | 74,32 | Sí |
| 17 | UNIVbase, universidad | València (Estudi General) · Turismo y Hostelería · Hombres · 2009-2010 · 1 año | tasa_afiliacion | 43.75 | 43,75 | Sí |
| 18 | UNIVbase, universidad | Alicante · Otra Educación comercial y empresarial · Ambos sexos · 2017-2018 · 4 años | tasa_afiliacion | 75.6 | 75,60 | Sí |
| 19 | UNIVbase, universidad | Alicante · Deportes · Hombres · 2009-2010 · 1 año | tasa_afiliacion | 54.55 | 54,55 | Sí |
| 20 | UNIVbase, universidad | València (Estudi General) · 05 - Ciencias · Mujeres · 2017-2018 · 4 años | tasa_afiliacion_sin_internacionales | 77.46 | 77,46 | Sí |
| 21 | UNIVbase, España | España (Total, Total) · Otras ciencias de la Salud · Ambos sexos · 2019-2020 · 2 años | pct_base_12000_18000 | 20.09 | 20,09 | Sí |
| 22 | UNIVbase, España | España (Total, Presencial) · Lenguas · Mujeres · 2009-2010 · 2 años | pct_base_30000_36000 | 7.85 | 7,85 | Sí |
| 23 | UNIVbase, España | España (Pública, Total) · Economía · Ambos sexos · 2014-2015 · 3 años | pct_base_30000_36000 | 11.39 | 11,39 | Sí |
| 24 | UNIVbase, España | España (Total, Presencial) · 06 - Informática · Hombres · 2016-2017 · 1 año | tasa_afiliacion | 80.63 | 80,63 | Sí |
| 25 | UNIVbase, España | España (Privada, Total) · Economía · Hombres · 2018-2019 · 3 años | pct_base_18000_24000 | 12.12 | 12,12 | Sí |
| 26 | UNIVbase, comunidad | País Vasco (Total, Total) · 10 - Servicios · Hombres · 2013-2014 · 1 año | base_media_cotizacion | 23008.51 | 23.008,51 | Sí |
| 27 | UNIVbase, comunidad | Cataluña (Privada, No presencial) · Otra Educación comercial y empresarial · Mujeres · 2015-2016 · 1 año | pct_indefinidos | 87.23 | 87,23 | Sí |
| 28 | UNIVbase, comunidad | Illes Balears (Pública, Presencial) · Todos los ámbitos · Ambos sexos · 2018-2019 · 4 años | tasa_afiliacion | 83.45 | 83,45 | Sí |
| 29 | UNIVbase, comunidad | La Rioja (Pública, Total) · 04 - Negocios, administración y derecho · Ambos sexos · 2014-2015 · 1 año | pct_indefinidos | 67.53 | 67,53 | Sí |
| 30 | UNIVbase, comunidad | Illes Balears (Pública, Presencial) · Ciencias Físicas, químicas, geológicas · Ambos sexos · 2017-2018 · 4 años | tasa_afiliacion_sin_internacionales | 92.5 | 92,50 | Sí |
| 31 | EDUCAbase, familia | FP grado superior · Todas las familias · Mujeres · 2016-2017 · Segundo año | base_limite_q4 | 17760 | 17.760 | Sí |
| 32 | EDUCAbase, familia | FP grado superior · Química · Ambos sexos · 2014-2015 · Primer año | pct_indefinidos | 32.4 | 32,4 | Sí |
| 33 | EDUCAbase, familia | FP grado medio · Artes Gráficas · Ambos sexos · 2017-2018 · Tercer año | tasa_afiliacion | 40.8 | 40,8 | Sí |
| 34 | EDUCAbase, familia | FP grado superior · Imagen Personal · Mujeres · 2015-2016 · Segundo año | base_limite_q3 | 12625 | 12.625 | Sí |
| 35 | EDUCAbase, familia | FP grado medio · Instalación y Mantenimiento · Hombres · 2017-2018 · Primer año | base_limite_q2 | 13226 | 13.226 | Sí |
| 36 | EDUCAbase, familia | FP grado medio · Administración y Gestión · Hombres · 2017-2018 · Tercer año | tasa_afiliacion_media | 45.1 | 45,1 | Sí |
| 37 | EDUCAbase, familia | FP grado superior · Transp. y Manten. de Vehículos · Mujeres · 2017-2018 · Segundo año | base_limite_q3 | 22671 | 22.671 | Sí |
| 38 | EDUCAbase, familia | FP grado medio · Marítimo-Pesquera · Ambos sexos · 2019-2020 · Primer año | tasa_afiliacion | 34.6 | 34,6 | Sí |
| 39 | EDUCAbase, comunidad | FP grado superior · Instalación y Mantenimiento · Galicia · 2017-2018 · Previo a la graduación | tasa_afiliacion_media | 15 | 15,0 | Sí |
| 40 | EDUCAbase, comunidad | FP grado superior · Electricidad y Electrónica · Aragón · 2012-2013 · Segundo año | tasa_afiliacion_media | 58.2 | 58,2 | Sí |
| 41 | Encuesta de la UA | Grado en Gastronomía y Artes Culinarias (plan C058) | muestra_teorica | 48 | 48 | Sí |
| 42 | Encuesta de la UA | Grado en Matemáticas (plan C052) | error_muestral | 10 | 10 % | Sí |
| 43 | Encuesta de la UA | Grado en Ingeniería en Sonido e Imagen en Telecomunicación (plan C201) | titulados_contactables | 82 | 82 | Sí |
| 44 | Encuesta de la UA | Grado en Estudios Ingleses (plan C009) | meses_primer_empleo | 6.2 | 6,2 | Sí |
| 45 | Encuesta de la UA | Grado en Estudios Franceses (plan C007) | pct_hombres | 14.3 | 14,3% | Sí |
| 46 | Encuesta de la UA | Grado en Biología (plan C054) | pct_hombres | 49.5 | 49,5% | Sí |
| 47 | Encuesta de la UA | Grado en Biología (plan C054) | error_muestral | 8 | 8 % | Sí |
| 48 | Encuesta de la UA | Grado en Maestro en Educación Primaria (plan C254) | titulados_contactables | 1065 | 1065 | Sí |
| 49 | Encuesta de la UA | Grado en Ingeniería Química (plan C204) | titulados_contactables | 93 | 93 | Sí |
| 50 | Encuesta de la UA | Grado en Traducción e Interpretación (plan C010) | meses_primer_empleo | 5.5 | 5,5 | Sí |
