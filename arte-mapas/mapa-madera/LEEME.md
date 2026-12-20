# Mapa batimétrico de madera por capas · Archipiélago de Galápagos

Pieza de la colección **Art Galápagos**: el archipiélago en nueve tableros de contrachapado de 3 mm cortados con láser. Las islas son la madera clara de arriba y el mar baja alrededor en ocho escalones teñidos de azul, cada vez más oscuro, hasta el fondo de más de 3000 m. Marco de nogal, 800 × 600 mm.

De la misma geometría salen dos cosas: los **archivos para cortarla** (un SVG por tablero) y el **render** de la pieza terminada (Blender, Cycles). Lo que se ve es lo que se cortaría.

No toca el sitio web ni las capas de `/mapas/`. Es una estimación decorativa: la batimetría está suavizada y no sirve para navegar.

## Qué hay

| Archivo | Qué hace |
|---|---|
| `comun.py` | Medidas, escala, cortes de profundidad, tintes y tolerancias. |
| `01_descargar.py` | Baja los datos y las tipografías a `geodatos/descargas/mapa-madera/` (fuera de git). |
| `02_capas.py` | Calcula los nueve tableros, las curvas de nivel y las cotas. `--factor 0.5` recalcula la pieza reducida. |
| `tipos.py` | Convierte texto en contornos, para que el láser no dependa de la tipografía. |
| `03_grabado.py` | Compone rótulos, rosa, retícula y sello; escribe los SVG por capa, el PDF, las mallas y las texturas. |
| `04_blender.py` | Escena y materiales (abedul, tinte, canto quemado, marco). Vistas: `frente`, `trescuartos`, `detalle`, `pared`. |
| `render.sh`, `lamina.sh` | Lanzan Blender en cola (`lockf`) y con 4 hilos; `lamina.sh` renderiza por teselas y se puede retomar. |
| `05_hoja_montaje.py` | Hoja de montaje en PDF y comprobación de fabricación (`comprobacion.json`). |
| `07_comparar.py` | Comparación lado a lado de dos versiones de la lámina (vista y recortes al 100 %). |
| `06_lamina.py` | Une las teselas y saca, por tamaño de la serie A, TIFF, JPEG y PDF con el pie de atribución; del mayor, el máster de 16 bits y los recortes de control. |

Todo lo generado va a `salida/` (fuera de git). Los entregables se copian a mano a la carpeta de entregas.

## Cómo se rehace

```sh
cd arte-mapas/mapa-madera
python3.12 -m venv .venv && .venv/bin/pip install numpy scipy shapely rasterio affine scikit-image matplotlib pillow mapbox_earcut pymupdf fonttools contourpy netCDF4 tifffile img2pdf opencv-python-headless
.venv/bin/python -I 01_descargar.py
.venv/bin/python -I 02_capas.py            && .venv/bin/python -I 03_grabado.py --textura 12000
.venv/bin/python -I 02_capas.py --factor 0.5 && .venv/bin/python -I 03_grabado.py --factor 0.5
./render.sh --vista frente --ancho 2000 --muestras 64 --salida salida/vistas/frente.png
.venv/bin/python -I 05_hoja_montaje.py
# láminas
./lamina.sh salida/lamina-a0 14043 6 4 --margen 0.137
.venv/bin/python -I 06_lamina.py --teselas salida/lamina-a0 --ancho 14043 --tamanos A0,A1 --ajuste A1:0.92
./lamina.sh salida/lamina-a2 7016 3 2 --margen 0.11 --factor 0.5 --texturas salida/render-reducida
.venv/bin/python -I 06_lamina.py --teselas salida/lamina-a2 --ancho 7016 --tamanos A2,A3 --recortes ""
```

Hace falta `rsvg-convert` (librsvg) y Blender 5.x. En esta Mac, un solo Blender a la vez: por eso `render.sh` pasa por `/usr/bin/lockf -k /tmp/art-galapagos-blender.lock`.

## Método

