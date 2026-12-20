# Art Galápagos · Serie de islas en hojas (`serie-de-islas-en-hojas`)

Colección de cuadrángulos topográfico-hidrográficos de Galápagos con relieve tridimensional calculado en Blender Cycles, inspirada en los cuadrángulos del USGS de Scott Reinhard y pensada para colgarse por separado, en cuadrícula de 2 × 2, en fila o junto al póster del archipiélago completo. **Estado: terminada** (entregada en TIFF 8/16 bits, JPEG q=96 4:4:4 y PDF sin recomprimir con perfil sRGB, revisada al 100 % y 300 % con hoja de contacto).

Son piezas decorativas: no sirven para navegar ni son datos oficiales (aviso impreso en el pie de cada lámina).

## Versiones

- **Serie A — Planos hidrográficos de 1953 (escaneo histórico real, A3):** cuatro planos reales a escala natural 1 : 36 000 de la mitad derecha de *Admiralty Chart No. 1375* (1953, dominio público), con relieve Cycles sobre Copernicus DEM GLO-30 y marginalia editorial en inglés:
  - `serieA-01-academy-bay` (Santa Cruz · Academy Bay, 310,9 ppp nativos de escaneo en A3)
  - `serieA-02-stephens-bay` (San Cristóbal · Stephens Bay & Kicker Rock, 360,6 ppp nativos en A3)
  - `serieA-03-villamil` (Isabela · Villamil, 343,6 ppp nativos en A3)
  - `serieA-04-elizabeth-bay` (Isabela · Elizabeth Bay, 327,9 ppp nativos en A3)
- **Serie C — Suite de 5 pósters en inglés (dibujo contemporáneo en estilo de época, no es escaneo histórico, A0 y A2):** cuatro cuadrángulos completos con encuadre abierto (~22 % más de mar alrededor) —Santa Cruz, San Cristóbal, Floreana y Santiago— acompañados del póster del **Archipiélago completo** (`Galapagos Archipelago`), todos con relieve Cycles y toque de tinta litográfica (`tinta_litografica.py`) en las tres paletas elegidas por Julián:
  - **Botanical Sage & Sea-Glass** (`serieC-botanical-01..05`): paleta clásica verde salvia, ocre y celeste pálido (A0 las 5 hojas + A2 las 4 islas para colgar A0 Archipiélago + 2 × 2 A2 a la misma altura).
  - **Volcanic Terracotta & Slate Blue** (`serieC-terracotta-01..05`): tierras volcánicas terracota/siena sobre mar azul pizarra apagado (A0 las 5 hojas).
  - **Archival Sepia & Ivory Lithograph** (`serieC-sepia-01..05`): grabado monocromo cálido en sepia/nogal sobre papel marfil (A0 las 5 hojas).
- **Alternativa de trazo limpio** (`serieC-botanical-limpio-01-santa-cruz`): Santa Cruz en A0 sin el suavizado de tinta litográfica, conservando además intactos los avances previos de la v1 híbrida y las comparativas de Puerto Ayora en `avances/`.
- **Hoja de contacto general:** `avances/hoja-de-contacto.png` (todas las láminas de Serie A y Serie C juntas).

## Tabla de formatos

Píxeles y ppp reales medidos con `arte-mapas/inventario/inventario.py` sobre los archivos entregados en `$ENTREGAS/relieve-sobre-carta/serie-de-islas-en-hojas/`:

