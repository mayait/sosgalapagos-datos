# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).

# Litografía a color con relieve (`litografia-a-color`)

Guía completa y guiones reproducibles para añadir relieve moderno (**Copernicus DEM GLO-30** renderizado en **Blender 5.3 Cycles**) a la litografía a color de la **American Geographical Society of New York, *South America 1:1,000,000 · Rio Mira – Islas Galápagos* (N.A-17, 1927)**, conservando la hoja entera, su cartela, sus leyendas, la barra hipsométrica y la tinta original **sin binarizar**.

Esta carpeta alimenta también a [`arte-mapas/acercamientos-ags1927/`](../acercamientos-ags1927/), que reutiliza el escaneo, la retícula y el DEM ya alineados para componer el cuadríptico A2 y las láminas individuales de acercamiento.

## Estado y formatos

- **falta el final**. La receta está completa y documentada paso a paso (abajo), con la versión v2 recomendada; **el final de imprenta todavía no está hecho**: hay vista de 2000 px y recortes al 100 % en `avances/`, sin TIFF, JPEG ni PDF a tamaño de lámina. Lo que falta para la fase final está en el apartado 5.

Los archivos no van a git: están en la carpeta de entregas, en `relieve-sobre-carta/litografia-a-color/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

Todavía no hay archivos finales con nombre de tamaño (solo avances).

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## 1. Requisitos

- Python con librerías geográficas: `geodatos/.venv/bin/python` (`numpy`, `pillow`, `scipy`, `rasterio`).
- **Blender 5.3** en `/Applications/Blender.app/Contents/MacOS/Blender` (en Cycles CPU; `threads_mode` y `threads` se configuran en `sc.render`, no en `sc.cycles`).
- `rsvg-convert` (para rasterizar el emblema `emblema-art-galapagos.svg`).
- Candados del Mac compartido (8 núcleos, 16 GB):
  - Blender: `/usr/bin/lockf -k /tmp/art-galapagos-blender.lock ... -b -t 4 --factory-startup ...`
  - Pasos pesados (> 1 min o > 2 GB): `/usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 <comando>`
  - Revisar `uptime` antes de lanzar pasos pesados (si la carga de 1 min pasa de 12, esperar).

## 2. Fuentes y licencias

Ver detalle completo de candidatos evaluados y descartados en [`FUENTES.md`](FUENTES.md).

| Recurso | Institución / enlace | Licencia | ¿Permite venta? | Atribución exacta |
|---|---|---|---|---|
| *South America 1:1,000,000 · Rio Mira – Islas Galápagos (N.A-17, Provisional Edition)*, 1927 (8833 × 7751 px) | American Geographical Society of New York / A. Hoen & Co., Baltimore · Escaneo: University of Wisconsin–Milwaukee Libraries, AGSL (`https://collections.lib.uwm.edu/digital/collection/agdm/id/4991`) | Dominio público en EE. UU. (publicada en 1927, > 95 años; vencida el 1-ene-2023) | **Sí** | «Fuente cartográfica: American Geographical Society of New York, N.A-17 (1927, dominio público EE. UU.) · Escaneo: University of Wisconsin–Milwaukee Libraries, AGSL» |
| Copernicus DEM GLO-30 (23 teselas: Galápagos incl. Darwin/Wolf + Malpelo + norte de Ecuador / sur de Colombia) | AWS Open Data (`copernicus-dem-30m`) y copia local `geodatos/descargas/dem/` | Libre con atribución (Copernicus / UE / ESA) | **Sí** | «Relieve: Copernicus DEM GLO-30 (© DLR/Airbus, UE/ESA)» |
| Emblema Art Galápagos | `emblema-art-galapagos.svg` (propio) | Propio | **Sí** | «Art Galápagos» |
| Tipografía del pie (vista previa) | Georgia / Avenir (macOS) | En fase final usar fuentes **SIL OFL 1.1** (como `PT Serif` / `PT Sans` o `Cormorant Garamond` / `Jost`) | **Sí** (rasterizado; SIL OFL en fase final) | — |

## 3. Cómo se hace todo (paso a paso)

### Paso 0 · Descargar el escaneo y las teselas de elevación

