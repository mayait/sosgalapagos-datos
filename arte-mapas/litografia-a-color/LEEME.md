# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).

# Litografía a color con relieve (`litografia-a-color`)

Guiones reproducibles para añadir relieve moderno (Copernicus DEM GLO-30 renderizado en Blender Cycles) a la litografía a color de la **American Geographical Society of New York, *Rio Mira – Islas Galápagos* (N.A-17, 1927)**, conservando la hoja entera, su cartela, sus leyendas y la tinta original sin binarizar.

## Fuente principal

- **Mapa:** *South America 1:1,000,000 · Rio Mira – Islas Galápagos (N.A-17, Provisional Edition)*, American Geographical Society of New York, impreso por A. Hoen & Co., Baltimore, **1927** (dominio público en EE. UU. desde 2023).
- **Escaneo IIIF (8833 × 7751 px):** `https://collections.lib.uwm.edu/digital/iiif/agdm/4991/full/full/0/default.jpg` (University of Wisconsin–Milwaukee Libraries, American Geographical Society Library).
- **Relieve:** Copernicus DEM GLO-30 (© DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la UE y la ESA). Teselas de Galápagos en `geodatos/descargas/dem/`; teselas adicionales (Darwin, Wolf, Malpelo y norte de Ecuador / sur de Colombia) desde `copernicus-dem-30m.s3.amazonaws.com`.

## Uso

```sh
P=geodatos/.venv/bin/python
B="/usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup"

# 1. Detectar retícula de referencia (opcional; también se ejecuta dentro del paso 2)
$P -I arte-mapas/litografia-a-color/01_detectar_reticula.py <ags1927_full.jpg> <trabajo/reticula.json>

# 2. Construir DEM alineado a los píxeles de la carta (escala 0.5 -> 4416x3876)
/usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
  $P -I arte-mapas/litografia-a-color/02_construir_dem.py \
  <ags1927_full.jpg> geodatos/descargas/dem <dem_cont> <trabajo> 0.5

# 3. Renderizar pases de luz (sol y cielo) en Blender Cycles (v2 recomendada)
$B -P arte-mapas/litografia-a-color/03_relieve_blender.py -- \
  '{"z_gal":"<trabajo>/z_gal.npy","z_cont":"<trabajo>/z_cont.npy","salida":"<trabajo>/luz_v2","m_px":169.954,"sub":2,"exag_gal":9.0,"exag_cont":2.8,"azimut":310,"elevacion":14,"diametro_sol":2.8,"muestras":48,"bump":0.40,"sigma_m":1400}'

# 4. Componer en luz lineal y generar vista de 2000 px + 3 recortes 100% de A1 (300 ppp)
/usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
  $P -I arte-mapas/litografia-a-color/04_componer.py <comp_v2.json>
```

Los escaneos, DEM descargados, matrices `.npy` y renders temporales no se suben al repositorio.