| Versión | Tamaño | Píxeles y ppp reales | TIFF 8 bits | TIFF 16 bits | JPEG (q=96, 4:4:4) | PDF (mm exactos) | Recomendación |
|---|---|---|---|---|---|---|---|
| `serieA-01-academy-bay` | A3 | 3508×4961 px · 300 ppp (311 ppp nativos) | Sí | Sí | Sí | Sí | **Recomendado A3** (máximo real del escaneo ≥250 ppp) |
| `serieA-02-stephens-bay` | A3 | 3508×4961 px · 300 ppp (361 ppp nativos) | Sí | Sí | Sí | Sí | **Recomendado A3** (hoja insignia Serie A) |
| `serieA-03-villamil` | A3 | 3508×4961 px · 300 ppp (344 ppp nativos) | Sí | Sí | Sí | Sí | **Recomendado A3** |
| `serieA-04-elizabeth-bay` | A3 | 3508×4961 px · 300 ppp (328 ppp nativos) | Sí | Sí | Sí | Sí | **Recomendado A3** |
| `serieC-botanical-01..04` (4 islas) | A0 | 6620×9362 px · 200 ppp | Sí | Sí | Sí | Sí | **Recomendado A0** (lámina principal o fila de 5) |
| `serieC-botanical-01..04` (4 islas) | A2 | 4961×7016 px · 300 ppp | Sí | — | Sí | Sí | **Recomendado A2** para colgar en 2 × 2 junto a Archipiélago A0 |
| `serieC-botanical-05-archipelago` | A0 | 6620×9362 px · 200 ppp | Sí | Sí | Sí | Sí | **Recomendado A0** (pieza central 1 + 4 o fila de 5) |
| `serieC-botanical-limpio-01-santa-cruz` | A0 | 6620×9362 px · 200 ppp | Sí | Sí | Sí | Sí | Alternativa de trazo vectorial nítido |
| `serieC-terracotta-01..05` (5 hojas) | A0 | 6620×9362 px · 200 ppp | Sí | Sí | Sí | Sí | **Recomendado A0** (edición alternativa cálida) |
| `serieC-sepia-01..05` (5 hojas) | A0 | 6620×9362 px · 200 ppp | Sí | Sí | Sí | Sí | **Recomendado A0** (edición monocroma de archivo) |

*Nota sobre resolución de Serie C en A0:* el máster A0 va a 200 ppp (`6620 × 9362 px`, el piso de `FORMATOS.md`) porque Copernicus DEM GLO-30 aporta ~30 m/px reales (~2000 celdas en el ancho de cada isla) y la memoria del Mac compartido (16 GB) requiere un límite seguro; la tinta cartográfica (curvas, costa, calles, textos y marco) está renderizada a píxel nativo de 6620 × 9362 px y el texto más pequeño supera 14 pt en A0 (7 pt en A2).

## Cómo rehacerla

Requisitos: entorno `geodatos/.venv` (`numpy`, `scipy`, `rasterio`, `pillow`, `matplotlib`, `scikit-image`, `tifffile`), `rsvg-convert`, Blender 4 o 5 (`/Applications/Blender.app`), teselas Copernicus DEM GLO-30 en `$GEODATOS_DESCARGAS/dem/`, el escaneo `admiralty_1375_1953.jpg` (Wikimedia Commons, 16 342 × 11 237 px) en `datos/fuentes_historicas/`, el extracto OSM en `datos/osm/galapagos_4islas.json` y las tipografías SIL OFL (`OldStandard`, `CormorantGaramond`, `Jost`) en `datos/fuentes/`.

```sh
export ENTREGAS=/ruta/a/entregas
export GEODATOS_DESCARGAS=/ruta/a/geodatos/descargas
PY=geodatos/.venv/bin/python
DIR=arte-mapas/serie-de-islas-en-hojas

# 1. Serie A (4 planos reales de 1953 en A3; ~32 min total, <3 GB RAM)
/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10 "$PY" -I "$DIR/A01_preparar_planos.py"
for p in bahia_academy bahia_stephens villamil bahia_elizabeth; do
  read -r W H MPX MG EX SG BP < <("$PY" -c "import json; m=json.load(open('$DIR/datos/serie_A/${p}_meta.json')); c=json.load(open('$DIR/serie_A_planos_1953.json'))['planos']['$p']; print(m['scan_size'][0],m['scan_size'][1],m['m_px'],m['margen_dem'],c['exag'],c['sigma_km'],c['bump'])")
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock nice -n 10 /Applications/Blender.app/Contents/MacOS/Blender \
    -b --factory-startup -t 4 -P "$DIR/03_relieve_blender.py" -- \
    --dem "$DIR/datos/serie_A/${p}_dem.npy" --m-px "$MPX" --margen "$MG" --exag "$EX" \
    --sigma-km "$SG" --bump "$BP" --ancho "$W" --alto "$H" --muestras 80 \
    --salida "$DIR/render/serie_A/${p}"
done
/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10 "$PY" -I "$DIR/A02_componer_y_masters.py" \
  --entrega "$ENTREGAS/relieve-sobre-carta/serie-de-islas-en-hojas"

# 2. Serie C (suite de 5 pósters en inglés, 3 paletas + limpio + A2; ~24 min Blender + ~14 min composición, ~3–4 GB RAM)
nice -n 10 "$PY" -I "$DIR/C01_suite_5hojas_en.py" --solo-blender --muestras 48
/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10 "$PY" -I "$DIR/C01_suite_5hojas_en.py" \
  --dpi 200 --muestras 48 --incluir-limpio --exportar-a2

# 3. Hoja de contacto e inventario
nice -n 10 "$PY" -I "$DIR/hoja_de_contacto.py"
"$PY" -I arte-mapas/inventario/inventario.py "$ENTREGAS"
```