```sh
WORK=trabajo_ags1927
mkdir -p "$WORK/fuente" "$WORK/dem_cont" "$WORK/trabajo" "$WORK/avances"

# Litografía a color AGS 1927 completa (IIIF, 8833 × 7751 px; el servidor solo entrega JPEG en full)
curl -sL "https://collections.lib.uwm.edu/digital/iiif/agdm/4991/full/full/0/default.jpg" \
  -o "$WORK/fuente/ags1927_full.jpg"

# Las 9 teselas base de Galápagos ya están en geodatos/descargas/dem/.
# Faltan Darwin, Wolf, Malpelo y la costa/Andes del norte de Ecuador y sur de Colombia:
for t in \
  Copernicus_DSM_COG_10_N01_00_W092_00_DEM \
  Copernicus_DSM_COG_10_N01_00_W093_00_DEM \
  Copernicus_DSM_COG_10_N03_00_W082_00_DEM \
  Copernicus_DSM_COG_10_N00_00_W081_00_DEM \
  Copernicus_DSM_COG_10_N00_00_W080_00_DEM \
  Copernicus_DSM_COG_10_N00_00_W079_00_DEM \
  Copernicus_DSM_COG_10_N00_00_W078_00_DEM \
  Copernicus_DSM_COG_10_N01_00_W080_00_DEM \
  Copernicus_DSM_COG_10_N01_00_W079_00_DEM \
  Copernicus_DSM_COG_10_N01_00_W078_00_DEM \
  Copernicus_DSM_COG_10_N02_00_W079_00_DEM \
  Copernicus_DSM_COG_10_N02_00_W078_00_DEM \
  Copernicus_DSM_COG_10_N03_00_W079_00_DEM \
  Copernicus_DSM_COG_10_N03_00_W078_00_DEM; do
  curl -sL "https://copernicus-dem-30m.s3.amazonaws.com/${t}/${t}.tif" \
    -o "$WORK/dem_cont/${t}.tif"
done
```

### Paso 1 · Detectar retícula y alinear el DEM al escaneo (sin deformar la tinta)

La tinta del escaneo **nunca se remuestrea ni se binariza**. En lugar de deformar la carta hacia el DEM, se proyecta el DEM hacia los píxeles exactos del escaneo:

- `01_detectar_reticula.py` localiza meridianos y paralelos por mediana vertical/horizontal (robusta frente a rótulos) para inspeccionar los cruces y la rotación del escaneo (~0,25°).
- `02_construir_dem.py` repite la detección, ajusta una transformación afín independiente para el recuadro de Galápagos (**RMSE = 2,17 px**, ~0,18 km) y para el mapa principal (**RMSE = 1,56 px**, ~0,13 km), y genera `z_gal.npy`, `z_cont.npy`, `registro.json`, `dem_info.json` y una vista de verificación `control_registro.jpg`.
- **Corrección local suave en Galápagos:** las cartas de 1927 arrastran corrimientos históricos pre-GPS (p. ej. **Española ~4 km al sur** y **Santa Fe ~3 km al sur**). `02_construir_dem.py` aplica desplazamientos gaussianos suaves solo sobre el muestreo del DEM en Galápagos para que las calderas y costas encajen dentro del dibujo litográfico. El continente encaja directamente con la transformación afín.

```sh
P=geodatos/.venv/bin/python

# Opcional: volcar los cruces detectados para inspección
$P -I arte-mapas/litografia-a-color/01_detectar_reticula.py \
  "$WORK/fuente/ags1927_full.jpg" "$WORK/trabajo/reticula.json"

# Construir DEM a escala 0.5 (4416 × 3876 px, 169,95 m/px)
/usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
  $P -I arte-mapas/litografia-a-color/02_construir_dem.py \
  "$WORK/fuente/ags1927_full.jpg" \
  geodatos/descargas/dem \
  "$WORK/dem_cont" \
  "$WORK/trabajo" \
  0.5
```

### Paso 2 · Renderizar el relieve en Blender 5.3 Cycles (dos pases lineales de 16 bits)

`03_relieve_blender.py` construye una malla ortográfica cenital con material mate puro, aplica *resolution bumping* gaussiano por FFT (atenúa rugosidad fina de lava y bosque preservando volcanes y cordilleras) y renderiza dos pases separados en **PNG lineal de 16 bits (`Raw`, exposición 0)**: `_sol.png` y `_cielo.png`.

La exageración se pasa por separado para Galápagos (volcanes de hasta ~1692 m en el recuadro) y el continente (Andes hasta ~5733 m en Cayambe), evitando que la cordillera aplaste el relieve de las islas.

```sh
B="/usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup"

# v2 (recomendada): sol rasante 310°, elevación 14°, disco 2,8°, sombra larga y natural
$B -P arte-mapas/litografia-a-color/03_relieve_blender.py -- \
  '{"z_gal":"'"$WORK"'/trabajo/z_gal.npy","z_cont":"'"$WORK"'/trabajo/z_cont.npy","salida":"'"$WORK"'/trabajo/luz_v2","m_px":169.95419847328245,"sub":2,"exag_gal":9.0,"exag_cont":2.8,"azimut":310,"elevacion":14,"diametro_sol":2.8,"muestras":48,"bump":0.40,"sigma_m":1400}'
```

Parámetros comparados:

| Variante | Azimut / elev. | Disco solar | `exag_gal` / `exag_cont` | `bump` | Notas |
|---|---|---|---|---|---|
| `v1` | 315° / 18° | 3,5° | 8,0 / 3,2 | 0,45 | Muy escultórica; el brillo cálido (`0,65`) lava algo el terracota en los Andes soleados. |
| **`v2` (recomendada)** | **310° / 14°** | **2,8°** | **9,0 / 2,8** | **0,40** | Sombra larga y suave; conserva rico y saturado el terracota original de los Andes. |