1. **Batimetría.** GMRT (≈ 120 m) como base; donde falta o se aparta más de 1500 m de GEBCO_2021 se usa GEBCO. Se suaviza con un filtro gaussiano (≈ 250 m para los cortes someros y ≈ 500 m para los hondos).
2. **Cortes.** 100, 250, 500, 1000, 1500, 2000 y 3000 m: ocho niveles de mar que reparten bien la plataforma, los canales entre islas y la caída al océano.
3. **Limpieza para el láser**, sobre una rejilla de 0,2 mm: nada cortado de menos de 1,5 mm, anillo mínimo de 1,2 mm de la capa más clara alrededor de cada isla, escalón mínimo de 0,5 mm entre capas, sin piezas sueltas de menos de 10 mm² ni huecos de menos de 6 mm². Los islotes de menos de 1,5 mm pasan a grabado.
4. **Islas.** Costa de OpenStreetMap; curvas de nivel cada 200 m y cotas del Copernicus GLO-30.
5. **Proyección.** Plana (plate carrée) a 1 : 570 000; a ±1,6° del ecuador el error es menor del 0,04 %. Darwin y Wolf van en un recuadro a la misma escala.
6. **Grabado.** Cada rótulo va al tablero que se ve en ese punto. En las capas de mar se graba después de teñir: el láser levanta el tinte y deja ver la madera.
7. **Render.** Las mallas son los mismos polígonos de los SVG, con 3 mm de grosor. Materiales procedurales en la primera versión; fotos de madera CC0 en la segunda.

## Capas

| Capa | Profundidad | Tinte |
|---|---|---|
| 1 (fondo) | más de 3000 m | azul noche `#06164a` |
| 2 | 2000 – 3000 m | azul marino `#0a2f7c` |
| 3 | 1500 – 2000 m | azul ultramar `#0e4186` |
| 4 | 1000 – 1500 m | azul cobalto `#165ba6` |
| 5 | 500 – 1000 m | azul medio `#2279c0` |
| 6 | 250 – 500 m | azul cielo `#4096cc` |
| 7 | 100 – 250 m | celeste `#6db3d6` |
| 8 | 0 – 100 m | aguamarina claro `#9fd0df` |
| 9 (tapa) | tierra emergida y paspartú | natural, barniz mate |

Tableros de 760 × 560 mm; pila de 27 mm; con marco, 800 × 600 mm. Versión reducida: tableros de 380 × 280 mm, 400 × 300 mm con marco.

## Láminas para imprimir

Todas a 300 ppp reales (ninguna está ampliada), apaisadas, con la pieza centrada sobre la pared y el pie de atribución debajo. Cada tamaño va en TIFF (8 bits, Deflate, sRGB incrustado), en JPEG (calidad 97, 4:4:4, línea base, sRGB) y en un PDF con la página exacta que envuelve ese JPEG sin recomprimirlo.

| Tamaño | Píxeles | ppp efectivos | Archivos (`galapagos-madera_…`) | Qué muestra | Texto más pequeño | ¿Recomendado? |
|---|---|---|---|---|---|---|
| A0 · 1189 × 841 mm | 14 043 × 9933 | 300 | `A0_300ppp.tif` (134 MB), `A0_300ppp.jpg` (24 MB), `A0.pdf`, y el máster `A0_300ppp_16bits.tif` (424 MB) | Pieza de 800 × 600 al 117 % | ≈ 6,9 pt | **Sí, el mejor**: se ve la veta y todos los rótulos |
| A1 · 841 × 594 mm | 9933 × 7016 | 300 | `A1_300ppp.tif` (79 MB), `A1_300ppp.jpg` (15 MB), `A1.pdf` | La misma, al 90 % (márgenes más estrechos) | ≈ 5,3 pt | Vale, en el límite de lectura |
| A2 · 594 × 420 mm | 7016 × 4961 | 300 | `A2_300ppp.tif` (39 MB), `A2_300ppp.jpg` (7 MB), `A2.pdf`, y `A2_300ppp_16bits.tif` (116 MB) | Pieza reducida de 400 × 300 al 122 % | ≈ 7,4 pt | **Sí, para formato pequeño** |
| A3 · 420 × 297 mm | 4961 × 3508 | 300 | `A3_300ppp.tif` (21 MB), `A3_300ppp.jpg` (4 MB), `A3.pdf` | La reducida, al 86 % | ≈ 5,2 pt | Vale, en el límite de lectura |

