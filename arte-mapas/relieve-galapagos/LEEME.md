# Relieve de Galápagos: carta batimétrica y relieve esculpido

Dos láminas de **Art Galápagos** para imprimir y colgar, hechas con el mismo terreno real (tierra y fondo
marino en una sola superficie) y renderizadas en Blender (Cycles). **Estado: terminadas** las dos (20-dic-2026).

| Pieza | Guion | Qué es |
|---|---|---|
| Carta altimétrica y batimétrica | `batimetrico.py` + `batimetrico_blender.py` | Carta de estilo antiguo a 1 : 800 000: relieve con luz rasante, tintas de altitud y de profundidad, papel envejecido y, en vectores, marco graduado, retícula, toponimia y cartela |
| Relieve esculpido | `esculpido.py` + `esculpido_blender.py` | El archipiélago como una placa modelada en pasta y pintada a mano, sobre fondo transparente y con su sombra |

Son piezas decorativas: **no sirven para navegar ni son datos oficiales**. No llevan marcas de instituciones;
solo el sello «Art Galápagos». `terreno.py` baja los datos y arma la rejilla para las dos.

## Versiones

- **Carta, ronda 3 (aprobada).** Islas con relieve propio (×12) y fondo marino ×5, tierra en ocres y pardos, cartela
  en la esquina suroeste y emblema de Art Galápagos en el pie. Es la única versión que se entrega.
- **Esculpido, ronda 3 (aprobada).** Encuadre en las islas centrales (Darwin y Wolf quedan fuera), tierra ×9,5,
  fondo ×4,6 tallado en terrazas de 200 m, calderas aclaradas, sello hundido en la esquina suroeste. De ella salen
  también los STL (más abajo).
- Las rondas 1 y 2 de cada pieza fueron borradores: quedan solo como imágenes en `avances/` de la entrega.

## Formatos

Nada de esto se versiona: está en las carpetas de entregas `batimetrico-vintage/` y `relieve-esculpido/`.
Todos los TIFF van sin pérdida y los JPEG a calidad 97 sin submuestreo, con perfil sRGB y la resolución escrita.

**Carta** (`carta-batimetrica-galapagos_…`). La línea y el texto son vectores en los PDF.

| Tamaño | ppp reales del relieve | TIFF | JPEG | PDF | Nota |
|---|---|---|---|---|---|
| A1, 594 × 841 mm | 300 | `_A1_300ppp.tif` y `_A1_300ppp_16bits.tif` | `_A1_300ppp.jpg` | `_A1.pdf` | **Recomendado.** Escala exacta 1 : 800 000 |
| 600 × 800 mm | 300 | `_600x800mm_300ppp.tif` y `…_16bits.tif` | `_600x800mm_300ppp.jpg` | `_600x800mm.pdf` | El tamaño del encargo; también en PNG |
| A0, 841 × 1189 mm | 212 | `_A0_300ppp.tif` | `_A0_300ppp.jpg` | `_A0.pdf` | La página A1 ampliada ×1,416: escala 1 : 565 000 |
| A2 y A3 | — | — | — | — | No se entregan: el texto menor (6,4 pt) bajaría a 4,5 y 3,2 pt |

El relieve no da para más de 300 ppp a 1 : 800 000: un píxel son 68 m y el fondo marino de GMRT tiene 61 m.
Por eso el A0 se amplía (Lanczos) en vez de renderizarse más grande; el texto y la costa se redibujan en vectores.
El máster de 16 bits está en los tamaños en que cada píxel es dato.

**Esculpido** (`galapagos-relieve-esculpido_…`). El render es de 8268 px (700 mm a 300 ppp).

| Tamaño | ppp reales del render | TIFF | JPEG | PDF | Nota |
|---|---|---|---|---|---|
| 700 × 700 mm | 300 | `_700x700mm_300ppp.tif` (con transparencia) y `…_16bits.tif` | `_700x700mm_300ppp.jpg` (sobre blanco) | `_700x700mm.pdf` (con transparencia) | El lienzo del encargo; también en PNG transparente |
| A1 vertical | 354 → 300 | `_A1_300ppp.tif` | `_A1_300ppp.jpg` | `_A1.pdf` | **Recomendado**: el mayor en que todo píxel es de render |
| A0 vertical | 250 | `_A0_300ppp.tif` | `_A0_300ppp.jpg` | `_A0.pdf` | Ampliado ×1,2 |
| A2 y A3 vertical | 300 | `_A2_300ppp.tif`, `_A3_300ppp.tif` | `.jpg` | `.pdf` | Reducidos |

