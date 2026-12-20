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
