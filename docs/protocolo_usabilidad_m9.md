# Protocolo de la prueba de usabilidad (métrica M9)

**Qué mide.** M9 es el tiempo que tardan tres personas ajenas al grupo en resolver el caso de uso CU1 (elegir entre un grado y un ciclo superior de la misma área) con las visualizaciones. El objetivo es menos de 1 minuto por persona. Una tarea extra mide también el CU2 (el orientador que busca los estudios con más salida).

**Cuánto lleva.** Unos 10 minutos por persona, 30 en total.

## 1. Preparación

1. Ordenador con navegador y conexión a internet: las páginas cargan Vega-Lite desde la red.
2. Abrir con doble clic los dos ficheros, cada uno en su pestaña:
   - `viz/v1_carreras_ua.html` («¿Qué estudiar en la Universidad de Alicante?»)
   - `viz/v2_grado_frente_fp.html` («¿Grado universitario o FP de grado superior?»)
3. Dejar los controles como vienen al abrir la página. Entre una persona y la siguiente, recargar las dos pestañas (F5).
4. Tener a mano un cronómetro (el del móvil sirve) y la hoja de registro del apartado 4.

## 2. Participantes

- Tres personas ajenas al grupo y, si puede ser, que no cursen esta asignatura: por ejemplo, un familiar, un compañero de otra carrera y un estudiante de bachillerato o de FP.
- Antes de empezar, contadles en una frase para qué es la prueba y pedidles permiso para anotar el tiempo. No se guarda su nombre: en el registro aparecen como P1, P2 y P3, con su perfil en pocas palabras («estudiante de bachillerato, 17 años»).

## 3. Cómo se hace

1. Leed este texto en voz alta, sin explicar las gráficas:
   > «Vas a ver dos páginas con datos de empleo. Te haré tres preguntas. Contesta en voz alta cuando tengas la respuesta. Puedes usar todo lo que hay en la pantalla. Yo no puedo ayudarte.»
2. Para cada tarea: leed la pregunta, poned el cronómetro en marcha al terminar de leerla y paradlo cuando la persona diga la respuesta.
3. No ayudéis ni deis pistas. Si alguien pasa de 3 minutos, parad la tarea y anotadla como no resuelta.
4. Anotad lo que diga o lo que le cueste («no veía el desplegable», «confundió afiliación con sueldo»): sirve para la defensa.
5. Al final, preguntadle qué le ha resultado más difícil.

## 4. Tareas y respuestas correctas

| Tarea | Caso de uso | Pregunta que se lee | Página | Respuesta correcta |
|---|---|---|---|---|
| T1 | CU1 | «Te gusta la informática y dudas entre el grado y el ciclo superior. En España, a los cuatro años de terminar, ¿quién trabaja más y quién cobra más?» | v2 | El grado en las dos cosas: 87,95 % de afiliación frente al 77,3 % del ciclo de Informática y Comunicaciones; unos 37.500 € al año de base media de cotización frente a unos 26.800 € |
| T2 | CU1 | «Quieres estudiar Ingeniería Informática en la UA. ¿Qué nota de corte tuvo y qué porcentaje de sus titulados trabaja?» | v1 | Nota de corte 9,53 (curso 2024-2025); 89,04 % de afiliación |
| T3 | CU2 | «Eres orientador. ¿Qué grado de la UA tiene más titulados trabajando?» | v1 | Ingeniería Robótica, con el 93,55 % |

Una respuesta cuenta como correcta si el dato se lee de la gráfica sin errores de concepto. Vale redondear: «un 88 %» es correcto en T1.

## 5. Hoja de registro

| Persona | Perfil | T1 (s) | T1 correcta | T2 (s) | T2 correcta | T3 (s) | T3 correcta | Comentarios |
|---|---|---|---|---|---|---|---|---|
| P1 | Familiar, 48 años | 49,93 | Sí | 22,26 | Sí | 21,02 | Sí | Empezó por T1 |
| P2 | Estudiante de bachillerato, 17 años | 38,79 | Sí | 20,21 | Sí | 20,01 | Sí | Empezó por T2 |
| P3 | Compañero de clase, 20 años | 45,09 | Sí | 19,50 | Sí | 18,55 | Sí | Empezó por T3 |

### Resultado (11 de diciembre de 2026)

**M9 se cumple.** Las tres personas resolvieron bien T1 y T2 (CU1) en menos de 60 s, entre 19,50 y 49,93 s. T3 (CU2) les llevó entre 18,55 y 21,02 s.

Cómo se hizo: primero cada persona hizo una tarea distinta (P1 la T1, P2 la T2 y P3 la T3) y después las dos que le faltaban. Las dos últimas tareas pueden ir algo más rápido porque la persona ya conocía las páginas. Aun así, el tiempo más largo es el de T1 hecha en primer lugar (49,93 s), que sigue por debajo del objetivo.

T1, la de la página v2, es la tarea más lenta en las tres personas (de 38,79 a 49,93 s).

En la memoria aparece así: «Usabilidad (M9): tres personas ajenas resolvieron CU1 en 20 a 50 s (objetivo < 60 s) y CU2 en 19 a 21 s.»

## 6. Cómo se calcula M9

- **M9 (CU1)** es el tiempo de cada persona en T1 y T2. Se cumple si las tres personas resuelven las dos tareas correctamente y en menos de 60 segundos cada una.
- T3 se informa aparte, como dato del CU2.
- Si alguna tarea no se cumple, se dice tal cual y se explica qué falló según los comentarios: también es un resultado válido.

## 7. Qué cambiar al terminar

1. **Memoria, Conclusiones.** Cambiad la última frase, «Falta medir la usabilidad (M9).», por el resultado en una sola línea, por ejemplo:
   > «Tres personas ajenas resolvieron CU1 en 25 a 48 s (M9: objetivo < 60 s).»

   La memoria ocupa ahora 9,97 de las 10 páginas, con solo línea y media libre en la página 11. Una frase más larga la sacaría del límite.
2. **Memoria, apartado 6.** Si hay sitio, una frase con lo que más costó.
3. **Este fichero.** Rellenad la hoja de registro y subidlo al repositorio.
4. **PDF.** Volved a exportar `docs/memoria.pdf` desde Google Docs (Archivo › Descargar › PDF) y sustituid el del repositorio.