En la serie A la placa va centrada sobre blanco, sin recortar ni deformar (la pieza es cuadrada). La vista en tres
cuartos (`…-tres-cuartos.png`, 4134 × 2976 px) acompaña a la pieza; no es un formato de impresión.

## La pieza como objeto: STL para yeso

`esculpido_stl.py` saca del relieve esculpido (ronda 3, aprobada) los STL de 200, 300 y 400 mm, este en cuatro losetas:
positivo, molde y versión ligera, más la malla exacta del render y la guía de color. Estado: terminada.

| Versión | Tamaño | STL | Yeso |
|---|---|---|---|
| Para impresora de 220 mm (recomendada para empezar) | 200 × 170 × 25 mm | positivo, molde, ligero | 351 ml |
| Mediana | 300 × 256 × 38 mm | positivo, molde, ligero | 1,13 l |
| Grande, en cuatro losetas | 400 × 341 × 49 mm | positivo y ligero enteros; positivo, molde y tabique de cada loseta | 2,59 l |
| Malla exacta del render | 400 mm, ampliable | exacta | — |
| A color, hueca por debajo | 200 y 300 mm | 3MF con textura, y OBJ + MTL + JPEG en un ZIP | 140 y 372 ml de material |

Las imágenes (`vista-yeso`, `vista-yeso_cenital`, `guia-de-color`) van en JPEG y TIFF, a más de 6000 px de ancho. Nada
de esto se versiona: está en la carpeta de entregas `relieve-stl/7-archipielago-esculpido/`, con su LEEME para el taller.

```sh
uv pip install --python .venv/bin/python numba tifffile manifold3d contourpy scikit-image
export RELIEVE_STL=…/relieve-stl      # solo si la carpeta no está en esta rama (pull request 181)
.venv/bin/python -I esculpido_stl.py SALIDA exacta 200 300 400   # unos 3 min y 4 GB; relee y comprueba cada STL
blender -b --factory-startup -P esculpido_yeso_blender.py -- '{"stl": "…_400mm_positivo.stl", "vista": "perspectiva", "px": 6400, "salida": "foto.npy"}'
.venv/bin/python -I $RELIEVE_STL/revelar.py foto.npy SALIDA/vista-yeso          # TIFF de 16 bits y JPEG
.venv/bin/python -I esculpido_stl.py SALIDA guia                 # la pieza pintada, desde arriba (unos 8 GB)
.venv/bin/python -I esculpido_stl.py SALIDA/a-color color200 color300           # para impresión 3D a color (unos 4 GB)
```

Lo que se suele cambiar está al principio de `esculpido_stl.py`: `TAM` (tamaños, grosor mínimo y sello), `CORTE_*`
(por dónde se parte la de 400 mm) y `LABIO`. La luz de las fotos está en `esculpido_yeso_blender.py` (`sol_altura`,
`sol_tamano`). La exageración y las terrazas son las de `esculpido.py`; si cambian, deja de ser la ronda 3.

Decisiones de Julián (20-dic-2026): quiere esta pieza en yeso, la misma del render, y también a color para mandarla a imprimir en 3D; le gustan las calderas.

## Cómo se rehacen

```sh
cd arte-mapas/relieve-galapagos
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -I terreno.py descargar          # ≈ 40 min: GMRT arma cada tesela al vuelo (≈ 1 por minuto)
.venv/bin/python -I batimetrico.py --ppp 100      # borrador, 1 min
.venv/bin/python -I batimetrico.py --ppp 300 --muestras 160 --final --emblema EMBLEMA.svg --salida ENTREGA
.venv/bin/python -I batimetrico.py --ppp 300 --muestras 160 --final --pagina A --emblema EMBLEMA.svg --salida ENTREGA
.venv/bin/python -I esculpido.py --px 1800        # borrador, 1 min
.venv/bin/python -I esculpido.py --px 8268 --muestras 160 --malla 3200 --final --salida ENTREGA
.venv/bin/python -I esculpido.py --px 8268 --final --solo formatos --salida ENTREGA   # solo los archivos, sin Blender
```

- **Qué descarga** (`geodatos/descargas/arte/`, fuera de git, ≈ 1 GB): teselas de GMRT y su máscara de multihaz,
  Copernicus GLO-30, la costa de OpenStreetMap y la tipografía Old Standard TT.
- **Cuánto tarda** (Mac de 8 núcleos y 16 GB, GPU Metal): la carta a 300 ppp, 14 min la primera vez (dos pases de
  Blender, que se guardan en `trabajo/`) y 1 min cada recomposición; la página A (A1 y A0), 2 min. El esculpido,
  33 min entre la cenital y la vista en tres cuartos. Con otros trabajos en la cola del candado, lo que toque esperar.
