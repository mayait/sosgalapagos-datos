# Art Galápagos · Los volcanes del oeste (`volcanes-del-oeste`)

Guiones reproducibles para la lámina vertical **«Los volcanes del oeste»** (Isla Fernandina, Isla Isabela y Canal Bolívar), con relieve moderno de Copernicus DEM GLO-30 iluminado con luz natural rasante del noroeste sobre la carta n.º 1375 del Almirantazgo británico (1953, compilada de cartas del gobierno de EE. UU. hasta 1948).

Los escaneos, las teselas DEM y los renders no se versionan (ver `.gitignore`).

## Estado y formatos

- **espera a Julián**. Falta decir qué versiones van a imprenta.

Los archivos no van a git: están en la carpeta de entregas, en `relieve-sobre-carta/volcanes-del-oeste/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `volcanes-del-oeste-calderas-norte` | A4 | JPEG, PDF, TIFF, TIFF 16 bits | 2480 × 3508 px, 300 ppp |
| `volcanes-del-oeste-calido` | A3 | JPEG, PDF, TIFF, TIFF 16 bits | 3508 × 4961 px, 300 ppp |
| `volcanes-del-oeste-violaceo` | A3 | JPEG, PDF, TIFF, TIFF 16 bits | 3508 × 4961 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Luz (acimut, elevación, disco) y exageración | `02_render_blender.py --az --el --disco --exag` |
| Tamaño de la vista | `02_render_blender.py --lado` |
| Margen para sombras | `01_alinear_dem.py`: `MARGEN` |
| Carpeta de salida y emblema | variables `ENTREGAS` y `EMBLEMA_SVG` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- la tabla de fuentes no tiene la columna «¿Permite venta?» con la atribución exacta de cada una: falta revisarla.
- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Flujo reproducible

Requisitos: Python del proyecto (`geodatos/.venv/bin/python` con `numpy`, `scipy`, `rasterio`, `Pillow`, `tifffile`), `Blender` (`/Applications/Blender.app/Contents/MacOS/Blender`), `rsvg-convert` y las teselas Copernicus GLO-30 en `geodatos/descargas/dem/`.

1. Descargar la carta n.º 1375 (1953, Wikimedia Commons, dominio público, 16 342 × 11 237 px) en `arte-mapas/volcanes-del-oeste/descargas/carta1375_1953.jpg`, y las tipografías `Jost` y `Cormorant Garamond` (SIL OFL 1.1) en `arte-mapas/volcanes-del-oeste/descargas/fuentes/`.
2. Alinear el DEM Copernicus al recorte vertical (`3100 × 4384 px`, proporción 1:√2):
   ```sh
   /usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
     geodatos/.venv/bin/python -I \
     arte-mapas/volcanes-del-oeste/01_alinear_dem.py
   ```
3. **Vistas previas (2000 px):**
   ```sh
   /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
     /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
     -P arte-mapas/volcanes-del-oeste/02_render_blender.py -- --modo vista --nombre vista --lado 2000
   nice -n 10 geodatos/.venv/bin/python -I \
     arte-mapas/volcanes-del-oeste/03_componer.py --modo vistas
   ```
4. **Másteres finales de impresión (1:1 por teselas, TIFF 16 b, TIFF 8 b, JPEG 97 4:4:4 y PDF en mm):**
   ```sh
   # Render 1:1 por teselas (1024×1024 + 64 px de solape, malla paso=1, disco 8°, 96 muestras)
   /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
     /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
     -P arte-mapas/volcanes-del-oeste/02_render_teselas.py

   # Exportación final (A3 300 ppp para violáceo y cálido; A4 300 ppp para encuadre cerrado) + recortes 100 % y 300 %
   /usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10 \
     geodatos/.venv/bin/python -I \
     arte-mapas/volcanes-del-oeste/04_final_impresion.py
   ```

## Licencias

- **Código:** Apache 2.0 · SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya `<jamaya@usfq.edu.ec>`.
- **Carta base:** Carta n.º 1375 del Almirantazgo británico (1953, de cartas EE. UU. 1942–1948), dominio público (Wikimedia Commons).
- **Relieve:** Copernicus DEM GLO-30 — © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión Europea y la ESA.
- **Tipografías:** Jost y Cormorant Garamond (SIL OFL 1.1).
