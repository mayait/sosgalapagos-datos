# Art Galápagos · Los volcanes del oeste (`volcanes-del-oeste`)

Guiones reproducibles para la lámina vertical **«Los volcanes del oeste»** (Isla Fernandina, Isla Isabela y Canal Bolívar), con relieve moderno de Copernicus DEM GLO-30 iluminado con luz rasante del noroeste sobre la carta n.º 1375 del Almirantazgo británico (1953, compilada de cartas del gobierno de EE. UU. hasta 1948).

Los escaneos, las teselas DEM y los renders no se versionan (ver `.gitignore`).

## Flujo reproducible

Requisitos: Python del proyecto (`geodatos/.venv/bin/python` con `numpy`, `scipy`, `rasterio`, `Pillow`), `Blender` (`/Applications/Blender.app/Contents/MacOS/Blender`), `rsvg-convert` y las teselas Copernicus GLO-30 en `geodatos/descargas/dem/`.

1. Descargar la carta n.º 1375 (1953, Wikimedia Commons, dominio público, 16 342 × 11 237 px) en `arte-mapas/volcanes-del-oeste/descargas/carta1375_1953.jpg`, y las tipografías `Jost` y `Cormorant Garamond` (SIL OFL 1.1) en `arte-mapas/volcanes-del-oeste/descargas/fuentes/`.
2. Alinear el DEM Copernicus al recorte vertical (`3100 × 4384 px`, proporción 1:√2):
   ```sh
   /usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
     /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I \
     arte-mapas/volcanes-del-oeste/01_alinear_dem.py
   ```
3. Renderizar los pases lineales de luz (sol rasante 310° / 18° y cielo difuso) en Blender Cycles detrás del candado común (4 hilos):
   ```sh
   /usr/bin/lockf -k /tmp/art-galapagos-blender.lock nice -n 10 \
     /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 4 \
     -P arte-mapas/volcanes-del-oeste/02_render_blender.py -- --modo vista --nombre vista --lado 2000
   ```
   Para los tres recortes al 100 % nativo (`1500 × 1000 px`, `paso=1`):
   ```sh
   for spec in "rec_tinta:730,1280,2230,2280" "rec_relieve:900,480,2400,1480" "rec_texto:1320,1980,2820,2980"; do
     nom=${spec%%:*}; caja=${spec#*:}
     /usr/bin/lockf -k /tmp/art-galapagos-blender.lock nice -n 10 \
       /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 4 \
       -P arte-mapas/volcanes-del-oeste/02_render_blender.py -- --modo recorte --nombre "$nom" --caja "$caja" --paso 1
   done
   ```
4. Componer las vistas de 2000 px (tratamientos violáceo y cálido, más encuadre cerrado) y los recortes al 100 %:
   ```sh
   nice -n 10 /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I \
     arte-mapas/volcanes-del-oeste/03_componer.py --modo todo
   ```

## Licencias

- **Código:** Apache 2.0 · SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya `<jamaya@usfq.edu.ec>`.
- **Carta base:** Carta n.º 1375 del Almirantazgo británico (1953, de cartas EE. UU. 1942–1948), dominio público (Wikimedia Commons).
- **Relieve:** Copernicus DEM GLO-30 — © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión Europea y la ESA.
- **Tipografías:** Jost y Cormorant Garamond (SIL OFL 1.1).
