# Mapa batimétrico de madera por capas · Archipiélago de Galápagos

Pieza de la colección **Art Galápagos**: el archipiélago en nueve tableros de contrachapado de 3 mm cortados con láser. Las islas son la madera clara de arriba y el mar baja alrededor en ocho escalones teñidos de azul, cada vez más oscuro, hasta el fondo de más de 3000 m. Marco de nogal, 800 × 600 mm (y una reducida de 400 × 300 mm).

**Estado: falta el final.** Las dos versiones están terminadas en todos sus formatos; falta que Julián elija cuál se queda (vista lado a lado en `laminas-madera-real/comparacion.html` de la carpeta de entregas). Los archivos de corte valen para las dos.

De la misma geometría salen dos cosas: los **archivos para cortarla** (un SVG por tablero) y el **render** de la pieza terminada (Blender, Cycles). Lo que se ve es lo que se cortaría. No toca el sitio web ni las capas de `/mapas/`. Es una estimación decorativa: la batimetría está suavizada y no sirve para navegar.

## Versiones

| Versión | Archivos | Qué es |
|---|---|---|
| 1 · veta de procedimiento | `galapagos-madera_…` en `laminas/` | Materiales hechos en Blender (ruido): abedul liso, tinte parejo, luz de pared. 20-dic-2026. |
| 2 · maderas reales | `galapagos-madera-real_…` en `laminas-madera-real/` | Fotos de madera CC0 (ambientCG), el tinte se mete en el poro, canto tostado por el láser con halo de humo, luz de estudio rasante. Misma geometría y mismos grabados. 20-dic-2026 (item 43). |

## Formatos

Carpeta de entregas: `mapa-madera/` (`$ENTREGAS/mapa-madera`). Tamaños y ppp sacados del inventario (`inventario/INVENTARIO.md`). Todas a 300 ppp reales (ninguna ampliada), apaisadas, con la pieza centrada sobre la pared y el pie de atribución debajo. TIFF: RGB de 8 bits, Deflate, sRGB incrustado, resolución escrita. JPEG: calidad 97, 4:4:4, línea base, sRGB. PDF: página exacta que envuelve ese JPEG sin recomprimirlo. Máster de 16 bits (`…_16bits.tif`) del A0 y del A2.

| Versión | Tamaño | Píxeles · ppp | TIFF | JPEG | PDF | Máster 16 bits | Texto más pequeño | ¿Recomendado? |
|---|---|---|---|---|---|---|---|---|
| 1 | A0 · 1189 × 841 mm | 14 043 × 9933 · 300 | 134 MB | 24 MB | sí | 424 MB | ≈ 6,9 pt | **Sí**, el mejor tamaño |
| 1 | A1 · 841 × 594 mm | 9933 × 7016 · 300 | 79 MB | 15 MB | sí | — | ≈ 5,3 pt | Vale, en el límite de lectura |
| 1 | A2 · 594 × 420 mm | 7016 × 4961 · 300 | 39 MB | 7 MB | sí | 116 MB | ≈ 7,4 pt | **Sí**, para formato pequeño |
| 1 | A3 · 420 × 297 mm | 4961 × 3508 · 300 | 21 MB | 4 MB | sí | — | ≈ 5,2 pt | Vale, en el límite de lectura |
| 2 | A0 | 14 043 × 9933 · 300 | 241 MB | 46 MB | sí | 553 MB | ≈ 6,9 pt | **Sí**, el mejor tamaño |
| 2 | A1 | 9933 × 7016 · 300 | 144 MB | 30 MB | sí | — | ≈ 5,3 pt | Vale, en el límite de lectura |
| 2 | A2 | 7016 × 4961 · 300 | 64 MB | 14 MB | sí | 159 MB | ≈ 7,4 pt | **Sí**, para formato pequeño |
| 2 | A3 | 4961 × 3508 · 300 | 33 MB | 8 MB | sí | — | ≈ 5,2 pt | Vale, en el límite de lectura |