- **Memoria:** los finales pasan de 4 GB: van detrás de `/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock`.
  Blender hace cola solo en `/tmp/art-galapagos-blender.lock` (lo pone `terreno.blender`).
- Hace falta Blender (`brew install --cask blender`). `EMBLEMA.svg` es el emblema de Art Galápagos (un solo trazado);
  sin él, el pie lleva solo el texto. Sin `--salida`, todo va a `salida/`, que no se versiona.

## Dónde se cambia lo habitual

| Qué | Archivo | Variable |
|---|---|---|
| Página, ventana del mapa y escala de la carta | `batimetrico.py` | `PAG_W`, `PAG_H`, `VX0…VH`, `ESCALA`, `pagina_a1()` |
| Encuadre de la carta | `batimetrico.py` | `LON_C`, `LAT_C` |
| Exageración y luz de la carta | `batimetrico.py` | `EXAG`, `EXAG_TIERRA`, `SOL_AZ`, `SOL_ALT`; curvas en `sombrear()` |
| Tintas, papel y color del texto | `batimetrico.py` | `TIERRA`, `MAR`, `PAPEL`, `TINTA`; grano en `papel()` |
| Nombres, cotas y estilos de letra | `batimetrico.py` | `NOMBRES`; estilos en `hacer_pdf()` |
| Título, cartela y pie | `batimetrico.py` | `CARTELA` y el bloque «cartela» de `hacer_pdf()` |
| Tamaño y encuadre del esculpido | `esculpido.py` | `LIENZO_MM`, `PLACA_MM`, `LON_C`, `LAT_C`, `ANCHO_GRADOS`, `PROP` |
| Exageración, losa y terrazas | `esculpido.py` | `EX_TIERRA`, `EX_MAR`, `LOSA_KM`, `PASO_TERRAZA` |
| Colores de la pintura y sello | `esculpido.py` | las rampas y el sello dentro de `esculpir()` |
| Luces, cámara y brillo del esculpido | `esculpido_blender.py` | las dos luces de área, la cámara y el material |
| Suavizado del fondo marino | `terreno.py` | `rejilla(suave_fondo_m, suave_multihaz_m)` |

## Fuentes y licencias

| Dato | Fuente | Licencia | ¿Permite venta? | Atribución exacta |
|---|---|---|---|---|
| Relieve de tierra, 30 m | Copernicus DEM GLO-30 | Licencia de Copernicus DEM (uso libre, también comercial) | Sí | «Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved» |
| Fondo marino, ≈ 61 m | GMRT Synthesis: multihaz donde lo hay y GEBCO de fondo | CC BY 4.0 | Sí | «Global Multi-Resolution Topography (GMRT) Synthesis, Ryan et al. (2009), doi:10.1029/2008GC002332, CC BY 4.0» |
| Costa | OpenStreetMap, `natural=coastline` | ODbL 1.0 | Sí (la lámina es una obra producida) | «© OpenStreetMap contributors» |
| Tipografía | Old Standard TT (Alexey Kryukov) | SIL OFL 1.1 | Sí | No la exige en la lámina |
| Emblema | Art Galápagos (de la carta náutica de la colección) | Propio | Sí | — |

La carta lleva el crédito corto en el pie («Relieve: Copernicus GLO-30 (ESA) · Fondo marino: GMRT Synthesis,
CC BY 4.0 · Costa: © OpenStreetMap, ODbL»). El esculpido no lleva texto: **al venderlo, la atribución de la tabla va
en el reverso o en la ficha de la obra.**

El fondo marino se suaviza según el dato: ≈ 220 m donde hay multihaz (máscara `topo-mask` de GMRT) y ≈ 450 m donde
solo hay la rejilla de fondo, para que no se vean píxeles ni terrazas. No se añade detalle que el dato no tenga. En
la pieza esculpida las terrazas, los grumos y las pinceladas son la huella de la herramienta, a propósito: no son
batimetría. Las cotas rotuladas son las publicadas de cada volcán; el triángulo va en el punto más alto del modelo,
cuya altura puede diferir (el guion imprime las dos al componer).

## Decisiones de Julián

- **19-dic-2026.** Encargo: las dos piezas con el mismo terreno, sin nada de SOS Galápagos, USFQ ni instituciones
  reales, y con el sello «Art Galápagos».
- **19-dic-2026.** Formatos de la colección: serie A al mayor tamaño que la fuente sostenga, en TIFF y JPEG de muy
  alta calidad, y son para vender como arte (toda fuente debe permitir uso comercial).
- **20-dic-2026.** Aprueba la ronda 3 de las dos piezas y los renders a tamaño de impresión.
- **20-dic-2026.** Quiere el relieve esculpido también como objeto de yeso (sección anterior).
