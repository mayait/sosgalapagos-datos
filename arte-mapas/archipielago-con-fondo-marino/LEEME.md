# Art Galápagos · El archipiélago con su fondo marino (AGS 1927, Hoja N.A-17)

Familia 2 («Relieve moderno sobre carta antigua»). Referencia directa: *Hawaiian Islands 1971 Shaded Relief Map* (Muir Way).

## Qué es la pieza

La hoja histórica **South America 1:1,000,000 · Sheet N.A-17 · Rio Mira – Islas Galápagos** (American Geographical Society of New York, edición provisional de **1927**, impresa por A. Hoen & Co., Baltimore), enriquecida con sombreado físico renderizado en **Blender Cycles** a partir de datos modernos de elevación terrestre (**Copernicus DEM GLO-30**) y batimetría (**GMRT** y **GEBCO 2026**).

- **La carta no se deforma:** ambos paneles (el recuadro *Archipiélago de Galápagos (Colón)* y el panel principal *Río Mira – Esmeraldas / Colombia*) se calibran por separado mediante rectas ajustadas a sus meridianos y paralelos impresos (error RMS ≈ 0,0011°–0,0016°, ~120–180 m). El relieve y la batimetría se deforman hacia la carta, dejando intactos tipografía, retícula, márgenes, escalas, leyenda y marcas originales.
- **Tinta sin umbral duro:** en la edición sin color (`33889`), la tinta se separa dividiendo suavemente por el tono del papel crema y multiplicando sobre la paleta cromática; se conservan todos los grises de borde y antialiasing del escaneo.
- **Transición tierra-mar continua:** la elevación terrestre (`exag_land = 4,6`) y la batimetría (`exag_sea = 2,9` con compresión suave de fosas profundas) se funden en una superficie continua en Blender, sin paredes artificiales en los marcos ni escalones duros en la costa. La luz viene del noroeste (315°, elevación 26°, disco solar suave de 4°) en dos pases lineales de 16 bits (`_sol.png` y `_cielo.png`).

> **Nota sobre la extensión oceánica:** en la hoja `N.A-17`, el recuadro de Galápagos muestra todo el archipiélago (incluidas **Darwin/Culpepper** y **Wolf/Wenman**), la plataforma de Galápagos y los montes submarinos cercanos; el panel principal muestra **Isla Malpelo**, la dorsal de Malpelo, el flanco norte de la cordillera de Carnegie, la fosa de Ecuador-Colombia y los Andes occidentales. El tramo medio de las cordilleras de Carnegie (al sur de 0°, 89°–81° W) y de Cocos (89°–84° W) cae en el salto de longitud entre ambos paneles de la hoja original de 1927.

## Vistas entregadas (`avances/`)

| Archivo | Fuente | Tratamiento | Tamaño máx. a ≥ 250 ppp |
|---|---|---|---|
| `01-ags1927-muirway-azul.png` (**recomendada**) | AGS 1927 sin color (`33889`, **11 881 × 10 615 px**) | Paleta batimétrica azul estilo Muir Way + tintas hipsométricas cálidas fieles a la leyenda de 1927 + relieve Blender Cycles | **A0 horizontal** (~360 ppp) · A1 (~515 ppp) |
| `02-ags1927-litografia-color.png` | AGS 1927 color (`4991`, **8 833 × 7 751 px**) | Litografía original de 1927 preservada + lavado batimétrico azul-verde suave + relieve Blender Cycles | **A0 horizontal** (~263 ppp) · A1 (~376 ppp) |
| `03-encuadre-archipielago-recuadro.png` | Recorte del recuadro Galápagos (`33889`, **~5 405 × 6 260 px**) | Encuadre alternativo centrado exclusivamente en Galápagos (con marco de doble línea y ticks) | **A2 vertical** (~345 ppp) *(en A1 bajaría a ~220 ppp)* |
| `recorte-100-01-isabela-fernandina.png` | `33889` nativo (1500 × 1000 px) | Recorte 1:1 del escaneo: calderas de Wolf, Darwin y Fernandina, *Bahía de Banks* y *Estrecho de Bolívar* | — |
| `recorte-100-02-centro-sondajes.png` | `33889` nativo (1500 × 1000 px) | Recorte 1:1 del escaneo: Santiago, Santa Cruz, Baltra, Seymour, Rábida y sondas marinas | — |
| `recorte-100-03-darwin-wolf-tinta.png` | `33889` nativo (1500 × 1000 px) | Recorte 1:1 del escaneo: Darwin (*Culpepper*), Wolf (*Wenman*) y esquina del marco graduado | — |

## Fuentes, licencias y uso comercial

