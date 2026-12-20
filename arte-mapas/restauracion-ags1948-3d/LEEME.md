# Ediciones de Relieve 3D y Texturas — *South America 1:1,000,000 · N.A-17 · Río Mira – Islas Galápagos* (AGS, rev. 1948 / © 1949)

Colección **Art Galápagos** · SOS Galápagos · Universidad San Francisco de Quito (USFQ).

Partiendo de la hoja histórica **ya restaurada** (*AGS N.A-17*, maestro oficial `agdm_5009.jp2` sin recompresión JPEG, reutilizando directamente [`restauracion-ags1948/restaurar_ags1948.py`](../restauracion-ags1948/restaurar_ags1948.py): 28 franjas CCD corregidas, 7 sellos/anotaciones retirados, deskew rígido `−0,3385°`, igualación suave de papel), esta entrega añade **relieve 3D exagerado, sombras largas de horizonte, oclusión ambiental / sky-view factor doble escala y micro-texturas reales** de satélite y batimetría multihaz, en **4 coloraciones de galería** y **3 pósters recortados**.

> **Idioma de las láminas:** todos los textos visibles en los pies, subtítulos y emblema (`emblema_en.svg`) de las láminas están **en inglés** para coherencia con la colección internacional.

---

## 1. Motor 3D, exageración escultórica y texturas

Dado que el candado de **Blender Cycles** (`/tmp/art-galapagos-blender.lock`) estuvo ocupado por una cola larga en otro proceso, el sombreado físico se calculó con un **motor analítico multiescala en `numpy` / `scipy`** detrás de `/tmp/art-galapagos-ligero.lock` (`nice -n 10`). Todo el flujo es 100 % reproducible mediante [`generar_relieve_3d.py`](generar_relieve_3d.py) y puede pasarse opcionalmente por Blender Cycles en cuanto el candado quede libre.

### Parámetros físicos y capas de textura
- **Resolución de trabajo del relieve:**
  - **Recuadro *Islas Galápagos*:** malla nativa **1:1** de `3879 × 4499 px` (**`84,9 m/px`**), rango **`−4 116 m .. +1 700 m`** (incluye **Darwin y Wolf**).
  - **Panel principal *Río Mira* (incl. Isla Malpelo y Andes):** malla `0,5×` de `3961 × 2633 px` (**`169,6 m/px`**, sobremuestreando los `~490 m` de GMRT), rango **`−5 283 m .. +5 367 m`**.
- **Exageración 3D cinematográfica (con compresión suave `tanh` para no aplastar extremos a negro):**
  - Tierra: **`exag_land = 6,6`** (compresión progresiva en Andes `> 1 500 m` y en Galápagos `> 1 450 m`).
  - Mar: **`exag_sea = 4,2`** (compresión progresiva en fosa abisal `> 3 000 m`).
- **Iluminación y sombras largas:**
  - Sol rasante del noroeste (**`az = 315°`**, **`el = 21°`**) con **trazado logarítmico de sombras proyectadas por horizonte** (alcance hasta `145 px ≈ 12,3 km` en Galápagos, penumbra suave `5,2°`) más luz de relleno suave a `347° / 38°`.
  - Las sombras se mantienen **luminosas y transparentes** (`mín. 26 %` de aporte directo + relleno hemisférico) para esculpir volcanes y fosas sin volver ilegibles las sondas ni los topónimos.
  - **Oclusión ambiental / Sky-View Factor (SVF):** integral de 8 acimuts (`0°, 45°, …, 315°`) en **dos escalas** (corta para calderas, acantilados y gargantas; larga para valles y la fosa de Ecuador–Colombia).
