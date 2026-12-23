# Tormentas sintéticas: qué marcan los pluviómetros cuando algo se inunda abajo

> **Modelo propio, no dato oficial.** Todo lo que hay aquí sale de tormentas inventadas, aunque plausibles, pasadas por el modelo 2D de SOS Galápagos en una malla de 30 m. Sirve para comparar reglas de alerta y decidir dónde poner pluviómetros. No sirve para delimitar zonas ni como alerta oficial.

Issues: #26 (modelo 2D) y #30 (alerta por lluvia). Idea tomada de los gemelos digitales de crecidas: por ejemplo, PGTEC (UPV, 2026) con TETIS e HIDRIS mueve y agranda tormentas para ver qué pasaría. Aquí se hace con herramientas propias y abiertas.

## Qué se hizo

1. **500 tormentas por isla** (`scripts/32_tormentas_sinteticas.py`), reproducibles con semilla:
   - **forma en el espacio:**
     - 55 %: núcleo convectivo gaussiano (radio 1,5–6 km), que puede desplazarse a 0–14 km/h; el 65 % de ellos se centra en la parte alta;
     - 25 %: orográfica (llueve más cuanto más alto);
     - 20 %: uniforme;
   - **duración:** 1–24 h, con el pico entre el 20 y el 80 % de la tormenta;
   - **lámina máxima en el núcleo:** hasta 90·d^0,42 mm (d en horas): 90 mm en 1 h, 141 mm en 3 h, 340 mm en 24 h. El 30-oct-2026 midió 61–66 mm/h, 117–131 mm en 3 h y 179–238 mm en el día;
   - **inciertos y muestreados:**
     - humedad antecedente P5d: 0–100 mm;
     - pérdida constante del suelo F: 15–35 mm/h en Santa Cruz, a partir del barrido F10–F35 del script 24; 5–35 mm/h en San Cristóbal, donde no está calibrada.
2. **Motor 2D**:
   - es el mismo esquema inercial de los scripts 24 y 25, en una sola función numba;
   - **valida igual que los originales** (`datos/*/validacion_motor.json`):

     | Comparación | Motor nuevo | Original |
     |---|---|---|
     | Santa Cruz, La Cascada: calado máximo | 1,56 m | 1,56 m |
     | Santa Cruz, La Cascada: llegada de 0,1 m | 20:30 | 20:27 |
     | Santa Cruz, La Cascada: hora del máximo | 22:10 | 22:09 |
     | San Cristóbal, puntos del script 25 | iguales al centímetro | — |

   - tarda **9 s por tormenta en Santa Cruz y 3 s en San Cristóbal**: con 9 procesos, el lote entero sale en ≈12 + 6 min.
3. **Lo que marca cada pluviómetro**: la lluvia del campo sintético en su posición, sin error de medida. Se usan las estaciones de `clima/` (IERSE-WSN, INAMHI, WeatherLink, Tempest, USFQ-GSC).
4. **Inundación**: calado ≥ 0,3 m en la celda de 30 m del punto clave. Un aviso es «a tiempo» si la regla salta al menos 15 min antes.

## Resultados

### La regla de hoy (v0.2) con 500 tormentas

Nivel «alto» = 30 mm en 1 h, 60 mm en 3 h o 100 mm en 24 h, en el máximo ponderado de las estaciones de la zona.

| Zona | Tormentas que inundan | Inundaciones avisadas a tiempo | Tormentas sin inundación que igual dan «alto» | Aviso típico |
|---|---|---|---|---|
| La Cascada | 149 | **97 %** | 36 % | **1 h 40 min** |
| Tomás de Berlanga | 72 | 100 % | 46 % | 70 min |
| Bellavista | 81 | 89 % | 53 % | 25 min |
| Barrio Frío (desembocadura), San Cristóbal | 153 | 87 % | 49 % | **25 min** |
| El Manzanillo | 74 | 96 % | 59 % | 50 min |
| El Progreso | 68 | 93 % | 59 % | 30 min |

El porcentaje de falsas alarmas es el del conjunto sintético, que tiene muchas tormentas fuertes a propósito. **No es la frecuencia de falsas alarmas en un año.**

### No conviene subir los umbrales de «alto» todavía

El modelo «preferiría» umbrales más altos (`datos/*/umbrales_propuestos.json`). En La Cascada serían 47,5 / 70 / 250 mm: detectan el 89 % con un 9 % de falsas alarmas. El óptimo es plano: con otra ubicación de una parte de las tormentas salía 52,5 / 75 / 190. Pero con la lluvia medida el 30-oct pasa esto (`figuras/compromiso_santa-cruz_la_cascada.png`):