- A0 y A1 salen del mismo render (el máster A0; el A1 usa el 92 % central para estrechar los márgenes). A2 y A3 salen del render de la **pieza reducida**, con menos rótulos y más grandes: con la pieza grande, el texto bajaría de 5 pt en A2 y A3.
- La versión 2 pesa casi el doble: la veta fotográfica tiene mucho más detalle fino que comprimir.
- El render se guarda en 16 bits; al pasar a 8 bits se añade un tramado de ±½ nivel para que los azules lisos no hagan bandas. Nada en CMYK.
- Control de calidad (`control-calidad/`): recortes al 100 % y al 300 % del A0 y del A2 de las dos versiones, en tres zonas (veta y borde de capas, rótulo grabado, cartela). Revisado el 20-dic-2026: los recortes de la versión 2 del A0 (rótulo al 100 %, cartela al 300 %) y del A2 (veta al 100 %), la versión 1 del A2 al 300 %, la costura entre teselas de la versión 2 en TIFF y JPEG, y el texto más pequeño (leyenda de profundidad, latitud y longitud, pie) del A1 y del A3 de las dos versiones al 100 %. Sin bordes dentados, sin bandas, sin costuras (la fila de abajo del A0 de la versión 2 se renderizó en dos sesiones; diferencia media en el solape: 0,25 niveles de 255), JPEG igual al TIFF y todo el texto legible.
- Archivos de corte (`fabricacion-800x600/`, `fabricacion-reducida-400x300/`, `hoja-de-montaje.pdf`): regenerados el 20-dic-2026 con el código de esta carpeta, idénticos byte a byte a los entregados.
- Una sola lámina; no se hizo propuesta de varios cuadros.
- **Para fresadora CNC** (`cnc/` de la carpeta de entregas, 20-dic-2026): `instrucciones-cnc.pdf` (17 páginas, para un taller que no nos conoce: medidas, capas, maderas, acabado de las dos versiones, fresas, avances, sujeción, grabado, montaje, marco y lista de comprobación), un DXF (R2000, mm) y un SVG (capas de Inkscape, mm) por tablero y tamaño, `todas-las-capas-1a1.pdf` y las dos vistas de referencia. El corte es el mismo de los SVG del láser, comprobado anillo por anillo; solo cambia el sello grabado, que dice «NOVENTA OESTE · MAPAS EN MADERA» sin emblema. Capas de dibujo, en orden de mecanizado: `1_GRABADO_RELLENO`, `2_GRABADO_LINEA`, `3_GUIA_MONTAJE`, `4_TALADRO_PASADORES`, `5_CORTE_PIEZAS_SUELTAS`, `6_CORTE_HUECOS`, `7_CORTE_CONTORNO`.

## Qué hay

| Archivo | Qué hace |
|---|---|
| `comun.py` | Medidas, escala, cortes de profundidad, tintes y tolerancias. |
| `01_descargar.py` | Baja datos, tipografías y texturas a `$GEODATOS_DESCARGAS/mapa-madera/` (fuera de git). |
| `02_capas.py` | Calcula los nueve tableros, las curvas de nivel y las cotas. `--factor 0.5` recalcula la pieza reducida. |
| `tipos.py` | Convierte texto en contornos, para que el láser no dependa de la tipografía. |
| `03_grabado.py` | Compone rótulos, rosa, retícula y sello; escribe los SVG por capa, el PDF, las mallas y las texturas. |
| `04_blender.py` | Escena, materiales y luz. `--madera procedural` (versión 1) o `--madera real` (versión 2). Vistas: `frente`, `trescuartos`, `detalle`, `pared`. |
| `render.sh`, `lamina.sh` | Lanzan Blender en cola (`lockf`) y con 4 hilos; `lamina.sh` renderiza por teselas en procesos sueltos y se puede retomar. |
| `05_hoja_montaje.py` | Hoja de montaje en PDF y comprobación de fabricación (`comprobacion.json`). |
| `06_lamina.py` | Une las teselas y saca, por tamaño, TIFF, JPEG y PDF con el pie de atribución; del mayor, el máster de 16 bits y los recortes de control. |
| `07_comparar.py` | Las dos versiones lado a lado (vistas A0 y A2, recortes al 100 % y al 300 %) y `comparacion.html`. |
| `08_cnc.py` | Archivos para CNC (DXF y SVG por capa, en mm, con el corte separado en piezas sueltas, huecos y contorno), su comprobación contra el láser, lo que pierde cada fresa y las figuras del PDF. Necesita `ezdxf`. |
| `09_pdf_cnc.py` | El PDF de instrucciones para el taller (HTML impreso con Chrome sin ventana; `--chrome` o `CHROME` si no está en `/Applications`). |
| `ficha.json` | La ficha de la pieza para el inventario. |

Todo lo generado va a `salida/` (fuera de git). Los entregables se mueven a mano a la carpeta de entregas.

Variables de entorno: `GEODATOS_DESCARGAS` (por omisión `geodatos/descargas` del repositorio) y `EMBLEMA_SVG` (por omisión `arte-mapas/carta-nautica/carta_nautica_emblema.svg`, el emblema de Art Galápagos de la carta náutica).

## Cómo se rehace

Desde `arte-mapas/mapa-madera/`. Hace falta `rsvg-convert` (librsvg) y Blender 5.x. En esta Mac, un solo Blender a la vez (`render.sh` pasa por `/usr/bin/lockf -k /tmp/art-galapagos-blender.lock`), y los pasos de más de 4 GB detrás de `/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock`.

