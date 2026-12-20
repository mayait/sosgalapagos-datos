# Hoja antigua con relieve

Una carta náutica antigua de Galápagos, de dominio público, con las islas levantadas del papel: la carta hace de piel y el relieve de hoy le pone la luz. Los rótulos, el mar y los márgenes quedan planos y nítidos.

La pieza principal es la **carta de FitzRoy (1841)**: un máster de 1000 × 1333 mm a 300 ppp (11 811 × 15 748 px) y, desde él, las láminas A0, A1 y A2. También queda el flujo de la edición de 1953, a 600 × 800 mm.

## Fuentes y licencias

| Qué | Fuente | Licencia |
|---|---|---|
| Carta n.º 1375 del Almirantazgo, «Galapagos Islands», levantada por el capitán Robert FitzRoy y los oficiales del H.M.S. Beagle (1836), edición de 1841 | Escaneo de Royal Museums Greenwich en [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Galapagos_Islands,_Published_1841.jpg), 5793 × 7828 px | Dominio público (derechos de la Corona vencidos) |
| La misma carta, edición de 1953, «Archipiélago de Colón (Galapagos Islands)» | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Archipelago_de_Colon_(Galapagos),_Published_1953.jpg), 16 342 × 11 237 px | Dominio público (derechos de la Corona vencidos) |
| Relieve | Copernicus DEM GLO-30 (ESA) | Libre, con atribución |
| Tipografía del pie | Cormorant Garamond | SIL Open Font License |

**¿Hay un escaneo mejor de la carta de FitzRoy?** Se buscó en Wikimedia Commons, David Rumsey, Harvard, la Biblioteca del Congreso y la biblioteca de imágenes de Royal Museums Greenwich. No hay ninguno libre con más píxeles: el archivo grande del RMG solo se entrega con licencia de pago y la carta francesa de 1840 es otro grabado. Con 5793 px de ancho, a 1 m salen unos 150 ppp reales; por eso la tinta se reconstruye (paso 0).

Los escaneos, el relieve y los renders pesan mucho y viven en `geodatos/descargas/hoja-antigua/`, fuera de git.

## Cómo se hace

1. **`00_reconstruir_tinta.py` (solo FitzRoy).** Separa el papel de la tinta. El papel (color, manchas, pliegues) se estima rellenando por debajo de la tinta con el papel vecino. La tinta se amplía con un spline al doble de la resolución final, se le afila el borde con una curva empinada y se promedia 2 × 2: el trazo queda limpio, como vectorizado, pero **no se reconoce ni se redibuja ninguna letra, sonda o línea**. No se usa ningún generador de imágenes. Lo que no llega a trazo (suciedad, moho) queda como veladura. Al papel se le añade un grano fino con semilla fija. Se quita lo único que no es de la carta: el sello rojo de la biblioteca y la signatura a lápiz.
2. **`01_ajuste_1841.py` / `01_ajuste_1953.py`.** Localiza la retícula de la carta y lleva el Copernicus a los píxeles del escaneo. La carta no se deforma nunca; se deforma el relieve. En la de FitzRoy cada isla se estira hasta la costa dibujada con una placa delgada (residuo de costa ≤ 0,1 km). Los rótulos y las sondas no se levantan: el mar se «inunda» por el papel en blanco para despegarlos de la costa, y un islote solo casa con un islote (si no casa, se queda plano). La de FitzRoy saca además las alturas en una rejilla de 25 m (`alturas2.npz`), que es toda la resolución del Copernicus.
3. **`02_relieve_blender.py`.** Blender Cycles, sin interfaz. Arcilla blanca, cámara cenital ortográfica y dos pases: solo sol y solo cielo. Receta del banco de relieve: exageración 6, «resolution bumping» al 50 % (σ = 1,2 km), sol desde el noroeste (acimut 315°) a 15° de altura, disco de 3°. Para imprimir en grande se renderiza por teselas de 2048 px con margen; cada una se guarda al terminar y el trabajo se puede retomar.
4. **`03_componer.py`** (600 × 800 mm) y **`04_fitzroy_grande.py`** (máster y serie A). Mezclan 55 % sol + 45 % cielo, dan la curva de tono por percentiles y multiplican la carta por la luz, en luz lineal. La sombra no va a negro: va a un sepia rojizo. Sobre el mar la sombra arrojada va al 60 %, para que las sondas se lean debajo, y bajo los rótulos y cotas escritos sobre la tierra se aclara hasta el medio tono. Montan la hoja sobre un fondo claro con su sombra, el emblema de Art Galápagos y el crédito. Las láminas salen en TIFF sin pérdida (RGB de 8 bits, Deflate, sRGB incrustado, 300 ppp escritos), con una vista de 2000 px cada una y tres recortes al 100 %.
5. **`05_propuesta_cuadros.py`.** Boceto de la carta repartida en varios cuadros (2 × 2 cuadros A2 suman un A0). Solo es una vista de pared.

