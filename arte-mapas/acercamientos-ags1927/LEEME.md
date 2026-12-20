# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).

# Acercamientos artísticos AGS 1927 con relieve (`acercamientos-ags1927`)

Guía completa y guiones reproducibles para componer láminas artísticas de acercamiento —un **cuadríptico A2 de colección** con barra hipsométrica e índice sinóptico reales de 1927, y **láminas individuales A4/A3** en marco doble litográfico y en margen de museo contemporáneo— a partir de la litografía **American Geographical Society of New York, *Rio Mira – Islas Galápagos* (N.A-17, 1927)** y relieve moderno (**Copernicus DEM GLO-30** en **Blender 5.3 Cycles**).

## Estado y formatos

- **sin revisar**. No lo encargué yo.

Los archivos no van a git: están en la carpeta de entregas, en `relieve-sobre-carta/acercamientos-ags1927/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

Todavía no hay archivos finales con nombre de tamaño (solo avances).

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## 1. Dependencias y fuentes

- Insumos previos producidos por [`arte-mapas/litografia-a-color/`](../litografia-a-color/) (`ags1927_full.jpg`, `z_gal.npy`, `z_cont.npy`, `registro.json`). Ver sus fuentes y licencias completas en [`../litografia-a-color/FUENTES.md`](../litografia-a-color/FUENTES.md).
- Python geográfico: `geodatos/.venv/bin/python` (`numpy`, `pillow`, `scipy`).
- **Blender 5.3** detrás de `/usr/bin/lockf -k /tmp/art-galapagos-blender.lock` con `-t 4`.
- `rsvg-convert` para el emblema `emblema-art-galapagos.svg`.
- **Tipografías SIL OFL 1.1** (uso comercial permitido): `PT Serif`, `PT Serif Caption` y `PT Sans`.

| Recurso | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|
| *Rio Mira – Islas Galápagos* N.A-17 (1927, 8833 × 7751 px) | Dominio público en EE. UU. | **Sí** | American Geographical Society of New York / UWM Libraries, AGSL (`id/4991`) |
| Copernicus DEM GLO-30 | Libre con atribución (UE / ESA) | **Sí** | Copernicus DEM GLO-30 (© DLR/Airbus, UE/ESA) |
| `PT Serif`, `PT Serif Caption`, `PT Sans` | SIL OFL 1.1 | **Sí** | — |
| `emblema-art-galapagos.svg` | Propio | **Sí** | Art Galápagos |

## 2. Cómo se hace todo (paso a paso)

### Archivos
- `01_render_relieve_zonas.py`: renderiza en Blender 5.3 Cycles dos pases lineales de 16 bits (`_sol.png` y `_cielo.png`) por caja geográfica (`caja` en coordenadas de `z_gal.npy` / `z_cont.npy`, escala 0.5 = **169,95 m/px** con `sub=1`, 4× más detalle que el render de hoja entera).
- `02_componer_acercamientos.py`: compone en luz lineal (`sRGB ↔ linear`, **sin binarizar** la tinta original) el cuadríptico A2 y las láminas individuales en estilo `doble` (marco clásico litográfico) o `museo` (margen contemporáneo), dibuja la barra gráfica real en kilómetros (`84,977 m/px` en el ecuador), exporta vistas de máximo 2000 px, 4 recortes reales `1500 × 1000 px` al 100 % y `metricas_composiciones.json`.
- `config_coleccion.json`: definición declarativa de las 8 composiciones, sus cajas exactas sobre `ags1927_full.jpg`, parámetros de luz/color y recortes de inspección al 100 %.

### Ejecución

```sh
B="/usr/bin/lockf -k /tmp/art-galapagos-blender.lock nice -n 10 /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup"
P=geodatos/.venv/bin/python

# 1. Pases de relieve sub=1 para Galápagos y Costa/Andes del Norte
#    (nota: comprobar `uptime` antes; si load 1 min > 12, esperar)
$B -P arte-mapas/acercamientos-ags1927/01_render_relieve_zonas.py -- \
  '{"z_gal":"<trabajo>/z_gal.npy","z_cont":"<trabajo>/z_cont.npy","salida":"<scratch>/relieve_gal_sub1","m_px":169.95419847328245,"sub":1,"caja":[380,910,2295,2700],"exag_gal":9.0,"exag_cont":0.0,"azimut":310,"elevacion":14.5,"diametro_sol":2.6,"muestras":56,"bump":0.55,"sigma_m":900}'