| Umbrales de «alto» | Hora del aviso el 30-oct |
|---|---|
| v0.2: 30 / 60 / 100 mm | **15:50** |
| ×1,1: 33 / 66 / 110 mm | 19:00 |
| ×1,35: 40 / 81 / 135 mm | 20:30 |

**La v0.2 está justo en el borde:** un 10 % más arriba y el único evento real se avisa tres horas más tarde. El modelo pone la llegada del agua al centro del barrio a las 20:30. El modelo agregado del informe de La Cascada llena el vaso entre las 16:51 y las 19:37. **No sabemos a qué hora entró el agua de verdad.** Por eso los umbrales propuestos quedan como referencia y **no se cambian en `clima/recolector/umbrales_inundacion.json`**.

### Qué pluviómetro avisa mejor (AUC de la lluvia en 3 h antes de la llegada; 0,5 = nada, 1 = perfecto)

- **La Cascada:**
  - estaciones actuales:

    | Estación | AUC |
    |---|---|
    | Los Guayabillos | 0,94 |
    | INAMHI Puerto Ayora | 0,92 |
    | Erna | 0,92 |
    | Punta Estrada | 0,92 |
    | Cerro Crocker | 0,89 |
    | Santa Rosa | 0,88 |

  - mejor sitio nuevo: −90,3153 / −0,7015, a ≈163 m, en la cuenca media; AUC 0,96;
  - con la regla v0.2, un pluviómetro ahí sube la detección de «alto» del 97 al 99 %;
  - añadir Cerro Crocker también llega al 100 %, pero con más falsas alarmas (47 %).
- **Bellavista:** ninguna estación pasa de 0,59. Se inunda con chubascos locales que la red no ve.
- **San Cristóbal:**
  - las estaciones del GSC en la parte alta (El Junco, Cerro Alto, El Mirador) anticipan **peor** (0,61–0,64) que el INAMHI de la costa (0,79) lo que pasa en Barrio Frío;
  - **El Progreso no lo anticipa ningún pluviómetro** (≤ 0,65): se encharca en depresiones con la lluvia local, dentro de la hora. Ahí sirve más un sensor de nivel que una alerta por lluvia;
  - La Planada (registro 2025) no se inunda en el modelo con ninguna tormenta. Probablemente es un problema de drenaje urbano, que el modelo no representa.

### Ventana de 6 horas (dic-2026, `scripts/45_umbral_6h.py`)

El Parque Nacional Galápagos pidió un umbral de lluvia en 6 h (R6h). A los umbrales de 1, 3 y 24 h, que se eligen como antes, se les añade el R6h más bajo que suma como mucho 1 punto de falsas alarmas. Está en `umbrales_propuestos.json` y es el óptimo del modelo, no la regla en vivo.

- **R6h separa peor que R1h y R3h** las tormentas que inundan de las que no (AUC hasta 15 min antes del agua):

  | Zona | R1h | R3h | R6h | R24h |
  |---|---|---|---|---|
  | La Cascada | 0,92 | 0,94 | 0,87 | 0,83 |
  | Tomás de Berlanga | 0,97 | 0,92 | 0,81 | 0,77 |
  | Bellavista | 0,79 | 0,52 | 0,43 | 0,39 |
  | Barrio Frío | 0,76 | 0,62 | 0,53 | 0,49 |
  | El Manzanillo | 0,88 | 0,78 | 0,69 | 0,64 |
  | El Progreso | 0,80 | 0,54 | 0,44 | 0,40 |

- **Rediseñar la regla con 6 h no la mejora.** En validación cruzada, POD − POFD en La Cascada baja de 0,774 a 0,759 (de 0,653 a 0,648 con la red de hoy); en las demás zonas no cambia.
- **Añadida a la regla vigente en La Cascada (red de hoy):** «medio» 45 mm, «alto» 75 mm y «muy alto» 120 mm. «Alto» detecta lo mismo (92 %) y «muy alto» sube del 72,5 al 73,8 %.
- **150 tormentas de 6 h exactas por isla**, de 2 a 100 años según la IDF, que no entraron en el ajuste: con los valores elegidos no se detecta ninguna inundación más ni se adelanta ningún aviso, y las falsas alarmas suben 3 puntos en «alto» de La Cascada, y hasta 5 en «muy alto».
- La propuesta para la regla en vivo y el contraste con la lluvia medida están en `clima/docs/umbrales-la-cascada.md`.

