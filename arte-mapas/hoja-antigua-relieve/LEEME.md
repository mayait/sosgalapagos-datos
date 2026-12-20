# Hoja antigua con relieve

Una carta náutica antigua de Galápagos, de dominio público, con las islas levantadas del papel: la carta hace de piel y el relieve de hoy le pone la luz. Los rótulos, el mar y los márgenes quedan planos y nítidos.

La pieza principal es la **carta de FitzRoy (1841)**, en láminas A0, A1 y A2 y un máster de 1000 × 1333 mm, todas a 300 ppp y cada una en TIFF, JPEG y PDF. **El tamaño recomendado es el A1.** También queda el flujo de la edición de 1953, a 600 × 800 mm.

## Estado y formatos

- **terminada**. Aprobada por Julián; A1 principal.

Los archivos no van a git: están en la carpeta de entregas, en `hoja-antigua-relieve/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `fitzroy-1841-relieve` | A0 | JPEG, PDF, TIFF | 1415 × 2000 px, 43 ppp; 9933 × 14043 px, 300 ppp |
| `fitzroy-1841-relieve` | A1 | JPEG, PDF, TIFF | 1413 × 2000 px, 60 ppp; 7016 × 9933 px, 300 ppp |
| `fitzroy-1841-relieve` | A2 | JPEG, PDF, TIFF | 1414 × 2000 px, 86 ppp; 4961 × 7016 px, 300 ppp |
| `fitzroy-1841-relieve` | 1000x1333mm | JPEG, PDF, TIFF, TIFF 16 bits | 11811 × 15748 px, 300 ppp; 1500 × 2000 px, 38 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Tinta de la carta (color y opacidad) | `00_reconstruir_tinta.py`: `TINTA`, `OPACIDAD` |
| Escaneo de origen | variable `HOJA_ESCANEO` o `--escaneo` |
| Ancho de la carta (tamaño de impresión) | `00_reconstruir_tinta.py --ancho` (9277 px = A0) |
| Luz y exageración del relieve | parámetros JSON de `02_relieve_blender.py` (`exag`, `sol_altura`, `escala`, `paso`) |
| Cajas de las zonas y títulos | `fitzroy_1841.json` |
| Emblema | variable `EMBLEMA_SVG` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Fuentes y licencias

| Qué | Fuente | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|---|
| Carta n.º 1375 del Almirantazgo, «Galapagos Islands», levantada por el capitán Robert FitzRoy y los oficiales del H.M.S. Beagle (1836), edición de 1841 | Escaneo de Royal Museums Greenwich (F0279) en [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Pacific_Ocean_-_Galapagos_Islands_surveyed_by_Captn._Robt._Fitz_Roy_R.N._and_the_officers_of_H.M.S._Beagle_1836._RMG_F0279,_Published_1841.tiff), TIFF de 5793 × 7828 px | Dominio público (derechos de la Corona vencidos) | Sí | No la exige; el pie nombra la carta y el escaneo |
| La misma carta, edición de 1953, «Archipiélago de Colón (Galapagos Islands)» | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Archipelago_de_Colon_(Galapagos),_Published_1953.jpg), 16 342 × 11 237 px | Dominio público (derechos de la Corona vencidos) | Sí | No la exige |
| Relieve | Copernicus DEM GLO-30 (ESA) | Libre, con atribución | Sí | «Copernicus DEM GLO-30 (ESA)», en el pie |
| Tipografía del pie | Cormorant Garamond | SIL Open Font License | Sí | No la exige en la lámina |

**¿Hay un escaneo mejor de la carta de FitzRoy?** No se encontró ninguno libre con más píxeles (búsqueda del 19 y 20-dic-2026):

- Sin resultado: Wikimedia Commons, Internet Archive, David Rumsey, Harvard, Princeton, John Carter Brown, la American Geographical Society Library, Europeana y Trove (que solo lista un atlas sin digitalizar en la State Library of New South Wales).
- Sin poder consultarlos (bloquean las consultas automáticas; hay que mirarlos con un navegador): Stanford, Biblioteca del Congreso, National Library of Australia, National Library of Scotland, Cambridge, Leventhal Map Center, Gallica, Biblioteca Nacional de España, HathiTrust y Yale.
- De pago: Royal Museums Greenwich hace una digitalización nueva por £60 más una licencia para láminas en venta que no publica y hay que pedir por correo. Su archivo «grande» actual es este mismo de 5793 px. Gallica cobra la reutilización comercial.

El TIFF del museo trae artefactos de compresión JPEG en la propia imagen: tiene el mismo detalle que el JPG de Commons. Con 5793 px de ancho, en un A0 salen 187 ppp reales; por eso la tinta se reconstruye (paso 0).

**Si aparece un escaneo mejor**, los pasos 0, 1 y 6 lo toman con la variable `HOJA_ESCANEO` (el paso 0 también con `--escaneo`). Hay que rehacer el ajuste (paso 1) y volver a medir las cajas de `fitzroy_1841.json`, que están en píxeles del escaneo actual.

Los escaneos, el relieve y los renders pesan mucho y viven en `geodatos/descargas/hoja-antigua/`, fuera de git.

## Cómo se hace

1. **`00_reconstruir_tinta.py` (solo FitzRoy).** Separa el papel de la tinta. El papel es el color del papel limpio más cercano; en un achurado apretado los huecos no llegan a blanco y ese gris no se toma por papel (si se toma, la carta se cierra en negro y las cotas no se leen). La tinta se amplía con un spline al doble de la resolución final y se le sube el contraste local con una curva suave entre el hueco y el trazo vecinos. **No hay umbral duro:** el borde conserva sus grises y el trazo queda del ancho que tiene en el escaneo. Lo que no llega a trazo (suciedad, velo) no se afila. No se reconoce ni se redibuja ninguna letra, sonda o línea, y no se usa ningún generador de imágenes. Al papel se le añade un grano fino con semilla fija. Se quita lo que no es de la carta: el sello rojo de la biblioteca, la signatura a lápiz y una mancha de suciedad en la zona en blanco de la cumbre de Santa Cruz (cajas en `fitzroy_1841.json`). Hay una piel por tamaño (`piel_<ancho>.npy`), para no reescalar la tinta ya hecha.
2. **`01_ajuste_1841.py` / `01_ajuste_1953.py`.** Localiza la retícula de la carta y lleva el Copernicus a los píxeles del escaneo. La carta no se deforma nunca; se deforma el relieve. En la de FitzRoy cada isla se estira hasta la costa dibujada con una placa delgada (residuo de costa ≤ 0,1 km). Los rótulos y las sondas no se levantan: el mar se «inunda» por el papel en blanco para despegarlos de la costa, y un islote solo casa con un islote (si no casa, se queda plano). La de FitzRoy saca además las alturas en una rejilla de 25 m (`alturas2.npz`), que es toda la resolución del Copernicus.
3. **`02_relieve_blender.py`.** Blender Cycles, sin interfaz. Arcilla blanca, cámara cenital ortográfica y dos pases: solo sol y solo cielo. Receta del banco de relieve: exageración 6, «resolution bumping» al 50 % (σ = 1,2 km), sol desde el noroeste (acimut 315°) a 15° de altura. Para la carta de FitzRoy las alturas se alisan antes 130 m y el disco del sol mide 10°: con el sol tan bajo, la rugosidad fina del Copernicus (lava, copas de árboles) arrojaba sombritas sueltas y la luz quedaba a parches. La luz se renderiza a la mitad de la resolución de impresión (no tiene detalle más fino) por teselas de 1024 px con margen; cada una se guarda al terminar y el trabajo se puede retomar.
4. **`03_componer.py`** (600 × 800 mm) y **`04_fitzroy_grande.py`** (máster y serie A). Mezclan 55 % sol + 45 % cielo, dan la curva de tono por percentiles y multiplican la carta por la luz, en luz lineal. La sombra no va a negro: va a un sepia rojizo. En la de FitzRoy la luz se amplía con un spline cúbico y se le rellenan las sombras sueltas de pocos píxeles. **La tinta del original se tiene que leer siempre:** sobre el mar la sombra arrojada va al 60 %; donde el achurado ya oscurece el papel, la sombra se frena; y bajo los rótulos y cotas escritos sobre la tierra casi desaparece. Montan la hoja sobre un fondo claro con su sombra, el emblema de Art Galápagos y el crédito.
5. **`06_comprobar_tinta.py`.** Compara la lámina A0 terminada con el escaneo en toda la hoja: mide cuánto contraste local conserva y saca los peores sitios lado a lado, para mirarlos.
6. **`05_propuesta_cuadros.py`.** Boceto de la carta repartida en varios cuadros. Solo es una vista de pared; para la carta de FitzRoy se eligió una sola lámina.

## Tamaños

La carta nunca se recorta ni se deforma: va centrada, con el sobrante repartido entre el margen de arriba y el pie.

| Tamaño | Lámina (mm) | Ancho de la carta | ppp del archivo | ppp reales del escaneo | Archivos (`fitzroy-1841-relieve_…`) | Recomendación |
|---|---|---|---|---|---|---|
| A1 | 594 × 841 | 555 mm | 300 | 265 | `A1_300ppp.tif`, `A1_300ppp.jpg`, `A1.pdf` | **El recomendado.** Se ve como un grabado nítido también de cerca |
| A2 | 420 × 594 | 392 mm | 300 | 375 | `A2_300ppp.tif`, `A2_300ppp.jpg`, `A2.pdf` | Nítido; las abreviaturas más pequeñas piden lupa |
| A0 | 841 × 1189 | 785 mm | 300 | 187 | `A0_300ppp.tif`, `A0_300ppp.jpg`, `A0.pdf` | Se ve limpio a distancia de pared y **suave de cerca**: no llega a parecer un grabado a un palmo |
| Máster | 1000 × 1333 | 920 mm | 300 | 160 | `1000x1333mm_300ppp.tif`, `…_300ppp_16bits.tif`, `…_300ppp.jpg`, `1000x1333mm.pdf` | Solo para pared grande, vista a más de 1 m; de cerca es más suave que el A0 |
| A3 | 297 × 420 | 277 mm | — | — | no se entrega | Las sondas medirían unos 2 pt de alto (0,7 mm): no llegan a los 5 pt |

- Los «ppp reales» son los píxeles del escaneo (5793 de ancho) repartidos en el ancho de la carta. Por debajo de 300, la tinta reconstruida da el borde limpio, pero no añade detalle.
- **TIFF:** sin pérdida, RGB de 8 bits, Deflate, perfil sRGB incrustado y 300 ppp escritos. El máster sale además en 16 bits por canal (la luz del relieve se calcula con decimales).
- **JPEG:** calidad 97, sin submuestreo de color (4:4:4), línea base, perfil sRGB y 300 ppp. Sale de los mismos píxeles que el TIFF de su tamaño.
- **PDF:** una página del tamaño exacto en milímetros que solo envuelve ese JPEG, sin recomprimirlo. Va en RGB con perfil; la imprenta convierte con el suyo.
- El A0 y el máster tienen cada uno su piel a tamaño exacto; A1 y A2 se reducen desde el A0. El crédito del pie nunca baja de 5 pt.

```sh
P=geodatos/.venv/bin/python
C="nice -n 10 /usr/bin/lockf -k /tmp/art-galapagos-blender.lock"      # un trabajo pesado a la vez
B="$C /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup"