```sh
python3.12 -m venv .venv && .venv/bin/pip install numpy scipy shapely rasterio affine scikit-image matplotlib pillow mapbox_earcut pymupdf fonttools contourpy netCDF4 tifffile img2pdf opencv-python-headless
M="/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10"

# 1. datos (GMRT, GEBCO, OSM, Copernicus, tipografías y texturas de ambientCG: unos 750 MB)
.venv/bin/python -I 01_descargar.py
# 2. geometría, grabados y archivos de corte (menos de 1 min por tamaño)
.venv/bin/python -I 02_capas.py              && .venv/bin/python -I 03_grabado.py --textura 12000
.venv/bin/python -I 02_capas.py --factor 0.5 && .venv/bin/python -I 03_grabado.py --factor 0.5
.venv/bin/python -I 05_hoja_montaje.py
./render.sh --vista frente --ancho 2000 --muestras 64 --salida salida/vistas/frente.png

# 3a. láminas de la versión 1
./lamina.sh salida/lamina-a0 14043 6 4 --margen 0.137
$M .venv/bin/python -I 06_lamina.py --teselas salida/lamina-a0 --ancho 14043 --tamanos A0,A1 --ajuste A1:0.92
./lamina.sh salida/lamina-a2 7016 3 2 --margen 0.11 --factor 0.5 --texturas salida/render-reducida
$M .venv/bin/python -I 06_lamina.py --teselas salida/lamina-a2 --ancho 7016 --tamanos A2,A3

# 3b. láminas de la versión 2 (--rejilla: todas las teselas en un solo Blender; salta las que ya existen)
$M ./render.sh --vista frente --ancho 14043 --aspecto 0.70733 --muestras 96 --margen 0.137 --madera real --rejilla 6,4 --salida salida/lamina-real-a0/t.png
$M ./render.sh --vista frente --ancho 7016 --aspecto 0.70733 --muestras 96 --margen 0.11 --factor 0.5 --texturas salida/render-reducida --madera real --rejilla 3,2 --salida salida/lamina-real-a2/t.png
C="Texturas de madera: ambientCG, CC0"
$M .venv/bin/python -I 06_lamina.py --teselas salida/lamina-real-a0 --ancho 14043 --tamanos A0,A1 --ajuste A1:0.92 --salida salida/laminas-madera-real --nombre galapagos-madera-real --credito "$C"
$M .venv/bin/python -I 06_lamina.py --teselas salida/lamina-real-a2 --ancho 7016 --tamanos A2,A3 --salida salida/laminas-madera-real --nombre galapagos-madera-real --credito "$C"

# 4. comparación (necesita las vistas y los recortes de las dos)
.venv/bin/python -I 07_comparar.py salida/laminas/galapagos-madera salida/laminas-madera-real/galapagos-madera-real

# 5. archivos e instrucciones para CNC (necesita el paso 2 de los dos tamaños; ≈ 1 min)
.venv/bin/python -m pip install ezdxf
.venv/bin/python -I 08_cnc.py && .venv/bin/python -I 09_pdf_cnc.py
```

### Tiempos y memoria (Mac con Apple M3, 16 GB, Cycles en GPU, 4 hilos)

| Paso | Tiempo | Memoria |
|---|---|---|
| Geometría, grabados y archivos de corte (`02`, `03`, `05`) | menos de 1 min por tamaño | < 4 GB |
| Versión 1, máster A0 (24 teselas, 96 muestras) | ≈ 45–60 s por tesela, ≈ 20 min | < 4 GB por proceso |
| Versión 1, reducida A2 (6 teselas) | ≈ 50 s por tesela, ≈ 5 min | < 4 GB |
| Versión 2, máster A0 (24 teselas, fotos de 16K) | ≈ 50 s por tesela, ≈ 20–25 min | no medida; con las fotos de 16K se corre detrás del candado de memoria |
| Versión 2, reducida A2 (6 teselas) | ≈ 1 min por tesela, ≈ 6 min | no medida; igual, detrás del candado |
| `06_lamina.py` A0 + A1 | ≈ 35 s | 5,8 GB de pico |
| `06_lamina.py` A2 + A3 | ≈ 10 s | 2 GB |
| Vistas de 2000 px | ≈ 25 s cada una | < 4 GB |

Las teselas (≈ 850 MB por versión) se pueden borrar después de sacar las láminas: el máster de 16 bits las guarda.

## Dónde se cambia lo habitual