**Por qué cambiaron las cifras de Santa Cruz en este documento (23-dic-2026).** Son dos causas, y ninguna es la ventana de 6 h:
- **El texto estaba atrasado.** Los datos ya se habían rehecho con el relieve nuevo y aquí seguían las cifras anteriores. Es casi todo el cambio: en La Cascada el texto decía 141 tormentas que inundan y los datos, 150; en Bellavista, 127 y 84. Los periodos de retorno de `../idf/` tampoco se habían rehecho.
- **Se movió el centro de 146 de las 500 tormentas** (mediana, 1,7 km) al volver a generar el lote. Causa probable: el DEM del 28-nov cambia la lista de celdas altas de donde se sortean. Efecto pequeño: de 150 a 149 en La Cascada y de 84 a 81 en Bellavista. Las otras 354 y las 500 de San Cristóbal dan lo mismo que antes.

## Lo que falta (y la tarea de los registros históricos)

- **Validar con inundaciones reales.** De cada evento hace falta:
  - fecha y **hora** en que llegó el agua;
  - lugar (coordenadas o calle);
  - profundidad (foto con referencia: puerta, muro, auto);
  - cuánto duró.

  Con eso se contrasta la regla v0.2, se calibra la pérdida F y se corrigen las horas de llegada del modelo. Antes de abril de 2026 solo hay lluvia diaria (FCD desde 1965, GSC desde 2015): esos eventos solo prueban la ventana de 24 h. Issue **#80**.
- **Períodos de retorno (#26)**: requieren curvas IDF (#24). La frecuencia de los mapas es la del conjunto sintético, no una probabilidad anual. Plan:
  1. curvas IDF provisionales de Santa Cruz: la lluvia de 24 h sale de los máximos anuales de la FCD (script 29) y la fracción de 1 y 3 h, de la lluvia de 5–15 min de 2026 y de GPM IMERG (#20);
  2. un periodo de retorno para cada tormenta sintética y mapas «se inunda con la lluvia de T años»;
  3. contraste con las fuentes externas: el estudio de intensidades del INAMHI de 2015 (#77), las series diarias de San Cristóbal (#78) y la tesis USFQ de las encañadas (#79).
- **Sensores:**
  - pluviómetro nuevo en la cuenca media de La Cascada (#19);
  - sensor de nivel en El Progreso (#81).
- **Límites del modelo:**
  - el DSM incluye techos y árboles: los «hoyos» sueltos se llenan aunque en la realidad drenen;
  - no hay red pluvial ni alcantarillas;
  - los pluviómetros sintéticos no tienen error ni cortes.

## Archivos

| Archivo | Qué es |
|---|---|
| `datos/<isla>/catalogo_tormentas.csv` | Parámetros de cada tormenta |
| `datos/<isla>/resultados_tormentas.csv` | Lluvia en cada estación (1, 3, 6 y 24 h) y calado y llegada en cada zona |
| `datos/<isla>/previo_llegada_<zona>.csv` | Lluvia de la zona hasta 15 min antes de que llegue el agua |
| `datos/<isla>/umbral_6h.json` · `barrido_6h.csv` | Ventana de 6 h: umbral elegido, incertidumbre, igual rareza y validación cruzada |
| `datos/<isla>/catalogo_6h.csv` · `resultados_6h.csv` | Las 150 tormentas de 6 h de comprobación |
| `datos/<isla>/resumen.json` | Regla v0.2, óptimo del modelo, AUC por estación y factor de suelo húmedo |
| `datos/<isla>/compromiso_<zona>.csv` | Detección, falsas alarmas y aviso al escalar «alto», y hora del 30-oct |
| `datos/<isla>/mejor_sitio_pluviometro.json` · `datos/escenarios_red.json` | Mejor sitio nuevo y efecto de añadir estaciones |
| `datos/<isla>/validacion_motor.json` | Motor nuevo frente a los scripts 24 y 25 |
| `figuras/` | Generador, frecuencia, umbrales, compromiso, pluviómetros, comparación de reglas y animaciones (MP4 y GIF) |
| `cache/` (no versionado) | Corridas individuales y pila de rasters |

Rehacer todo: `scripts/flujo.py --solo tormentas_sinteticas`, `--solo umbral_6h` y `--solo tormentas_figuras`, o los comandos de `flujo.toml`.