- **Micro-textura real y conservación de tinta histórica:**
  - **Tierra Galápagos:** derivada direccional NW de alta frecuencia real sobre **Copernicus GLO-30 (~30 m)** (`z − gauss(z, 3,2)`), resaltando coladas, cárcavas y bordes de caldera sin ruido artificial.
  - **Fondo marino:** derivada direccional NW de alta frecuencia real sobre **GMRT (~122 m)**, esculpiendo dorsales, montes submarinos y escarpes.
  - **Transición tierra-mar suave:** mezcla gaussiana `σ = 1,25 px` en la costa (cero escalón duro negro y cero halo blanco).
  - **Preservación de la litografía de 1949:** extracción continua de tinta (**sin umbral duro**) que mantiene nítidos los sondajes, puntos decimales, isobatas, hachures y la trama diagonal litográfica original, más un levísimo grano orgánico de papel algodón (`0,7 %` en edición fiel, `1,5 %` en recoloreadas).

---

## 2. Calibración sub-píxel de ambos paneles (`8770 × 7368 px`)

Se ajustaron rectas afines independientes sobre meridianos y paralelos impresos de ambos paneles y se detectaron los bordes interiores color ↔ banda blanca de ticks mediante [`build_curved_border_poly`](generar_relieve_3d.py), verificados en [`trabajo/check_costa_1948.png`](trabajo/check_costa_1948.png), [`trabajo/check_esquinas_gal.png`](trabajo/check_esquinas_gal.png) y [`trabajo/check_esquinas_main.png`](trabajo/check_esquinas_main.png):

| Panel | Error ajuste afín | Residuos de los 4 bordes interiores | Esquinas calibradas (lon, lat) |
|---|---|---|---|
| **Islas Galápagos** (`3879 × 4499 px`) | `rms = 1,02 px` (`max = 2,21 px`) | `[2,05, 3,67, 1,05, 1,15] px` | `−92,08° .. −89,16° W`, `−1,67° .. +1,75° N` |
| **Panel principal *Río Mira*** | `rms = 4,06 px` (`max = 9,83 px`) | `[1,92, 6,20, 2,50, 2,92] px` | `−84,00° .. −78,00° W`, `0,00° .. +4,00° N` |

*(Los marcos interiores incorporan un resguardo de `1 px` hacia adentro para garantizar **0 píxeles de desborde de color marino hacia las bandas blancas de ticks**.)*

---

## 3. Fuentes, licencias y verificación legal («¿Permite venta?»)

| Recurso | Fuente exacta / identificador | ¿Permite venta? | Atribución / notas |
|---|---|---|---|
| **Mapa histórico y escaneo maestro** | *South America 1:1,000,000 · Sheet N.A-17 · Río Mira – Islas Galápagos* (ed. prov. 1927, rev. X 1948, impreso **`Copyright 1949 by the American Geographical Society of New York`**). Maestro JP2 **`agdm_5009.jp2` (`8880 × 7470 px`)**, AGSL / **UWM Libraries** (`id/5009`, ID digital `am002101`). | **⚠️ Probable dominio público en EE. UU. — CONFIRMAR ANTES DE VENDER** | Ver resumen legal abajo. UWM Libraries pide que el usuario verifique derechos (`uwm.edu/libraries/digital-collections/copyright-digcoll/`). Se atribuye en el pie en inglés. |
| **Relieve terrestre** | **Copernicus GLO-30** (`Copernicus_DSM_COG_10_*` + `COG_30_N01_00_W092/W093` para **Darwin y Wolf**). | **Sí** | Uso comercial permitido con atribución: `Copernicus GLO-30`. |
| **Batimetría principal y alta res.** | **GMRT** (`archipielago.tif` ~122 m + `gmrt_main_panel.tif` ~490 m). | **Sí** | Uso comercial permitido con atribución: `GMRT`. |
| **Batimetría de relleno (márgenes)** | **GEBCO 2026** (`gebco_2026.nc`, dominio público). | **Sí** | Atribuido en pie: `GEBCO 2026`. |
| **Emblema Art Galápagos (en inglés)** | `posters-modernos-galapagos/trabajo/emblema_en.svg` (dibujo propio, SOS Galápagos · USFQ · Julián Maya). | **Sí** (Apache 2.0 / propio) | Vector rasterizado con `rsvg-convert` a la medida exacta de cada pie. |
| **Tipografías del pie** | `Cormorant Garamond SemiBold` y `Jost Light` (`SIL OFL 1.1`). | **Sí** | Uso comercial permitido; no se redistribuyen los archivos de fuente. |