$B -P arte-mapas/acercamientos-ags1927/01_render_relieve_zonas.py -- \
  '{"z_gal":"<trabajo>/z_gal.npy","z_cont":"<trabajo>/z_cont.npy","salida":"<scratch>/relieve_andes_sub1","m_px":169.95419847328245,"sub":1,"caja":[2520,1700,4210,2890],"exag_gal":0.0,"exag_cont":2.9,"azimut":310,"elevacion":14.5,"diametro_sol":2.7,"muestras":56,"bump":0.55,"sigma_m":950}'

# 2. Componer las 8 láminas de vista previa (≤2000 px) y los 4 recortes al 100 %
#    (las rutas de config_coleccion.json usan ${ENTREGAS} y ${ARTE_TRABAJO}: exporta esas dos variables antes)
/usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
  $P -I arte-mapas/acercamientos-ags1927/02_componer_acercamientos.py \
  arte-mapas/acercamientos-ags1927/config_coleccion.json
```

## 3. Composiciones y ppp reales del escaneo

| Archivo | Contenido | Tamaño A | Mapa impreso (mm) | **ppp reales** |
|---|---|---|---|---|
| `01-coleccion-cuadriptico-a2.png` | **Cuadríptico** (*Volcanes del Oeste*, *Centrales y Orientales*, *Islas del Norte*, *Costa y Andes*) + barra hipsométrica e índice sinóptico reales de 1927 | A2 horizontal | 4 paneles | **211–374** *(I: 328 · II: 335 · III: 211 · IV: 374)* |
| `02-volcanes-del-oeste-clasico.png` | Fernandina, Roca Redonda, Isabela entera, Santiago, Rábida y Pinzón (**marco doble**) | A4 horizontal | 183,6 × 159,9 | **302** |
| `03-isabela-y-fernandina-vertical.png` | Isabela y Fernandina en **vertical** (Roca Redonda a Cabo Rosa, Tortuga, Crossman) | A4 vertical | 178,0 × 211,2 | **260** |
| `04-islas-centrales-y-orientales.png` | Santiago, Santa Cruz, Santa Fe, Floreana, San Cristóbal y Española | A3 horizontal | 299,9 × 243,0 | **203** *(A4: ~287)* |
| `05-islas-del-norte.png` | Pinta, Marchena y Genovesa (`sombra_mar=0,24`) | A4 horizontal | 231,6 × 157,0 | **197** *(A4 con margen amplio: 250)* |
| `06-costa-y-andes-del-norte.png` | Esmeraldas, Ancón de Sardinas, Río Mira, Cayapas, Lachas, Toisán, Piñán, Cotacachi e Imbabura | A3 horizontal | 359,2 × 244,0 | **226** *(250 con margen museo)* |
| `07-volcanes-del-oeste-margen-museo.png` | Comparativa de `02` en **margen de museo contemporáneo** | A4 horizontal | 174,3 × 152,0 | **318** |
| `08-panoramica-pinta-a-santa-cruz.png` | **Panorámica sin islas cortadas**: Pinta, Marchena, Genovesa, Fernandina, Isabela, Santiago, Santa Cruz y Santa Fe | A3 horizontal | 289,1 × 244,0 | **271** |

## 4. Auditoría visual al 100 % y 300 % y próximos pasos

Recortes reales de `1500 × 1000 px`: `recorte-100-tinta-y-relieve-fernandina.png`, `recorte-100-relieve-andes-cotacachi.png`, `recorte-100-islas-del-norte-marchena.png` y `recorte-100-texto-pie-y-barra-hipso.png`.

- **Tinta y trama:** contorno, hachures de caldera, cursivas azules y trama diagonal original limpios y suaves al 300 %, sin binarizar ni halos.
- **Relieve `sub=1`:** calderas y cañones continuos, sin facetado de malla.
- **Tipografía:** `PT Serif` y `PT Serif Caption` (≥ 5,0 pt) nítidas sin escalones.
- **Ajuste recomendado antes de imprimir:** en el zoom 300 % de `C. Cotacachi`, `luz_calida = 0,22` aclara levemente el trazo negro en la cresta soleada; bajar a `0,08–0,12` en los Andes al exportar los másters finales (**TIFF 16 bits + TIFF 8 bits LZW + JPEG q95+ 4:4:4 línea base + PDF exacto en mm**).

Los escaneos, matrices `.npy`, renders y vistas PNG no se versionan en git (ver `.gitignore`).
