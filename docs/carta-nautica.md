# Lámina batimétrica de Galápagos (estilo de carta náutica)

Pieza artística de la edición «Art Galápagos»: un mapa batimétrico del archipiélago con el oficio gráfico de una carta náutica, en PDF vectorial para imprimir en grande. **No es una carta oficial ni sirve para navegar**, y lo dice en la cartela, en las notas y al pie. Es un mapa nuevo hecho con datos abiertos: no copia ninguna carta publicada ni lleva sellos, nombres o numeración de instituciones.

## Cómo se genera

Desde `geodatos/`:

```sh
.venv/bin/python -I scripts/42_carta_nautica.py --formato todos   # B0, A0, A1, A2 y A3
.venv/bin/python -I scripts/42_carta_nautica.py --formato A0      # un solo tamaño
.venv/bin/python -I scripts/42_carta_nautica.py --borrador        # solo PDF y vista de 2000 px
.venv/bin/python -I scripts/42_carta_nautica.py --sin-reservas    # sin los límites de WDPA
```

Descarga lo que falta a `geodatos/descargas/carta_nautica/` (no va a git) y escribe en `informes/carta-galapagos/` (solo local): un PDF por tamaño, el TIFF del A0 a 300 ppp, las vistas, los recortes y `resumen.json`. Tarda unos 30 segundos por tamaño.

## Fuentes y licencias

| Capa | Fuente | Licencia |
|---|---|---|
| Batimetría, veriles y sondas | GEBCO Compilation Group (2026), GEBCO_2026 Grid, 15 segundos de arco, doi:10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa | Dominio público |
| Costa, islas y topónimos | OpenStreetMap | ODbL 1.0 |
| Topónimos (canales, puntas, bahías, rocas) | GeoNames | CC BY 4.0 |
| Curvas de nivel y cotas | Copernicus DEM GLO-90, © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, facilitado bajo COPERNICUS por la Unión Europea y la ESA | Uso libre con esa mención |
| Reserva Marina de Galápagos y Hermandad | UNEP-WCMC y UICN, Protected Planet (WDPA), diciembre de 2026 | Condiciones de uso de Protected Planet: **el uso comercial necesita permiso de UNEP-WCMC** |
| Declinación magnética | WMM2025 (NOAA NCEI y British Geological Survey) | Dominio público |
| Tipografía | Liberation Serif y Liberation Sans | SIL OFL 1.1 |

Si la lámina se va a vender, hay que pedir permiso a UNEP-WCMC por los límites de las reservas o generarla con `--sin-reservas`.

## Método

- **Proyección** Mercator sobre WGS 84. Se compone en milímetros de B0 a 1:700 000 en el ecuador y se reduce al tamaño pedido (A0 queda a 1:832 000). Marco: 93°11′ W a 87°31′ W y 4°12′ S a 4°04′ N.
- **Veriles** de 200, 500, 1000, 2000 y 3000 m sobre un único fondo suavizado (poco en las laderas, mucho en los llanos), para que no se crucen. Se descartan los lazos cerrados de menos de 30 mm y cada línea se redondea. Son un dibujo generalizado, no un levantamiento.
- **Tinta azul** hasta el veril de 200 m, con una franja mínima alrededor de toda tierra.
- **Sondas**: valor de la rejilla sin suavizar en el centro de cada cifra, en metros. Van primero los bajos, más juntas cerca de las islas, y no pisan líneas, rótulos ni tierra. Una sonda no se pone si contradice el veril entre el que cae.
- **Cotas** del relieve Copernicus (tiene un sesgo de 2 a 3 m frente al IGM); curvas cada 200 m.
- **Declinación** calculada en el guion con los coeficientes WMM2025 para 2026,5 y comprobada contra los valores de prueba que publica la NOAA (error máximo 0,005°).
- **Tamaños**: cada formato se compone de nuevo con un suelo de 5 pt para la letra y de 0,2 pt para las líneas ya reducidas. Por eso los tamaños pequeños llevan menos sondas y menos rótulos, no letra ilegible.

## Emblema y sellos

Los sellos son de «Art Galápagos» y son dibujos propios. El emblema se lee de `geodatos/scripts/carta_nautica_emblema.svg`. Para usar otro, se reemplaza ese archivo por un SVG de trazados con relleno (textos convertidos a curvas, sin arcos `A`); si se borra, el guion lo vuelve a dibujar.

## Lo que no lleva

No se encontró una fuente abierta fiable para la zona marina especialmente sensible (ZMES), la zona a evitar, la línea base ni la zonificación interna de las reservas (no pesca, pesca responsable), así que no se dibujan. Tampoco lleva faros ni los recuadros de las cartas de detalle.