### Paso 3 · Componer en luz lineal y verificar al 100 % y 300 %

`04_componer.py` convierte la carta a luz lineal (`sRGB ↔ linear`), remuestrea **solo los pases de luz** (bicúbico suave, nunca la tinta), normaliza percentiles de forma independiente para Galápagos y el continente, multiplica por una sombra sepia cálida, deja el mar plano con sombras arrojadas translúcidas y conserva intactos (fuera de los dos marcos) la cartela, leyendas, escalas, diagrama de fiabilidad y barra de colores.

Ejemplo de `comp_v2.json`:

```json
{
  "carta": "trabajo_ags1927/fuente/ags1927_full.jpg",
  "registro": "trabajo_ags1927/trabajo/registro.json",
  "z_gal": "trabajo_ags1927/trabajo/z_gal.npy",
  "z_cont": "trabajo_ags1927/trabajo/z_cont.npy",
  "sol": "trabajo_ags1927/trabajo/luz_v2_sol.png",
  "cielo": "trabajo_ags1927/trabajo/luz_v2_cielo.png",
  "emblema_svg": "<ENTREGAS>/carta-galapagos/emblema-art-galapagos.svg",
  "salida_dir": "trabajo_ags1927/avances",
  "nombre_vista": "02-ags1927-luz-rasante-14g.png",
  "dpi_recorte": 300,
  "recortes": true,
  "sufijo_recortes": "-v2",
  "opciones": {
    "cielo_peso": 0.46,
    "tono": "0.24,0.80,1.06",
    "sombra_mar": 0.45,
    "luz_calida": 0.25,
    "tinte": "0.34,0.19,0.10",
    "luz_color": "1.00,0.90,0.72"
  }
}
```

```sh
/usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
  $P -I arte-mapas/litografia-a-color/04_componer.py "$WORK/trabajo/comp_v2.json"
```

Salidas:
- Vista completa de **2000 × 1413 px** (`02-ags1927-luz-rasante-14g.png`).
- Tres recortes reales de **1500 × 1000 px al 100 % de A1 horizontal (300 ppp)**:
  - `recorte-100-tinta-y-relieve-isabela-v2.png` (Fernandina, Isabela, Santiago, Rábida, Pinzón).
  - `recorte-100-relieve-andes-esmeraldas-v2.png` (Esmeraldas, Cayapas, Lachas, Toisán, Piñán, Cotacachi).
  - `recorte-100-texto-pequeno-leyenda-v2.png` (pie de copyright 1927, escalas y *Relative Reliability*).

## 4. Tamaños de impresión y ppp reales

La hoja completa mide **8833 × 7751 px** (1,14:1) y va centrada sin recortar ni deformar en serie A horizontal (márgenes de 18 mm arriba, 24 mm a los lados y 32 mm abajo para emblema y pie).

| Tamaño | Lámina (mm) | Tamaño de la carta (mm) | ppp reales del escaneo | Recomendación |
|---|---|---|---|---|
| A0 horizontal | 1189 × 841 | ~892 × 783 | ~251 ppp | Justo en el límite |
| **A1 horizontal** | **841 × 594** | **~620 × 544** | **362 ppp** *(escala 0,8289)* | **Recomendado** |
| A2 horizontal | 594 × 420 | ~437 × 384 | ~512 ppp | Posible; texto fino muy pequeño |
| A3 horizontal | 420 × 297 | ~309 × 271 | ~725 ppp | No recomendado (rótulos diminutos) |

## 5. Revisión y próximos pasos para la fase final

- Revisado al **100 % y al 300 %**: la tinta original, la trama litográfica diagonal, las calderas de Fernandina/Isabela y la letra mínima de *Relative Reliability* se leen nítidas, sin bordes dentados ni parches.
- Para la fase final de imprenta / restauración archivística (por ejemplo siguiendo el flujo de `restaurar_ags1948.py`):
  1. Intentar descargar el maestro `.jp2` sin compresión de UWM (`id/4991`), limpiar el sello `MAP ROOM COPY` y anotaciones a lápiz del margen crema, desrotar e igualar el papel cálido conservando los colores de 1927.
  2. Renderizar el relieve con `sub=1` (4416 × 3876 px) o por teselas y bajar `luz_calida` a `0,08–0,12` en los Andes para no velar el trazo negro en las crestas más altas.
  3. Sustituir las fuentes del sistema del pie por fuentes **SIL OFL 1.1** y exportar TIFF sin pérdida (más máster de 16 bits), JPEG q95+ 4:4:4 línea base y PDF envolvente exacto en mm con perfil sRGB incrustado.

Los escaneos, DEM descargados, matrices `.npy` y renders temporales no se suben al repositorio (ver `.gitignore`).