## Tamaños

La carta nunca se recorta ni se deforma: va centrada, con el sobrante repartido entre el margen de arriba y el pie.

| Tamaño | Lámina (mm) | Ancho de la carta | ppp del archivo | ppp reales del escaneo | Archivo | Recomendación |
|---|---|---|---|---|---|---|
| Máster | 1000 × 1333 | 920 mm | 300 | 160 | `fitzroy-1841-relieve_1000x1333mm_300ppp.tif` | Para pared grande, vista a más de 1 m |
| A0 | 841 × 1189 | 785 mm | 300 | 187 | `fitzroy-1841-relieve_A0_300ppp.tif` | **La recomendada** |
| A1 | 594 × 841 | 555 mm | 300 | 265 | `fitzroy-1841-relieve_A1_300ppp.tif` | Muy buena: todo el detalle del escaneo |
| A2 | 420 × 594 | 392 mm | 300 | 375 | `fitzroy-1841-relieve_A2_300ppp.tif` | Vale; las abreviaturas más pequeñas piden lupa |
| A3 | 297 × 420 | 277 mm | — | — | no se entrega | Las sondas quedarían de menos de 1 mm de alto |

Los «ppp reales» son los píxeles del escaneo (5793 de ancho) repartidos en el ancho de la carta. Por debajo de 300, lo que da nitidez de imprenta es la tinta reconstruida. El crédito del pie nunca baja de 5 pt. Para varios cuadros se propone un políptico de 2 × 2 cuadros A2 (la lámina A0 partida en cuatro); se hace el archivo final cuando se apruebe.

```sh
P=geodatos/.venv/bin/python
B="/usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup"

$P -I laminas/hoja-antigua-relieve/00_reconstruir_tinta.py                       # piel.npy, 10 866 × 14 683 px
DEM_DIR=geodatos/descargas/dem $P -I laminas/hoja-antigua-relieve/01_ajuste_1841.py
# luz en pequeño (da el papel plano y los percentiles) y luz por teselas al tamaño de impresión
$B -P laminas/hoja-antigua-relieve/02_relieve_blender.py -- '{"pieza":"1841","escala":0.3,"paso":2,"exag":6,"sol_altura":15}'
$B -P laminas/hoja-antigua-relieve/02_relieve_blender.py -- \
  '{"pieza":"1841","escala":1.875712066286898,"paso":1,"factor":2,"exag":6,"sol_altura":15,"muestras":128,"tesela":2048}'
EMBLEMA_SVG=ruta/al/emblema.svg $P -I laminas/hoja-antigua-relieve/04_fitzroy_grande.py --salida DIR    # máster, A0, A1 y A2
```

En una Mac de 16 GB compartida: un solo Blender a la vez (`lockf`), 4 hilos y CPU (la GPU se queda sin memoria).

## Límites que conviene saber

- **El detalle es el del escaneo.** La reconstrucción da bordes limpios a 300 ppp, pero no añade información: las cursivas más pequeñas y el achurado más fino se ven como en el original, solo que sin el borde borroso de una ampliación. Más grande de 1 m no gana nitidez.
- **Los planos de bahías del margen van planos.** Están a escalas de 1:18 000 a 1:36 000, donde el Copernicus de 30 m ya no tiene detalle, y cada uno habría que georreferenciarlo a mano.
- **Los islotes que no casan con el relieve de hoy van planos** (Tower, las Daphne y otros menores de 1 km), y la tierra que FitzRoy dibujó y hoy no existe tampoco se levanta (≈ 90 km² de 7900, casi todo orillas), y el canal de Itabaca, que la carta no dibuja, se rellena con el relieve vecino.
- La hoja es una estimación artística hecha sobre una carta histórica: **no sirve para navegar**.