## Dónde se cambia lo habitual

- **Encuadres, escalas, equidistancias y toponimia en inglés (Serie C):** `islas_en.json` (`lon_min`, `lon_max`, `lat_centro`, `exag`, `etiquetas`).
- **Encuadres y exageración de los planos de 1953 (Serie A):** `serie_A_planos_1953.json` (`bbox_1953`, `exag`, `sigma_km`, `bump`, `titulo`, `descripcion`).
- **Paletas de color (botanical, terracotta, sepia):** diccionario `PALETAS` en `C01_suite_5hojas_en.py`.
- **Efecto de tinta litográfica (temblor, capilaridad, fibra del papel):** `tinta_litografica.py` (`campo_desplazamiento`, `mapa_densidad_tinta`, `aplicar_efecto_tinta_mascara`).
- **Curva de luz y contraste del relieve:** `A02_componer_y_masters.py` (`o5, o50, o95`, `tinte`) y `04_componer.py` (`PRESETS["reinhard"]`).
- **Exportación TIFF 8/16 bits, JPEG y PDF sin recomprimir:** `exportar_formatos.py` (`guardar_formatos`, `calidad_jpg`, `ISO_MM`).

## Fuentes y licencias

| Fuente | Uso en la pieza | Licencia | ¿Permite venta? | Atribución exacta |
|---|---|---|---|---|
| British Admiralty Chart No. 1375 (1953, basada en cartas de EE. UU. hasta 1946; Wikimedia Commons, 16 342 × 11 237 px) | Escaneo real completo de los 4 planos 1 : 36 000 de la Serie A y grano de papel de archivo | Dominio público (UK Crown Copyright expirado) | Sí | Original historical scan: British Admiralty Chart No. 1375 (1953, from U.S. Government charts to 1946, Public Domain) |
| Copernicus DEM GLO-30 | Relieve 3D en Blender Cycles, costa y curvas de nivel | Licencia Copernicus (UE / ESA) | Sí | Copernicus DEM GLO-30 (© DLR e.V. 2010–2014 & © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the EU and ESA) |
| OpenStreetMap | Vías, pistas, trama urbana, cobertura vegetal y apoyo toponímico en Serie C | ODbL 1.0 | Sí | Base data: © OpenStreetMap contributors (ODbL) |
| Old Standard TT, Cormorant Garamond, Jost | Tipografía de mapas, títulos y marginalia | SIL OFL 1.1 | Sí | Tipografías libres bajo SIL OFL 1.1 |
| Emblema Art Galápagos (`emblema-art-galapagos.svg`) | Sello editorial en el pie | Propio de Art Galápagos | Sí | Art Galápagos · USFQ · SOS Galápagos |

*Fuentes descartadas anotadas en `FUENTES.md` (entregas):* cartas náuticas DMA/NGA 22521–22549 (copias impresas en papel USD $28 c/u; escaneos digitales de Stanford restringidos por Land Info) y cartografía gratuita del IGM Ecuador (prohíbe uso comercial).

## Decisiones de Julián

- **19-dic-2026:** Sin pagar por fuentes; combinar datos abiertos con los históricos disponibles para lograr buena calidad en A3/A2 y buena presencia en A0; entregar cada versión con másters TIFF sin pérdida (8 y 16 bits) + JPEG q≥95 + PDF de imprenta.
- **20-dic-2026 (coordinación):** Entregar primero **Serie A** (4 planos reales 1 : 36 000 de 1953 en A3) y después **Serie C** aparte (cuadrángulos completos desde datos abiertos en A0, indicando explícitamente en la lámina y en el LEEME que es dibujo contemporáneo en estilo de época y no escaneo histórico).
- **20-dic-2026 (Julián):** Conservar intactas las versiones existentes; sumar toque de tinta litográfica como alternativa para suavizar las líneas nuevas; pasar todos los textos añadidos a **inglés**; alejar un poquito el encuadre de las cuatro islas; producir las **tres paletas** (*Botanical Sage & Sea-Glass*, *Volcanic Terracotta & Slate Blue*, *Archival Sepia & Ivory*) y añadir un quinto póster acompañante del **Archipiélago completo**.