| Qué | Archivo | Variable o argumento |
|---|---|---|
| Título, subtítulo y cartela | `03_grabado.py` | `G.txt("ARCHIPIÉLAGO DE GALÁPAGOS", …)` y siguientes (función de la cartela) |
| Rótulos de islas, puertos, cumbres y mares | `03_grabado.py` | `ISLAS_TIERRA`, `ISLAS_MAR`, `PUERTOS`, `CUMBRES`, `MARES` |
| Profundidades de corte y tintes | `comun.py` | `CORTES`, `TINTES` |
| Medidas, escala y encuadre | `comun.py` | `MARCO_EXT`, `TABLERO`, `MARGEN`, `BANDA`, `ESCALA`, `CENTRO` |
| Madera de la versión 2 (foto, tamaño, tono) | `04_blender.py` | `MADERA`, `MEDIA_ABEDUL`, `GIRO_VETA` |
| Luz | `04_blender.py` | `--luz clave,relleno,contra,mundo` (versión 2; por omisión `108,14,15,0.20`); posiciones en `luz_area(…)` |
| Aire alrededor de la pieza en la lámina | `render.sh` / `04_blender.py` | `--margen` (0,137 en A0, 0,11 en A2) |
| Pie de atribución | `06_lamina.py` | `PIE`, `PIE_PT`, y `--credito` |
| Zonas de los recortes de control | `06_lamina.py` | `RECORTES` |
| Emblema | entorno | `EMBLEMA_SVG` (solo trazos M, L y Z) |
| Marca del sello grabado | `03_grabado.py` (láser) y `08_cnc.py` (CNC) | `MARCA`, `SUBMARCA`, `CON_EMBLEMA` |
| Fresas, avances y textos del PDF de CNC | `09_pdf_cnc.py` | `FRESAS`, `MARCA`, `FECHA` |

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
| Emblema | Art Galápagos, dibujo propio (`arte-mapas/carta-nautica/carta_nautica_emblema.svg`). Si no está, se graba solo el texto; se puede poner otro con la variable `EMBLEMA_SVG` | Propio | Sí | No hace falta |

Dos avisos que piden las fuentes: los datos de GMRT no deben usarse para navegar, y «The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30».

Texturas de la versión 2:

| Textura | Para qué | Fuente | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|---|---|
| `Wood095` (16K, color, rugosidad y normal) | Los nueve tableros: la tapa al natural y el mar teñido | ambientCG, <https://ambientcg.com/view?id=Wood095> | CC0 1.0 | Sí | No la exige; en el pie va «Texturas de madera: ambientCG, CC0» |
| `Wood067` (8K, color y rugosidad) | El marco | ambientCG, <https://ambientcg.com/view?id=Wood067> | CC0 1.0 | Sí | La misma |

La foto clara es de un arce anaranjado: en el material se aclara y se le baja el color hasta el tono del abedul. La del marco es casi negra y se sube hasta un nogal.

Esto es una lectura de las licencias publicadas, no un dictamen legal.

Guiones: Apache 2.0. Diseño de la pieza: CC BY 4.0.

## Decisiones de Julián

- **19-dic-2026.** Láminas en el mayor tamaño A que se pueda (A0, A1, A2, A3), en TIFF; para vender como arte, así que todas las fuentes deben permitir la venta (todas lo permiten).
- **19-dic-2026, 23:40.** Cada tamaño en TIFF y JPEG de muy alta calidad, más un PDF de imprenta.
- **20-dic-2026.** Siempre un máster de alta calidad guardado (aquí, el TIFF de 16 bits del A0 y del A2 de cada versión). Un solo trabajo pesado a la vez en la Mac.
- **20-dic-2026 (item 43).** Hacer una versión con texturas de madera reales; la primera no se reemplaza. Pendiente: elegir entre las dos con `comparacion.html`.
- **20-dic-2026 (item 43).** «La vamos a mandar a cortar en madera»: instrucciones completas para CNC en un PDF. La marca pasa a llamarse **Noventa Oeste**: en el PDF y en el sello de los archivos de CNC va en palabras, sin logo y sin «Art Galápagos».

## Antes de mandarlo a cortar

- Probar corte, grabado y cada tinte en un retal del mismo tablero. El ancho de corte del láser no está compensado.
- Las cotas son el máximo del modelo Copernicus, no la cota oficial del IGM.
- Los rótulos de mar que cruzan un escalón quedan repartidos entre dos tableros.
- En la reducida los pasadores son de Ø 2 mm y el galce del marco debe pisar 4 mm.
- El resto está en la hoja de montaje (`05_hoja_montaje.py`) y, para fresadora, en `instrucciones-cnc.pdf`.
- Con fresa de Ø 3,175 mm sola se pierden 15 huecos enteros y ≈ 850 mm² de detalle de costa; con Ø 1,5 mm, 1 hueco y 74 mm²; con Ø 1,0 mm, ninguno y 20 mm². Recomendado: desbaste con 3,175 y restos con 1,5 (o 1,0). En la reducida, restos con 1,0.
- En la pieza reducida (láminas A2 y A3 de las dos versiones y su archivo de corte), el punto de un islote grabado cae sobre la «u» de «Puerto Ayora». Si se corrige, se mueve el rótulo en `PUERTOS` (`03_grabado.py`) y hay que volver a renderizar.