| Recurso | Institución / Origen | Licencia | ¿Permite venta? | Atribución en el pie |
|---|---|---|---|---|
| **AGS *South America 1:1,000,000, Sheet N.A-17 · Rio Mira – Islas Galápagos*** (`33889` y `4991`, **1927**) | American Geographical Society of New York / AGSL, UWM Libraries | **Dominio público en EE. UU.** (publicado en 1927; venció el 1 ene 2023) | **Sí** *(verificar fuera de EE. UU. si aplica)* | American Geographical Society N.A-17, 1927 (Dominio público en EE. UU., AGSL/UWM) |
| **Copernicus DEM GLO-30** (`N01_W092`, `N01_W093` de `nursehound` + resto en `geodatos/descargas/dem/`) | ESA / Unión Europea | Libre con atribución | **Sí** | © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión Europea y la ESA |
| **GMRT** (`archipielago.tif` y `gmrt_main_panel.tif`) | Lamont-Doherty Earth Observatory | **CC BY 4.0** | **Sí** | Ryan, W. B. F. et al. (2009), GMRT, Lamont-Doherty Earth Observatory (CC BY 4.0) |
| **GEBCO 2026** (`gebco_2026.nc`) | GEBCO Compilation Group | **Dominio público** | **Sí** | GEBCO Compilation Group (2026) GEBCO 2026 Grid |
| **Emblema Art Galápagos** (`emblema-art-galapagos.svg`) | Propio | Propio | **Sí** | — |
| **Tipografías** (`Jost`, `Old Standard`, `Cormorant Garamond`) | Google Fonts | **SIL OFL 1.1** | **Sí** | — |

Detalle completo de los 14 candidatos evaluados y descartados en [`FUENTES.md`](FUENTES.md).

## Revisión al 100 % y al 300 %

- **Tinta y tipografía (100 % y 300 %):** nítidas y continuas en los tres recortes (`Cabo Berkeley`, `Estrecho de Bolívar`, `Bahía de Banks`, `ISLA SANTIAGO`, sondas `1235`, `1939`, `2981`, `1615`, `2323`). Sin borde dentado, sin umbral duro y sin artefactos en la unión de los cuatro cuadrantes IIIF.
- **Marco graduado (100 %):** en `01` y `03`, el enmascarado interior de `33889` deja completamente limpios en crema los cuatro bordes graduados (`92°`, `a`–`h`, `I`–`VI`).
- **Alineación histórica (100 % y 300 %):** las costas principales encajan bien sobre la retícula de 1927; se aprecian pequeños desfases cartográficos propios del levantamiento de época (~1–1,5 km en el cráter de Wolf, *Cabo Berkeley* y *Rábida*).
- **Relieve en vista previa (300 %):** en esta fase la malla de Blender corre a `2400 px` de lado mayor; al 300 % se nota un leve suavizado en montes submarinos pequeños y en la transición de color de la costa. En la fase final de impresión se renderiza por teselas a resolución completa.

## Qué falta para la fase final

1. **Decisión de Julián:** elegir entre `01` (recomendada, azul Muir Way + hoja entera), `02` (litografía original) o `03` (solo recuadro Galápagos, A2).
2. **Sello moderno en el margen blanco inferior:** decidir si se conserva el sello `MAP ROOM COPY` y anotaciones a lápiz (`agsmap 030136`, `AGS / AMS 1927*`) del margen exterior (nunca tocan el mapa) o si se limpian discretamente para la edición de galería.
3. **Render Blender final por teselas** (resolución completa, 64–128 muestras) y exportación de **TIFF (máster 16 bits + 8 bits), JPEG 4:4:4 (q≥95) y PDF** conforme a `FORMATOS.md` (con la atribución completa de Copernicus y GMRT en el pie).
4. **Pulir borde izquierdo del recuadro en `02` (`color` 4991)** si Julián elige la edición litográfica original.

## Reproducir

```sh
PY=/Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python
$PY -I 00_descargar.py
$PY -I 01_preparar_relieve.py uncolored 2400
$PY -I 01_preparar_relieve.py color 2400
/usr/bin/lockf -k /tmp/art-galapagos-blender.lock nice -n 10 /Applications/Blender.app/Contents/MacOS/Blender \
  -b --factory-startup -t 4 -P 02_relieve_blender.py -- \
  trabajo/uncolored/z_sheet_2400.npy trabajo/uncolored/mask_gal_2400.npy trabajo/uncolored/mask_main_2400.npy trabajo/uncolored/luz_2400 319.0 4.6 2.9 315 26 32 4.0
$PY -I 03_componer.py uncolored muirway avances/01-ags1927-muirway-azul.png 2000 2400
$PY -I 04_recortes_100.py uncolored muirway avances 2400
```

---
Código: Apache 2.0 · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya.