### Estatus legal exacto del mapa base AGS 1948 / © 1949
- **Registro original confirmado:** *Catalog of Copyright Entries*, Third Series, Part 6 (*Maps*), Vol. 3, 1949 — Clase F, **`F6784`**, registrado el **2 de noviembre de 1949** a nombre de *American Geographical Society of New York* (aunque la revisión es `X 1948`, el año impreso de copyright es **1949**).
- **Búsqueda de renovación a los 28 años (1975–1978):** en el texto OCR completo de los volúmenes CCE Part 6 de **1975, 1976, 1977 y 1978** **no se encontró renovación** para `F6784`, `Rio Mira`, `Galápagos`, `N.A-17`, ni para las hojas hermanas registradas en 1949.
- **Conclusión honesta:** la obra **apunta fuertemente a haber pasado al dominio público en EE. UU.** por falta de renovación a finales de 1977. No obstante, como la verificación se hizo sobre OCR (no mediante certificado oficial), **antes de ponerla a la venta conviene confirmarla en `publicrecords.copyright.gov`** (y revisar la normativa aplicable si se vende fuera de EE. UU.).

---

## 4. Las 4 coloraciones y los 3 pósters recortados

### Coloraciones (`avances/`)
- **[`00-comparativa-4-coloraciones.png`](avances/00-comparativa-4-coloraciones.png):** lámina comparativa 2×2.
- **[`01-fiel-1949-relieve3d.png`](avances/01-fiel-1949-relieve3d.png)** (*Original 1949 Edition · 3D Relief*): preserva fielmente los azules suaves, amarillos, ocres y terracotas de 1949 con relieve 3D dramático y sombras sepia/azul pizarra.
- **[`02-muirway-azul-profundo.png`](avances/02-muirway-azul-profundo.png)** (*Deep Pacific Edition · 3D Relief*): estética *Muir Way · Hawaiian Islands 1971* con plataforma aguamarina, cerúleo medio y fosa azul prusia profunda; islas doradas/ocre/terracota que saltan del mar.
- **[`03-sepia-atlas-dorado.png`](avances/03-sepia-atlas-dorado.png)** (*Golden Atlas Edition · 3D Relief*): edición de colección atemporal en pergamino, sepia cálido, oro bruñido y carbón suave.
- **[`04-esmeralda-pacifico.png`](avances/04-esmeralda-pacifico.png)** (*Emerald Pacific Edition · 3D Relief*): batimetría verde-esmeralda/petróleo sereno con laderas volcánicas en salvia, ámbar y siena tostada.

### Pósters recortados (`avances/`)
- **[`05-poster-solo-galapagos-muirway.png`](avances/05-poster-solo-galapagos-muirway.png):** recuadro completo *Islas Galápagos (Archipiélago de Colón)* (`4054 × 4674 px` nativos) con sus 4 bordes graduados intactos, en edición *Deep Pacific*.
- **[`06-poster-isabela-fernandina-3d.png`](avances/06-poster-isabela-fernandina-3d.png):** corazón volcánico (*Fernandina, Wolf, Darwin, Alcedo, Sierra Negra, Cerro Azul y Estrecho de Bolívar*, `1667 × 1934 px` nativos) — la vista más cinematográfica de las calderas Copernicus 30 m.
- **[`07-poster-centro-plataforma-3d.png`](avances/07-poster-centro-plataforma-3d.png):** plataforma central y montes submarinos (*Santiago, Santa Cruz, Baltra, Santa Fe, Floreana, San Cristóbal y Española*, `2479 × 1935 px` nativos).

---

## 5. Tabla de archivos de impresión (`impresion/`)

Todos los archivos cumplen `FORMATOS.md`: **300 ppp escritos en el archivo**, espacio **sRGB ICC incrustado (588 B)**, página **1:√2 exacta en milímetros**, **TIFF sin pérdida (Deflate/zlib + `predictor=True`)**, **JPEG calidad 96, 4:4:4 (`subsampling=0`), línea base (`progressive=0`)** generado directamente desde el TIFF del mismo tamaño, y **PDF de 1 página que envuelve el JPEG sin recomprimir**.

