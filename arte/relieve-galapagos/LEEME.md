# Relieve de Galápagos: dos piezas de arte con el terreno real

Dos láminas de **Art Galápagos** para imprimir y colgar, hechas con el mismo terreno 3D
(tierra y fondo marino en una sola superficie) y renderizadas en Blender (Cycles):

| Pieza | Guion | Medida | Qué es |
|---|---|---|---|
| Carta altimétrica y batimétrica | `batimetrico.py` (+ `batimetrico_blender.py`) | 600 × 800 mm, 1 : 800 000 | Carta de estilo antiguo: relieve con luz rasante, tintas de altitud y profundidad, papel envejecido, marco graduado y cartela en vectores |
| Relieve esculpido | `esculpido.py` (+ `esculpido_blender.py`) | 700 × 700 mm | El archipiélago como una placa modelada en pasta y pintada a mano, con fondo transparente |

Son piezas decorativas: **no sirven para navegar ni son datos oficiales**. No llevan marcas de
instituciones; solo el sello «Art Galápagos».

## Datos (abiertos)

`terreno.py` los baja a `geodatos/descargas/arte/` (no va a git) y arma la rejilla en Mercator:

| Dato | Fuente | Licencia |
|---|---|---|
| Relieve de tierra, 30 m | Copernicus DEM GLO-30 (ESA) | Licencia abierta de Copernicus DEM (uso libre con atribución) |
| Fondo marino, ≈ 61 m | GMRT Synthesis (Ryan et al., 2009): multihaz donde lo hay y GEBCO de fondo | CC BY 4.0 |
| Costa | OpenStreetMap, `natural=coastline` | ODbL |
| Tipografía | Old Standard TT | SIL OFL 1.1 |

El fondo marino se suaviza según el dato: ≈ 220 m donde hay multihaz (máscara `topo-mask` de GMRT)
y ≈ 450 m donde solo hay la rejilla de fondo, para que no se vean píxeles ni terrazas. No se añade
detalle que el dato no tenga. En la pieza esculpida las terrazas, los grumos y las pinceladas son
la huella de la herramienta, a propósito: no son batimetría.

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

## Cómo se rehace

```sh
cd arte/relieve-galapagos
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -I terreno.py descargar          # GMRT tarda: su servidor arma cada tesela al vuelo
.venv/bin/python -I batimetrico.py --ppp 100      # borrador
.venv/bin/python -I batimetrico.py --ppp 300 --final
.venv/bin/python -I esculpido.py --px 1600        # borrador
.venv/bin/python -I esculpido.py --px 8268 --final
```

Hace falta Blender (`brew install --cask blender`) en el `PATH`. Lo que sale va a `salida/`,
que no se versiona.
