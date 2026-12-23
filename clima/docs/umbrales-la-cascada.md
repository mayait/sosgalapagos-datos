# Nivel preliminar de inundación (v0.2, 2-nov-2026)

Regla propuesta por la sesión de coordinación a partir del informe técnico de La Cascada (`geodatos/estudios/la-cascada`, secciones de hidrología y `resumen.json`) y del registro de IERSE de abril a noviembre de 2026. **Pendiente de revisión por quien hizo el informe.** El JSON que usa el recolector es `recolector/umbrales_inundacion.json` y el cálculo está en `recolector/inundacion.py`.

## Por qué la intensidad y no el total diario
- El informe usa SCS-CN: 68 en condición normal, 47 en seca y 83 en húmeda, con un valor central de 76. La cuenca mide 42,33 km² y el vaso 50 000–62 000 m³, es decir, solo 1,2–1,5 mm de escorrentía sobre la cuenca. Según eso, el vaso se llenaría con 25–50 mm de lluvia si no hubiera pérdidas en el cauce.
- El registro no lo confirma. El 3-oct, Los Guayabillos midió 68 mm en el día (máximo de 12,6 mm/h). El 23-oct, Santa Rosa midió 97 mm (máximo de 28 mm/h). No consta inundación ninguno de esos días; falta confirmarlo.
- El 30-oct, en cambio, hubo 61–66 mm/h, 117–131 mm en 3 h y 179–238 mm en el día. Eso apunta a pérdidas grandes en el basalto: lo que manda es la intensidad en 1–3 h.
- La marea no influye en La Cascada: el rebose está a unos 12–13 m de altura y a 0,9–1,3 km del mar. Solo importa para la costa baja de 0–3 m.

## Regla
- Lluvia de referencia por zona: `R_v = máx(peso × lluvia en la ventana v)` sobre las estaciones válidas, con v ∈ {1 h, 3 h, 24 h}.
  - La Cascada: Los Guayabillos ×1, Santa Rosa ×0,75 (cociente del 30-oct, 179/238) e INAMHI Puerto Ayora ×1.
- Exclusiones:
  - estaciones con cobertura menor del 80 %;
  - estaciones que marcan 0 mm en 3 h mientras otra válida marca 10 mm o más;
  - Cerro Crocker queda fuera de todas las zonas.
  - Si no queda ninguna estación válida, el nivel es «sin datos», nunca «bajo».
- Umbrales (basta superar uno):

| Nivel | 1 h | 3 h | 24 h | Probabilidad orientativa |
|---|---|---|---|---|
| Muy alto | 45 | 90 | 150 | más del 60 % |
| Alto | 30 | 60 | 100 | 25–60 % |
| Medio | 15 | 30 | 50 | 5–25 % |
| Bajo | — | — | — | menos del 5 % |

  - **Medio:** según el SCS, el vaso podría empezar a llenarse.
  - **Alto:** supera todo lo registrado sin inundación conocida.
  - **Muy alto:** se acerca al 30-oct (unos 2/3 de lo medido en 1 y 3 h).
- Humedad antecedente: P5d es la lluvia de los 5 días anteriores a las últimas 24 h. Con P5d < 36 mm, umbrales ×1,2; con P5d > 53 mm, ×0,8. Son los cortes del SCS.
- Persistencia: el nivel se mantiene 3 h, porque el pico llega 1,5–3,5 h después de la lluvia (tc de Kirpich–Témez).
- Otras zonas, todas «sin calibrar»:
  - Parte alta de Santa Cruz: estaciones locales sin el factor 0,75.
  - San Cristóbal: máximo de las estaciones del GSC y el INAMHI.
  - Isabela: «sin datos».
- La probabilidad es juicio experto basado en un solo evento calibrado; no es estadística. Se muestra como rango orientativo.

## Prueba retrospectiva (La Cascada)
- 30-oct 21:20, hora de Galápagos: **muy alto** (R1h 58, R3h 131, R24h 178).
- 3-oct: bajo.
- 23-oct: medio.

## Advertencia que se muestra
«Nivel preliminar y no oficial, calculado por SOS Galápagos con la lluvia medida y un estudio técnico preliminar que tiene un solo evento de referencia (30-oct-2026). No es una alerta oficial: siga siempre las indicaciones del COE, la SNGR y el ECU 911.»

