# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).

# Acercamientos artísticos AGS 1927 con relieve (`acercamientos-ags1927`)

Guiones reproducibles para componer láminas artísticas de acercamiento (colección multi-panel A2 con barra hipsométrica e índice sinóptico reales de 1927, y láminas individuales A4/A3 en marco doble litográfico y en margen de museo contemporáneo) a partir de la litografía **American Geographical Society of New York, *Rio Mira – Islas Galápagos* (N.A-17, 1927)** y sombreado de relieve moderno (**Copernicus DEM GLO-30**).

## Características

- **Relieve de alta definición (`sub=1`):** renderizado por zona en Blender Cycles (`01_render_relieve_zonas.py`), con malla de **169,95 m/píxel** (4× más polígonos por km² que el render de hoja entera de `litografia-a-color`).
- **Tinta original intacta:** mezcla en luz lineal (`sRGB ↔ linear`), **sin binarizar** ni aplicar umbral duro sobre la litografía.
- **Tipografía apta para uso comercial:** `PT Serif`, `PT Serif Caption` y `PT Sans` (**SIL OFL 1.1**).
- **Escala métrica real y ppp honestos:** barra gráfica en kilómetros calculada con `84,977 m/px` en el ecuador (desde `registro.json` y `dem_info.json` de `litografia-a-color`), y reporte JSON de los **ppp reales del escaneo** en cada lámina y cada panel (`metricas_composiciones.json`).

## Archivos

- `01_render_relieve_zonas.py`: script de Blender Cycles para renderizar pases lineales de 16 bits (`_sol.png` y `_cielo.png`) por caja geográfica (`caja` en coordenadas de `z_gal.npy` / `z_cont.npy`).
- `02_componer_acercamientos.py`: compositor editorial que genera el cuadríptico A2, las láminas individuales en estilo `doble` o `museo`, las vistas de 2000 px y los recortes 100 % reales (`1500 × 1000 px`).
- `config_coleccion.json`: definición declarativa de las 8 composiciones, sus recortes exactos sobre `ags1927_full.jpg`, parámetros de luz/color y recortes de inspección al 100 %.

## Uso

Reutiliza los insumos generados por `arte-mapas/litografia-a-color` (`ags1927_full.jpg`, `z_gal.npy`, `z_cont.npy`).

```sh
B="/usr/bin/lockf -k /tmp/art-galapagos-blender.lock nice -n 10 /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup"
P=geodatos/.venv/bin/python

# 1. Pases de relieve sub=1 para Galápagos y Costa/Andes del Norte
$B -P arte-mapas/acercamientos-ags1927/01_render_relieve_zonas.py -- \
  '{"z_gal":"<trabajo>/z_gal.npy","z_cont":"<trabajo>/z_cont.npy","salida":"<scratch>/relieve_gal_sub1","m_px":169.95419847328245,"sub":1,"caja":[380,910,2295,2700],"exag_gal":9.0,"exag_cont":0.0,"azimut":310,"elevacion":14.5,"diametro_sol":2.6,"muestras":56,"bump":0.55,"sigma_m":900}'

$B -P arte-mapas/acercamientos-ags1927/01_render_relieve_zonas.py -- \
  '{"z_gal":"<trabajo>/z_gal.npy","z_cont":"<trabajo>/z_cont.npy","salida":"<scratch>/relieve_andes_sub1","m_px":169.95419847328245,"sub":1,"caja":[2520,1700,4210,2890],"exag_gal":0.0,"exag_cont":2.9,"azimut":310,"elevacion":14.5,"diametro_sol":2.7,"muestras":56,"bump":0.55,"sigma_m":950}'

# 2. Componer las 8 láminas de vista previa (≤2000 px) y los 4 recortes al 100 %
/usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
  $P -I arte-mapas/acercamientos-ags1927/02_componer_acercamientos.py \
  arte-mapas/acercamientos-ags1927/config_coleccion.json
```

Los escaneos, matrices `.npy`, renders y vistas PNG no se versionan en git (ver `.gitignore`).