$C $P -I arte-mapas/hoja-antigua-relieve/00_reconstruir_tinta.py --ancho 9277      # piel del A0
$C $P -I arte-mapas/hoja-antigua-relieve/00_reconstruir_tinta.py --ancho 10867     # piel del máster
DEM_DIR=geodatos/descargas/dem $P -I arte-mapas/hoja-antigua-relieve/01_ajuste_1841.py
# luz en pequeño (da el papel plano y los percentiles) y luz por teselas a la mitad del tamaño de impresión
$B -P arte-mapas/hoja-antigua-relieve/02_relieve_blender.py -- '{"pieza":"1841","escala":0.3,"paso":2,"exag":6,"sol_altura":15}'
$B -P arte-mapas/hoja-antigua-relieve/02_relieve_blender.py -- \
  '{"pieza":"1841","escala":0.937856033143449,"paso":2,"factor":2,"exag":6,"sol_altura":15,"sol_tamano":10,"suaviza_m":130,"muestras":160,"tesela":1024,"margen":32,"carpeta":"teselas_c"}'
EMBLEMA_SVG=ruta/al/emblema.svg $C $P -I arte-mapas/hoja-antigua-relieve/04_fitzroy_grande.py --teselas teselas_c --salida DIR
$P -I arte-mapas/hoja-antigua-relieve/06_comprobar_tinta.py DIR/fitzroy-1841-relieve_A0_300ppp.tif DIR/comprobacion
```

En una Mac de 16 GB compartida: un solo trabajo pesado a la vez (`lockf`), Blender con 4 hilos y en CPU (la GPU se queda sin memoria).

## Límites que conviene saber

- **El detalle es el del escaneo.** La reconstrucción limpia el borde del trazo, pero no añade información. En el achurado más claro el trazo se parte en puntos, como en el escaneo: no se engorda para taparlo. Por eso el A0 es suave de cerca y el A1 es el recomendado.
- **Los planos de bahías del margen van planos.** Están a escalas de 1:18 000 a 1:36 000, donde el Copernicus de 30 m ya no tiene detalle, y cada uno habría que georreferenciarlo a mano.
- **Los islotes que no casan con el relieve de hoy van planos** (Tower, las Daphne y otros menores de 1 km), y la tierra que FitzRoy dibujó y hoy no existe tampoco se levanta (≈ 90 km² de 7900, casi todo orillas), y el canal de Itabaca, que la carta no dibuja, se rellena con el relieve vecino.
- La hoja es una estimación artística hecha sobre una carta histórica: **no sirve para navegar**.