## Para mejorarlo
- Confirmar si hubo inundación el 3-oct, el 23-oct y el 1/2-nov, y ajustar con eso el umbral de «alto».
- Usar marcas de agua.
- Construir curvas IDF con la serie diaria del GSC desde 2015 y la de la FCD desde 1965.
- Revisar el pluviómetro de Los Guayabillos: marca 0 desde el 31-oct.

## Cambios de la v0.2

Revisión del especialista en gestión de riesgos del comité de estudios. Simuló la regla con la serie de IERSE de abril a noviembre de 2026.

- **Silencio en alerta = alarma.** Si las estaciones de una zona dejan de transmitir y el nivel era «alto» o más en las últimas 8 h, el nivel pasa a «muy alto».
  - Solo se aplica si el recolector consultó la fuente con éxito, es decir, si fue la estación la que calló.
  - Si falla nuestra recolección, se muestra «sin datos» con el último nivel conocido.
- **Cobertura solo en las ventanas cortas.** El 80 % se exige en 1 h y 3 h. Así un corte no deja ciega la regla durante un día entero en la ventana de 24 h.
- **Persistencia de 8 h** en lugar de 3. El vaso se vació entre las 00:00 y las 08:00 del 31-oct.
- **Sin ajuste en seco.** El único evento calibrado ocurrió con el suelo seco: subir los umbrales retrasó la alerta de las 18:51 a las 19:05. Solo se mantiene la rebaja del 20 % con suelo húmedo.
- **Probabilidad cualitativa** (poco probable, posible, probable, muy probable), en lugar de porcentajes sin base estadística.

Simulación del 30-oct:
- medio a las 15:15 (por Santa Rosa);
- alto a las 19:05, con 2,6–3,8 h de margen hasta el pico modelado (21:40–22:50);
- muy alto a las 20:55.
El vaso se llenó entre las 16:50 y las 18:10, y solo lo precedió «medio».

«Alto» de la regla (30/60/100 mm) coincide con la «alerta» del estudio de Santa Cruz (sección 11): 30 mm en 1 h y 50 mm en 3 h.

**Pendientes:**
- Santa Rosa está a 6,6 km de la cuenca y Los Guayabillos, a 0,4 km fuera de ella. Hay que asignar estaciones por sector.
- Confirmar con el GAD o el COE si hubo anegamientos el 3-oct, el 23-oct y el 1–2-nov.

- 2-nov-2026: se añadió a La Cascada la estación particular WeatherLink de Erna en Puerto Ayora (Davis Vantage Vue), con peso 1, como segundo pluviómetro costero junto a INAMHI M0191.
  - Está en la costa, aguas abajo de la cuenca, y **no representa la lluvia de la cuenca alta**. Como R es un máximo, no puede bajar el nivel, pero un chubasco costero sí puede subirlo.
  - El pluviómetro es un balancín pequeño de 0,01" (0,254 mm) y subestima la lluvia intensa.
  - Se descartan los saltos de más de 100 mm/h.
  - Es la estación de Erna, en Puerto Ayora (−0,7534 / −90,3120); se publica con su nombre y su ubicación exacta (autorizado el 2-nov-2026).

## Referencias horarias del modelo 2D (ANUGA / LISFLOOD-ACC, 30-oct, hora de Galápagos)
- Primera llegada de agua (0,1 m) al punto bajo: 15:36. La regla daba «medio» a las 15:15.
- Agua en el centro del barrio: 20:37. «Alto» se activó a las 19:05, unas 1,5 h antes.
- Máximo: 22:08. «Muy alto» se activó a las 20:55.

## San Cristóbal: umbrales propios (12-nov-2026)

Hasta el 12-nov, San Cristóbal usaba los umbrales de La Cascada y estaba «sin calibrar». Ese día marcó «alto» a las 08:00 y «muy alto» a las 11:00, pero lo que pasó en la isla fue de nivel medio. Se calibró con los dos eventos que tienen impactos conocidos:

| Evento | Qué pasó | R1h | R3h | R24h | Datos |
|---|---|---|---|---|---|
| 31-oct-2026 | Desborde de las cañadas Barrio Frío y Divino Niño en la mañana (SNGR, ECU 911). El 1-nov, la SNGR no registró vías inundadas ni viviendas afectadas | 39,1 (El Junco, Cerro Alto) | 79,5 (Cerro Alto) | 204,2 (El Junco) | INAMHI horario de las estaciones USFQ (M5300–M5303); M0221 sin datos |
| 12-nov-2026 | Unos 15 cm de agua frente a la USFQ y agua en algunas casas cerca del malecón (reporte de la coordinación) | 44,0 (Puerto Baquerizo, M0221) | 68,7 (M0221) | 144,5 (El Junco) | GSC-USFQ e INAMHI M0221, cada 5 min |

| Nivel | 1 h | 3 h | 24 h |
|---|---|---|---|
| Muy alto | 80 | 140 | 330 |
| Alto | 55 | 95 | 230 |
| Medio | 20 | 35 | 80 |

- **Alto** queda por encima de los dos eventos, con márgenes del 25 % (1 h), 19 % (3 h) y 13 % (24 h).
- **Medio:** con estos umbrales, el 12-nov habría marcado «medio» desde las 03:00, unas 7 h antes del pico (10:00–11:00).
- **Muy alto** = 1,5 × «alto», la misma proporción que en La Cascada. No hay un evento grave de referencia en San Cristóbal.
- **Sin rebaja por suelo húmedo** (`ajuste_humedad: false`): los dos eventos ya ocurrieron con el suelo húmedo, así que rebajar otra vez los umbrales contaría ese efecto dos veces.
- Estaciones con peso 1: El Junco, Cerro Alto, El Mirador, Merceditas e INAMHI M0221. R sigue siendo el máximo entre ellas, así que El Junco (548 m) suele mandar en 24 h, aunque los impactos se vieron en la costa de Puerto Baquerizo.
- Los umbrales y los datos de cada evento están en `umbrales_inundacion.json` (zona `san-cristobal`, claves `umbrales` y `calibracion`).

**Pendiente:** con solo dos eventos de nivel medio, no se sabe dónde empieza el nivel alto. Conviene registrar cada lluvia fuerte con lo que pasó (calles, cañadas, viviendas, barrios) y reajustar. También falta asignar las estaciones por cuenca (la quebrada de Playa Mann y el campus USFQ, Barrio Frío, Divino Niño).

## Correcciones del 12-nov-2026 (revisión del sistema)

- **Persistencia cada 5 minutos.** Antes, el nivel solo se guardaba a la hora en punto: un «alto» que ocurría entre dos horas desaparecía en la siguiente corrida (15 min después) en vez de mantenerse 8 h, y el silencio en alerta podía no activarse. Ahora el nivel instantáneo se evalúa cada 5 min de las últimas 80 h; el historial de 72 h muestra el nivel más alto de cada hora.
- **Ventanas hasta el último dato de cada estación.** Antes, la cobertura del 80 % se contaba hasta la hora actual: una estación con 15 min o más de retraso (el INAMHI llega con 10–17 min) quedaba fuera aunque estuviera midiendo lluvia fuerte. Ahora las ventanas de 1, 3 y 24 h terminan en su último dato, y la estación se usa si ese dato tiene 30 min o menos (`frescura_max_min`).
- **Silencio solo si de verdad callan.** Antes, si todas las estaciones llegaban con retraso, la regla podía publicar «muy alto» por un silencio que era solo latencia. Ahora la zona solo está «callada» si ninguna estación mandó datos en los últimos 60 min (`silencio_min`).

## Parte alta de Santa Cruz: saturación en 72 h y nivel por reportes de campo (15-nov-2026)

El 15-nov hubo inundaciones fuertes en Bellavista y Santa Rosa casi sin lluvia ese día (Miconia 11 mm, Santa Rosa 5 mm) y sin nubes de convección. Venían de la víspera: el 14-nov Miconia midió 210 mm y Santa Rosa 120 mm, después de 160 mm en Miconia entre el 11 y el 13. Con el suelo saturado, el agua subterránea y las depresiones drenan despacio y la inundación llega con ~1 día de retraso. La regla solo miraba 1, 3 y 24 h con 8 h de persistencia, así que el 15-nov marcaba «bajo».