- A0 y A1 salen del mismo render (el máster A0). A2 y A3 salen de otro render, el de la **pieza reducida**, que tiene menos rótulos y más grandes (solo la cota en los volcanes): con la pieza grande, el texto más pequeño bajaría de 5 pt en A2 y A3.
- El render se guarda en 16 bits por canal; al pasar a 8 bits se añade un tramado de ±½ nivel para que los azules lisos no hagan bandas.
- No se entrega nada en CMYK: RGB con perfil, y la imprenta convierte con el suyo.
- Control de calidad: recortes del A0 al 100 % y al 300 % en tres zonas (veta y borde de capas, rótulo grabado, cartela), en `control-calidad/` de la carpeta de entregas.
- No se hizo propuesta de varios cuadros: la pieza es una sola lámina.

## Tiempos de render (Mac con Apple M3, 16 GB, Cycles en GPU, 4 hilos)

| Qué | Tiempo |
|---|---|
| Máster A0 (14 043 × 9933 px, 96 muestras, 24 teselas) | ≈ 45–60 s por tesela, unos 20 min de render |
| Pieza reducida para A2 y A3 (7016 × 4961 px, 6 teselas) | ≈ 50 s por tesela, unos 5 min |
| Vistas de 2000 px (tres cuartos, en pared) | ≈ 25 s cada una |
| Unir teselas y escribir TIFF, JPEG y PDF | ≈ 2 min el A0 con el A1; menos de 1 min el A2 con el A3 |
| Geometría, grabados y archivos de corte (`02`, `03`, `05`) | menos de 1 min por tamaño |

La cola de Blender se comparte con otras láminas (`lockf`), así que el tiempo de reloj fue mucho mayor.

## Segunda versión: madera fotográfica (`--madera real`)

La primera versión usa una veta de procedimiento. La segunda, que no la reemplaza, cambia solo los materiales y la luz; la geometría, los grabados y los archivos de corte son los mismos.

- **Madera**: fotos de madera real (color, rugosidad y normal) en vez de ruido. La chapa clara es una foto de 16 384 × 8192 px puesta a 1,2 m de ancho: 13,7 px por milímetro de pieza, lo que pide el A0 al 100 %, y cubre el tablero entero sin repetirse. Cada tablero toma otro trozo de la chapa y uno de cada dos va girado 180°.
- **Mar**: madera teñida. El tinte multiplica la veta de la foto (más marcada, porque el tinte se queda en el poro), con manchas suaves, una diferencia leve de tono entre tableros y un 20 % menos de saturación.
- **Canto**: tostado por el láser, del marrón al carbón, con las chapas a la vista y un halo irregular de humo en la cara, junto al corte.
- **Luz**: de estudio. Una caja de luz grande y rasante arriba a la izquierda, un relleno frío muy suave y un contra tenue.
- **Marco**: foto de madera oscura, con otro trozo de la tabla en cada listón.

```sh
.venv/bin/python -I 01_descargar.py        # baja también las texturas
./render.sh --vista frente --ancho 14043 --aspecto 0.70733 --muestras 96 --margen 0.137 --madera real --rejilla 6,4 --salida salida/lamina-real-a0/t.png
./render.sh --vista frente --ancho 7016 --aspecto 0.70733 --muestras 96 --margen 0.11 --factor 0.5 --texturas salida/render-reducida --madera real --rejilla 3,2 --salida salida/lamina-real-a2/t.png
.venv/bin/python -I 06_lamina.py --teselas salida/lamina-real-a0 --ancho 14043 --tamanos A0,A1 --ajuste A1:0.92 --salida salida/laminas-madera-real --nombre galapagos-madera-real --credito "Texturas de madera: ambientCG, CC0"
.venv/bin/python -I 06_lamina.py --teselas salida/lamina-real-a2 --ancho 7016 --tamanos A2,A3 --recortes "" --salida salida/laminas-madera-real --nombre galapagos-madera-real --credito "Texturas de madera: ambientCG, CC0"
.venv/bin/python -I 07_comparar.py salida/laminas/galapagos-madera salida/laminas-madera-real/galapagos-madera-real
```