*(Tamaño total de `restauracion-ags1948-3d/`: **`1,9 GB`**; se conservaron **`23 GiB`** libres en disco.)*

| Edición / carpeta | Tamaño | Dim. (mm) | Lienzo (px @ 300 ppp) | **ppp reales nativos** (pliego 1949) | Escala | Pie L1 / L2 (pt) | TIFF 8 bits | JPEG q96 | PDF | Extra |
|---|---|---|---|---|---|---|---|---|---|---|
| `01-fiel-1949-relieve3d/` | **A0** horiz. | `1189 × 841` | `14043 × 9933` | **246,1 ppp** | `1,219×` | `20,4 / 15,1` | `141,9 MB` | `38,6 MB` | `38,6 MB` | Máster **16 bits**: `482,5 MB` |
| `01-fiel-1949-relieve3d/` | **A1** horiz. | `841 × 594` | `9933 × 7016` | **348,5 ppp** | `0,861×` (nativo) | `14,4 / 10,6` | `77,3 MB` | `22,5 MB` | `22,5 MB` | — |
| `01-fiel-1949-relieve3d/` | **A2** horiz. | `594 × 420` | `7016 × 4961` | **492,8 ppp** | `0,609×` (red.) | `10,3 / 7,4` | `41,2 MB` | `13,0 MB` | `13,0 MB` | — |
| `02-muirway-azul-profundo/` | **A0** horiz. | `1189 × 841` | `14043 × 9933` | **246,1 ppp** | `1,219×` | `20,4 / 15,1` | `126,0 MB` | `34,2 MB` | `34,2 MB` | — |
| `02-muirway-azul-profundo/` | **A1** horiz. | `841 × 594` | `9933 × 7016` | **348,5 ppp** | `0,861×` (nativo) | `14,4 / 10,6` | `69,5 MB` | `19,9 MB` | `19,9 MB` | — |
| `02-muirway-azul-profundo/` | **A2** horiz. | `594 × 420` | `7016 × 4961` | **492,8 ppp** | `0,609×` (red.) | `10,3 / 7,4` | `37,6 MB` | `11,5 MB` | `11,5 MB` | — |
| `03-sepia-atlas-dorado/` | **A1** horiz. | `841 × 594` | `9933 × 7016` | **348,5 ppp** | `0,861×` (nativo) | `14,4 / 10,6` | `63,5 MB` | `18,3 MB` | `18,3 MB` | — |
| `03-sepia-atlas-dorado/` | **A2** horiz. | `594 × 420` | `7016 × 4961` | **492,8 ppp** | `0,609×` (red.) | `10,3 / 7,4` | `34,9 MB` | `10,7 MB` | `10,7 MB` | — |
| `04-esmeralda-pacifico/` | **A1** horiz. | `841 × 594` | `9933 × 7016` | **348,5 ppp** | `0,861×` (nativo) | `14,4 / 10,6` | `66,1 MB` | `19,0 MB` | `19,0 MB` | — |
| `04-esmeralda-pacifico/` | **A2** horiz. | `594 × 420` | `7016 × 4961` | **492,8 ppp** | `0,609×` (red.) | `10,3 / 7,4` | `36,1 MB` | `11,0 MB` | `11,0 MB` | — |
| `posters-cortados/` (`solo_galapagos`) | **A2** vert. | `420 × 594` | `4961 × 7016` | **261,9 ppp** | `1,145×` | `13,2 / 9,4` | `36,1 MB` | `10,6 MB` | `10,6 MB` | — |
| `posters-cortados/` (`isabela_fernandina`) | **A2** vert. | `420 × 594` | `4961 × 7016` | **107,7 ppp** *(ver nota)* | `2,785×` | `13,2 / 9,4` | `27,0 MB` | `7,4 MB` | `7,4 MB` | — |