- **Miconia** (Ambient, 422 m, al norte de Bellavista) entra en la zona con peso 1. Era la única estación activa de la parte alta además de Santa Rosa; Los Guayabillos está dañada.
- **Ventana de 72 h** solo en esta zona: medio ≥ 120 mm, alto ≥ 200 mm, muy alto ≥ 320 mm, sin rebaja por suelo húmedo (esa ventana ya mide la saturación). Prueba: el 15-nov a las 20:35 da «alto» (Miconia ≈ 250 mm en 72 h); el 13-nov, después de 160 mm sin inundaciones reportadas, da «medio». Es un solo evento: hay que ajustarlo con los siguientes.
- **Nivel por reportes de campo** (`recolector/niveles_manuales.json`): la coordinación puede subir el nivel de una zona con un motivo y una fecha de vencimiento. Nunca baja el nivel calculado. La página lo muestra con «✋ Nivel elevado por reportes de campo». El 15-nov se puso «alto» en la parte alta hasta el 16-nov a las 20:30 (hora de Galápagos).
- **Pendiente:** Cerro Crocker marcó solo 3,6 mm el 14-nov (Miconia 210 mm): su pluviómetro parece obstruido. Revisarlo antes de usarlo.

## Calibración del 21-nov-2026 (segundo evento)

El 21-nov hacia las 05:00 (hora de Galápagos) La Cascada volvió a desbordarse, con una inundación más fuerte que la del 30-oct según los reportes, y se inundó la parte alta. Comparación en `eventos/2026-11-21_inundacion/` (`scripts/08_comparar_eventos.py`).

| | 30-oct (21:20) | 21-nov (~05:00) |
|---|---|---|
| Dónde llovió fuerte | parte alta: Miconia 82 / 164 / 260 mm (1 h / 3 h / 24 h), Santa Rosa 71 / 136 / 232 | Puerto Ayora: Evolución 43 / 110 / 173, Casa Marina 43 / 100 / 164, Erna 32 / 74 / 126; parte alta menos (Miconia 54 / 100 / 146, Santa Rosa 22 / 55 / 92) |
| Lluvia de los 5 días previos | casi nada (Miconia 17 mm) | suelo saturado (Miconia 237 mm, Santa Rosa 102 mm, Evolución 75 mm) |
| Regla anterior en La Cascada | «alto» 5,7 h antes y «muy alto» 40 min antes | solo «alto», 1,8 h antes: Los Guayabillos dañada, Charles Darwin con 0 mm en 3 h (14 en 24 h) y Erna era la única estación válida |

**Cambio:** se añaden a La Cascada Evolución y Casa Marina (Puerto Ayora) con peso 1. Los umbrales no cambian.

- **21-nov:** la regla da «alto» 2,5 h antes y «muy alto» 2,2 h antes del desbordamiento. Además, la humedad antecedente pasa a «húmeda», con umbrales ×0,8.
- **30-oct:** sin cambio.
- **Historia de Evolución (ago-2024 a nov-2026):**
  - «muy alto» solo sale el 30/31-oct y el 21-nov.
  - «alto» sale además el 25–27-mar-2025, el 24-feb-2026, el 2-nov y el 14-nov.
  - **Hay que confirmar si hubo anegamientos esos días.**

Lección: el desbordamiento no exige lluvia extrema en la parte alta. Con el suelo saturado, unos 100–110 mm en 3 h sobre la parte baja bastaron.

## Ventana de 6 horas (R6h): propuesta del 23-dic-2026, NO vigente

El Parque Nacional Galápagos pidió añadir la lluvia acumulada en 6 h. Se rehicieron las tormentas sintéticas con el modelo 2D y se contrastó con la lluvia medida. **Conclusión: R6h es casi redundante.** Se puede añadir sin apenas falsas alarmas nuevas, pero casi no adelanta el aviso.

| Zona | Medio | Alto | Muy alto |
|---|---|---|---|
| La Cascada | 45 | 75 | 110 |
| Parte alta de Santa Cruz | 45 | 75 | 110 |
| San Cristóbal | 50 | 145 | 210 |

