# Art Galápagos · Los volcanes del oeste (`volcanes-del-oeste`)

Guiones reproducibles para la lámina vertical **«Los volcanes del oeste»** (Isla Fernandina, Isla Isabela y Canal Bolívar), con relieve moderno de Copernicus DEM GLO-30 iluminado con luz natural rasante del noroeste sobre la carta n.º 1375 del Almirantazgo británico (1953, compilada de cartas del gobierno de EE. UU. hasta 1948).

Los escaneos, las teselas DEM y los renders no se versionan (ver `.gitignore`).

## Flujo reproducible

Requisitos: Python del proyecto (`geodatos/.venv/bin/python` con `numpy`, `scipy`, `rasterio`, `Pillow`, `tifffile`), `Blender` (`/Applications/Blender.app/Contents/MacOS/Blender`), `rsvg-convert` y las teselas Copernicus GLO-30 en `geodatos/descargas/dem/`.

1. Descargar la carta n.º 1375 (1953, Wikimedia Commons, dominio público, 16 342 × 11 237 px) en `arte-mapas/volcanes-del-oeste/descargas/carta1375_1953.jpg`, y las tipografías `Jost` y `Cormorant Garamond` (SIL OFL 1.1) en `arte-mapas/volcanes-del-oeste/descargas/fuentes/`.
2. Alinear el DEM Copernicus al recorte vertical (`3100 × 4384 px`, proporción 1:√2):
   ```sh
   /usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
     /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I \
     arte-mapas/volcanes-del-oeste/01_alinear_dem.py
   ```
3. **Vistas previas (2000 px):**
   ```sh
   /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
     /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
     -P arte-mapas/volcanes-del-oeste/02_render_blender.py -- --modo vista --nombre vista --lado 2000
   nice -n 10 /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I \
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
     /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I \
     arte-mapas/volcanes-del-oeste/04_final_impresion.py
   ```

## Licencias

- **Código:** Apache 2.0 · SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya `<jamaya@usfq.edu.ec>`.
- **Carta base:** Carta n.º 1375 del Almirantazgo británico (1953, de cartas EE. UU. 1942–1948), dominio público (Wikimedia Commons).
- **Relieve:** Copernicus DEM GLO-30 — © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión Europea y la ESA.
- **Tipografías:** Jost y Cormorant Garamond (SIL OFL 1.1).
