# Lámina batimétrica de Galápagos (estilo de carta náutica)

Pieza artística de la edición «Art Galápagos»: un mapa batimétrico del archipiélago con el oficio gráfico de una carta náutica, en PDF vectorial para imprimir en grande. **No es una carta oficial ni sirve para navegar**, y lo dice en la cartela, en las notas y al pie. Es un mapa nuevo hecho con datos abiertos que permiten venderlo: no copia ninguna carta publicada ni lleva sellos, nombres o numeración de instituciones.

## Estado y formatos

- **faltan formatos**. PDF vectorial terminado; faltan JPEG y TIFF menores.

Los archivos no van a git: están en la carpeta de entregas, en `carta-galapagos/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `carta-galapagos` | B0 | PDF | — |
| `carta-galapagos` | A0 | PDF, TIFF | 9934 × 14044 px, 300 ppp |
| `carta-galapagos` | A1 | PDF | — |
| `carta-galapagos` | A2 | PDF | — |
| `carta-galapagos` | A3 | PDF | — |
| `emblema-art-galapagos` | — | SVG | — |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Colores de papel y tinta | `carta_nautica.py`: `PAPEL`, `TINTA` |
| Tamaños | `FORMATOS` y `--formato` |
| Encuadre | `MARGEN` y los límites del marco en `carta_nautica.py` |
| Reservas marinas | `--sin-reservas` |
| Emblema | `carta_nautica_emblema.svg` (se reemplaza el archivo) |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Cómo se genera

Desde la raíz del repositorio:

```sh
geodatos/.venv/bin/python -I arte-mapas/carta-nautica/carta_nautica.py --formato todos   # B0, A0, A1, A2 y A3
geodatos/.venv/bin/python -I arte-mapas/carta-nautica/carta_nautica.py --formato A0      # un solo tamaño
geodatos/.venv/bin/python -I arte-mapas/carta-nautica/carta_nautica.py --borrador        # solo PDF y vista de 2000 px
geodatos/.venv/bin/python -I arte-mapas/carta-nautica/carta_nautica.py --sin-reservas    # sin los límites de las reservas
```

Descarga lo que falta a `geodatos/descargas/carta_nautica/` (no va a git) y escribe en `informes/carta-galapagos/` (solo local): un PDF por tamaño, el TIFF del A0 a 300 ppp, las vistas, los recortes y `resumen.json`. Tarda unos 30 segundos por tamaño.

## Fuentes y licencias

| Capa | Fuente | Licencia | ¿Permite venta? | Atribución exacta (va en la nota «Fuentes y licencias» de la lámina) |
|---|---|---|---|---|
| Batimetría, veriles y sondas | GEBCO_2026 Grid, 15 segundos de arco | Dominio público | Sí | GEBCO Compilation Group (2026), GEBCO_2026 Grid, doi:10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa |
| Costa, islas y topónimos | OpenStreetMap | ODbL 1.0 | Sí, con atribución (la lámina es una «obra producida») | © colaboradores de OpenStreetMap, licencia ODbL 1.0 (openstreetmap.org/copyright) |
| Topónimos (canales, puntas, bahías, rocas) | GeoNames | CC BY 4.0 | Sí, con atribución | GeoNames (geonames.org), CC BY 4.0 |
| Curvas de nivel y cotas | Copernicus DEM GLO-90 | Licencia del Copernicus DEM (GLO-30 y GLO-90): uso libre, también comercial, con su mención | Sí, con la mención obligatoria | © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, facilitado bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados |
| Límite de la Reserva Marina de Galápagos | Trazo propio: 40 millas náuticas alrededor de la envolvente de las islas, calculada con la costa de OpenStreetMap | Propio (la costa, ODbL 1.0) | Sí | Límites aproximados, de trazo propio (Art Galápagos) |
| Límite de la Reserva Marina Hermandad | Trazo propio con los siete vértices del Acuerdo Ministerial MAATE-2022-041 de Ecuador (texto oficial, recogido en el Plan de Manejo de 2023) | Propio; las coordenadas son un texto legal público | Sí | Hermandad, con los vértices del Acuerdo Ministerial MAATE-2022-041 (Ecuador) |
| Declinación magnética | WMM2025 (NOAA NCEI y British Geological Survey) | Dominio público | Sí | WMM2025, dominio público |
| Tipografía | Liberation Serif y Liberation Sans | SIL OFL 1.1 | Sí (incrustada en el PDF) | Liberation, SIL OFL 1.1 |

**Todas las fuentes permiten vender la lámina.** Se quitó WDPA (Protected Planet), que no permite el uso comercial sin permiso: ya no se descarga ni se usa su geometría. La atribución completa va en la nota «Fuentes y licencias» de la lámina (en todos los tamaños) y el pie nombra las fuentes.

### Límites de las reservas: trazo propio y aproximado

OpenStreetMap no sirve aquí: tiene la Reserva Marina de Galápagos solo como una línea suelta y no tiene Hermandad. Por eso los dos límites se trazan en el guion:

- **Reserva Marina de Galápagos**: la línea de 40 millas náuticas alrededor de la envolvente de las islas, que hace de línea base (de Darwin a Pinta y de Pinta a Genovesa al norte; convexa en el resto).
- **Reserva Marina Hermandad**: del vértice 1 al 2 por el ecuador, al 3, de ahí por la línea de 60 millas hasta el 4, rectas al 5, al 6 y al 7, y de vuelta al 1 por el límite de la otra reserva, como lo describe su acuerdo. El tramo entre el 5 y el 6, que sigue la zona especial de la frontera con Costa Rica, va como una recta.

Como comprobación, los cuatro vértices oficiales que caen sobre las líneas de 40 y 60 millas quedan a menos de 0,05 millas náuticas de las nuestras. Aun así son límites **aproximados**, y la lámina lo dice en sus notas.

## Método

- **Proyección** Mercator sobre WGS 84. Se compone en milímetros de B0 a 1:700 000 en el ecuador y se reduce al tamaño pedido (A0 queda a 1:832 000). Marco: 93°11′ W a 87°31′ W y 4°12′ S a 4°04′ N.
- **Veriles** de 200, 500, 1000, 2000 y 3000 m sobre un único fondo suavizado (poco en las laderas, mucho en los llanos), para que no se crucen. Se descartan los lazos cerrados de menos de 30 mm y cada línea se redondea. Son un dibujo generalizado, no un levantamiento.
- **Tinta azul** hasta el veril de 200 m, con una franja mínima alrededor de toda tierra.
- **Sondas**: valor de la rejilla sin suavizar en el centro de cada cifra, en metros. Van primero los bajos, más juntas cerca de las islas, y no pisan líneas, rótulos ni tierra. Una sonda no se pone si contradice el veril entre el que cae.
- **Cotas** del relieve Copernicus (tiene un sesgo de 2 a 3 m frente al IGM); curvas cada 200 m.
- **Declinación** calculada en el guion con los coeficientes WMM2025 para 2026,5 y comprobada contra los valores de prueba que publica la NOAA (error máximo 0,005°).
- **Tamaños**: cada formato se compone de nuevo con un suelo de 5 pt para la letra y de 0,2 pt para las líneas ya reducidas. Por eso los tamaños pequeños llevan menos sondas y menos rótulos, no letra ilegible.

## Emblema y sellos

Los sellos son de «Art Galápagos» y son dibujos propios. El emblema se lee de `arte-mapas/carta-nautica/carta_nautica_emblema.svg`. Para usar otro, se reemplaza ese archivo por un SVG de trazados con relleno (textos convertidos a curvas, sin arcos `A`); si se borra, el guion lo vuelve a dibujar.

## Lo que no lleva

No se encontró una fuente abierta fiable para la zona marina especialmente sensible (ZMES), la zona a evitar, la línea base legal ni la zonificación interna de las reservas (no pesca, pesca responsable), así que no se dibujan. Tampoco lleva faros ni los recuadros de las cartas de detalle.