Milímetros en 6 h. Los umbrales de 1, 3, 24 y 72 h no cambian. El JSON para la plataforma, con los rangos de incertidumbre, está en [`propuesta_umbrales_r6h.json`](propuesta_umbrales_r6h.json).

### Por qué puede aportar tan poco
La regla dice «basta superar uno». Entonces R6h solo añade avisos si su umbral está entre el de 3 h y el menor de dos valores: el de 24 h o el doble del de 3 h. Si caen 120 mm en 6 h, en alguna de las dos mitades cayeron al menos 60 mm en 3 h, y «alto» ya había saltado. En La Cascada queda un margen de 60–100 mm para «alto» y de 90–150 mm para «muy alto».

### Cómo se eligieron
- **Criterio:** el valor más bajo que añade como mucho 1 punto de falsas alarmas a la regla vigente en 500 tormentas sintéticas por isla (`geodatos/scripts/45_umbral_6h.py`). Los dos eventos no entran en ese cálculo.
- **«Muy alto» de La Cascada:** el criterio da 110 mm con la red del estudio y 120 mm con la red de hoy. Se tomó 110: con la red de hoy añade 4 puntos de detección y 1,1 de falsas alarmas, apenas por encima del límite de 1. Es una decisión de criterio experto, y al tomarla ya se sabía que 110 adelanta 5 minutos el 30-oct. **Con 120 el adelanto es 0.**
- **«Muy alto» de San Cristóbal:** el criterio da 170 mm, pero lo sostienen muy pocas tormentas. Se tomó 210, que es la lluvia de 6 h tan rara como los umbrales vigentes de 3 y 24 h (204–212 mm) y casi 1,5 × «alto».
- **«Alto» de San Cristóbal** queda un 33 % por encima de lo máximo medido en 6 h en los eventos de nivel medio: 106,8 mm el 31-oct (Cerro Alto, dato horario) y 109,0 mm entre el 12 y el 15-nov.

### Contraste con la lluvia medida (`eventos/evaluacion_r6h/`, `scripts/11_evaluar_r6h.py`)

Hora de Galápagos en que cada ventana, por sí sola, llega al nivel en La Cascada:

| | R1h | R3h | R6h propuesta | R24h | Regla vigente | Con R6h |
|---|---|---|---|---|---|---|
| 30-oct, alto | 15:40 | 20:05 | 19:30 | 19:35 | 15:40 | 15:40 |
| 30-oct, muy alto (desborde 21:20) | 20:35 | 20:35 | 20:30 | 20:40 | 20:35 | **20:30** |
| 21-nov, alto | 02:35 | 03:10 | 03:30 | 02:25 | 02:25 | 02:25 |
| 21-nov, muy alto (desborde ~05:00) | 02:50 | 04:00 | 04:25 | 03:45 | 02:50 | 02:50 |

- **Aciertos:** 2 de 2 con R6h y sin ella.
- **Falsas alarmas (15-ago-2024 a 22-dic-2026):** la regla vigente da 9 episodios de «alto», 7 de ellos sin inundación conocida, y 3 de «muy alto», 1 sin inundación conocida. R6h no añade ni quita ninguno: solo alarga «alto» 3,5 h en total.
- **Más abajo sí costaría:** en la parte alta, 65–70 mm para «alto» añade un episodio (14-jun-2026) y 95–100 mm para «muy alto», otro (23-oct-2026), sin inundación conocida.
- **En las tormentas sintéticas de La Cascada** (red del estudio), R6h adelanta «alto» en 8 de las 149 que inundan (mediana, 62 min) y «muy alto» en 17 (40 min). En el lote aparte de tormentas de 6 h exactas no adelanta ninguna y suma hasta 5 puntos de falsas alarmas.
- **Parte alta y San Cristóbal:** tampoco cambia la hora de ningún nivel en los eventos conocidos.

**Límites:** son dos desbordamientos, así que no hay estadística posible. «Sin inundación» quiere decir «sin inundación conocida». Hasta abril de 2026 la serie es de una sola estación en la costa (Evolución).

### Ventana de 12 horas
Ningún umbral ni modelo de alerta la usa. Solo existe como una de las duraciones de las curvas IDF (`geodatos/estudios/idf/datos/idf_puntos.csv`).