`--rejilla` renderiza todas las teselas en un solo proceso de Blender (las fotos de 16K se cargan una vez y el candado se pide una vez); salta las que ya existen.

| Textura | Para qué | Fuente | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|---|---|
| `Wood095` (16K, color, rugosidad y normal) | Los nueve tableros: la tapa al natural y el mar teñido | ambientCG, <https://ambientcg.com/view?id=Wood095> | CC0 1.0 | Sí | No la exige; en el pie va «Texturas de madera: ambientCG, CC0» |
| `Wood067` (8K, color y rugosidad) | El marco | ambientCG, <https://ambientcg.com/view?id=Wood067> | CC0 1.0 | Sí | La misma |

La foto clara es de un arce anaranjado: en el material se aclara y se le baja el color hasta el tono del abedul. La del marco es casi negra y se sube hasta un nogal.

Las láminas de esta versión llevan el mismo formato y los mismos tamaños que las de la primera, con el nombre `galapagos-madera-real_…`, y van en `laminas-madera-real/` de la carpeta de entregas junto a la comparación lado a lado.

## Fuentes y licencias

Las láminas son para vender como arte: todas las fuentes permiten el uso comercial. No hay ninguna con cláusula «no comercial» y no hizo falta sustituir ni quitar nada. La atribución exacta va en el pie de cada lámina (`06_lamina.py`, lista `PIE`).

| Qué | Fuente | Licencia | ¿Permite venta? | Atribución exacta |
|---|---|---|---|---|
| Batimetría | GMRT Synthesis, Lamont-Doherty Earth Observatory | CC BY 4.0 | Sí | Global Multi-Resolution Topography (GMRT) Synthesis, Ryan et al. (2009), doi:10.1029/2008GC002332, CC BY 4.0 |
| Batimetría de relleno | GEBCO_2021 Grid, 15 segundos de arco | Dominio público («placed in the public domain and may be used free of charge») | Sí | GEBCO Compilation Group (2021) GEBCO 2021 Grid, doi:10.5285/c6612cbe-50b3-0cff-e053-6c86abc09f8f |
| Línea de costa | OpenStreetMap | ODbL 1.0 | Sí | © OpenStreetMap contributors, ODbL 1.0 |
| Relieve, curvas y cotas | Copernicus DEM GLO-30 | Licencia Copernicus WorldDEM-30: reproducción, distribución, comunicación pública y adaptación, gratis y sin límite de uso | Sí | produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved |
| Tipografías | Cormorant Garamond (Christian Thalmann) y Jost (Owen Earl) | SIL OFL 1.1 | Sí (lo único que no se puede vender es la tipografía sola) | Cormorant Garamond y Jost, SIL OFL 1.1 |
| Madera, tintes y marco | Versión 1: materiales procedurales hechos en Blender, sin texturas de terceros. Versión 2: fotos CC0 de ambientCG (ver arriba) | Propio / CC0 1.0 | Sí | No hace falta |
| Emblema | Art Galápagos, dibujo propio (`geodatos/scripts/carta_nautica_emblema.svg`, de la rama de la carta náutica). Si no está, se graba solo el texto; se puede poner otro en `emblema-art-galapagos.svg` | Propio | Sí | No hace falta |

Dos avisos que piden las fuentes: los datos de GMRT no deben usarse para navegar, y «The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30».

Esto es una lectura de las licencias publicadas, no un dictamen legal.

Guiones: Apache 2.0. Diseño de la pieza: CC BY 4.0.

## Antes de mandarlo a cortar

- Probar corte, grabado y cada tinte en un retal del mismo tablero. El ancho de corte del láser no está compensado.
- Las cotas son el máximo del modelo Copernicus, no la cota oficial del IGM.
- Los rótulos de mar que cruzan un escalón quedan repartidos entre dos tableros.
- En la reducida los pasadores son de Ø 2 mm y el galce del marco debe pisar 4 mm.
- El resto está en la hoja de montaje (`05_hoja_montaje.py`).