### Recomendación honesta de impresión
- **Hoja completa (máxima nitidez y venta principal):** **`A1 horizontal`** (`348,5 ppp` reales 100 % nativos, sin ampliación).
- **Hoja completa (gran formato de pared):** **`A0 horizontal`** (`246,1 ppp` reales, `1,22×` Lanczos + micro-enfoque selectivo sin halos; ideal a distancia de pared ≥ 60 cm).
- **Solo *Islas Galápagos*:** **`A2 vertical`** (`261,9 ppp` reales, casi nativo 300 ppp, espectacular).
- **Nota honesta sobre `isabela_fernandina` (`A2 vertical`):** el recorte de la hoja de 1949 mide `1667 × 1934 px`, lo que equivale a **`107,7 ppp` nativos** al escalar `2,79×` a A2 (aunque visualmente luce impactante a distancia de pared, si buscas máxima nitidez de cerca con lupa, conviene imprimirlo en **A3/A4** o generar un futuro render vectorial/título propio directo a 300 ppp sobre los datos Copernicus 30 m + GMRT).

---

## 6. Hallazgos de la auditoría visual al 100 % y 300 %

Se abrieron y revisaron con lupa las 4 coloraciones, la comparativa, los 3 pósters cortados y los 3 recortes de auditoría nativa (`1:1` y `300 %` con `NEAREST`):

- **[`auditoria-100-300-isabela.png`](avances/auditoria-100-300-isabela.png)** (`Volcán Wolf`, `Pta. Albemarle`, `C. Marshall`, `2469`, `1799`): caldera, cárcavas radiales y línea de costa espectaculares; texto, curvas de nivel y puntos decimales **nítidos al 300 %**, cero halos y cero bandas.
- **[`auditoria-100-300-costa-sondajes.png`](avances/auditoria-100-300-costa-sondajes.png)** (`1628`, `805`, `500`, `1207`): transición suave y rica en el océano con micro-relieve multihaz real de GMRT (~122 m); **cero bandas**, **sondajes y decimales legibles incluso dentro del cañón submarino**.
- **[`auditoria-100-300-darwin-wolf-borde.png`](avances/auditoria-100-300-darwin-wolf-borde.png)** (`Isla Darwin` + esquina NW):
  - **Marco de ticks NW:** **0 píxeles de desborde de color** hacia la banda blanca graduada en ambas ediciones (`01` y `02`).
  - **Hallazgo menor al 300 % en *Isla Darwin*:** se observa un pequeño halo claro rectangular alrededor de la roca de *Isla Darwin (Culpepper I.)* al 300 % debido a la máscara de roca somera de GMRT (~122 m) y al ligero desplazamiento (~3 px / ~250 m) entre la posición topográfica de 1949 y WGS-84 actual (`Copernicus_DSM_COG_30_N01_00_W092_00` de ~90 m). Al 100 % y en vista de póster (`05-poster-solo-galapagos-muirway.png`) se ve natural y legible.
- **Detalle menor en vistas completas y `07`:**
  - En las esquinas exteriores del **panel principal** (`84° W`, `4° N`, `0°`), el resguardo conservador de `1 px` + leve arco de escaneo deja un filete casi imperceptible (~2–4 px de azul/naranja original sin sombra) justo contra la línea negra interior; **cero desborde hacia los ticks**.
  - En el póster de vista previa [`07-poster-centro-plataforma-3d.png`](avances/07-poster-centro-plataforma-3d.png) entra la estrecha banda graduada derecha (`d`, `e`, `f`), mientras que `05` y `06` (los exportados a `impresion/posters-cortados/`) están perfectamente encuadrados.
- **Textos y glifos:** **0 texto en español** en pies/subtítulos/emblema (todo en inglés), **0 `□`**, emblema vector `emblema_en.svg` nítido en todas las láminas.
- **Verificación de metadatos (`tifffile`, Pillow, `pypdf`):** confirmados `300 ppp`, perfil ICC `sRGB` (`588 B`), compresión TIFF sin pérdida (`Deflate/zlib`, `comp=8`, `uint8` y máster `uint16` en `01` A0), JPEG línea base (`progressive=0`) y `MediaBox` exacto en milímetros (`1189,0 × 841,0 mm` A0, `420,0 × 594,0 mm` A2 vert.).
