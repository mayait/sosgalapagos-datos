# Art Galápagos · mapas históricos con relieve

Cartas antiguas reales de Galápagos con el relieve moderno debajo. Es el género de los *vintage relief maps*: se georreferencia la carta, se renderiza el relieve en Blender con cámara cenital y sol bajo, y la luz se multiplica sobre la carta. El papel, los rótulos y los márgenes quedan planos e intactos.

Todo lo de esta pieza vive en esta carpeta y no depende del resto del repositorio. Los escaneos, el relieve y los renders no se suben (ver `.gitignore`); los guiones los rehacen.

## Estado y formatos

- **falta el final**. A imprenta la de 1908.

Los archivos no van a git: están en la carpeta de entregas, en `versiones-opus/mapa-historico/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

Todavía no hay archivos finales con nombre de tamaño (solo avances).

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- la tabla de fuentes no tiene la columna «¿Permite venta?» con la atribución exacta de cada una: falta revisarla.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Versiones (vista previa, 2000 px como máximo)

| | Carta | Cómo se monta el relieve |
|---|---|---|
| v1 | Carta hidrográfica de EE. UU. n.º 1798, 1908, encuadre del archipiélago | La carta se ajusta a la geografía real |
| v2 | La misma, con curva de tono suave | Igual que v1 |
| v3 | La misma, hoja entera dentro del marco grabado | Igual que v1 |
| v4 | Colnett, *Chart of the Galapagos* (1798, correcciones de 1832) | El relieve se deforma hacia la carta, isla por isla |
| v5 | Vandermaelen, *Océanique n.º 17 · Iles Galapagos* (Bruselas, 1827) | El relieve se deforma hacia la carta, isla por isla |

**Recomendación: v1.**
- Es la que mejor sostiene el género. La carta de 1908 ya dibuja bien las islas, así que el relieve real cae dentro de las costas grabadas y se lee como un mapa honesto.
- Tiene la resolución más alta de las tres fuentes: 18 611 px, buena para imprimir grande.

**Segunda: v5.** Es la más bella como objeto: el verde iluminado a mano con el relieve encima es muy decorativo. Pero las islas son pequeñas en la lámina y su forma es la de Colnett.

**v4** es la más «histórica»: el volcán real comprimido en la isla que Colnett dibujó a ojo en 1793. Es una pieza de conversación más que un mapa.

## Fuentes y licencias

| Carta | Enlace | Licencia | Escaneo |
|---|---|---|---|
| US Hydrographic Office, *The Galápagos Islands (belonging to Ecuador): compiled from the latest information*, n.º 1798, Washington, 1908 | https://purl.stanford.edu/xm057sb2070 | Dominio público (Public Domain Mark 1.0, Stanford) | 18 611 × 15 802 px |
| James Colnett, *Chart of the Galapagos, surveyed in the merchant ship Rattler*, Arrowsmith, Londres, 1798; correcciones hasta 1832. Royal Museums Greenwich F0036 | https://commons.wikimedia.org/wiki/File:Chart_of_the_Galapagos,_surveyed_in_the_merchant_ship_Rattler,_and_drawn_by_Capt._James_Colnett,_of_the_Royal_Navy._Corrections_to_1832._RMG_F0036.tiff | Dominio público | 5116 × 6971 px |
| Philippe Vandermaelen, *Atlas universel*, Océanique n.º 17, *Iles Galapagos*, Bruselas, 1827 | https://commons.wikimedia.org/wiki/File:Iles_Galapagos._Oceanique_no._17.jpg | Dominio público | 6945 × 5892 px |
| Relieve: Copernicus DEM GLO-30 | Cubo público `copernicus-dem-30m` (AWS Open Data) | © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, provisto bajo COPERNICUS por la Unión Europea y la ESA. Libre con atribución | 30 m, remuestreado a 60 m para las vistas previas |

**Revisadas y descartadas:**
- *Galapagos Islands, Ecuador, 1891* (expedición del *Albatross*), GeoTIFF de Harvard: la licencia del escaneo es «For educational, non-commercial use only».
- Cartas NGA escaneadas por Land Info en Stanford (p. ej. `bn467nb8822`, levantamiento del USS *Bowditch*, 1942): © Land Info, uso académico interno y redistribución no comercial.
- Carta del Almirantazgo n.º 1375, ediciones de 1841 (FitzRoy) y 1953: las trabajan otros agentes.
- Colnett/Arrowsmith 1798 (Commons): solo en gris y a 2913 px. Se usó la edición de 1832, en color y más grande.
- Carta de Colnett en la Library of Congress: su servidor bloquea las descargas automáticas.

## Método

1. **Relieve** (`guiones/02_dem.py`): mosaico Copernicus de todo el archipiélago, incluidos Darwin y Wolf.
2. **Carta de 1908**, la carta se ajusta al relieve (`guiones/03_georef.py`, `puntos/usho1908.json`):
   - Se detectan solos los 30 cruces de meridianos y paralelos impresos, y se hace un ajuste afín en Mercator: error de 0,0013°, unos 150 m.
   - Puntos de corrección local donde la isla grabada está corrida: Española 4 km y Santa Fe 3 km, con un *thin plate spline* anclado en las islas vecinas.
   - Islotes movidos uno a uno sin deformar a sus vecinos: Pinzón, Rábida, Tortuga y Daphne.
   - Todas las demás islas casan con la retícula sola.
3. **Colnett y Vandermaelen**, el relieve se deforma hacia la carta (`guiones/03c_por_islas.py`):
   - Ningún ajuste global sirve: las islas están corridas 10-20 km, con otra forma y otro tamaño, y San Cristóbal sale en dos piezas en Colnett.
   - Se extrae de la propia carta la tierra dibujada: en Colnett, el contorno grabado cerrado; en Vandermaelen, el verde iluminado a mano.
   - Cada isla dibujada se empareja con su isla real, el recuadro de una se lleva al de la otra y el relieve se recorta a la silueta grabada.
   - Elegí esta dirección, y no deformar la carta hacia la geografía, porque deja intactos el grabado, los rótulos y la retícula. Deformar la carta habría torcido letras y meridianos, que es lo que da valor a la lámina.
   - Lo que se ve es honesto: el volcán real dentro de la costa que imaginó el cartógrafo. La escala de cada isla cambia (por ejemplo, Santa Cruz es 0,43 km/px en Colnett y Santiago 0,19), así que las alturas no son comparables entre islas.
   - En Colnett, la costa sur de Albemarle es punteada (sin levantar) y se completó a mano.
   - Quedan planos, como se imprimieron: Rodondo, Cowley, Crossman, Brattle, Erasmus, Caldwell, Gardner y los demás islotes sin pareja clara. Darwin y Wolf quedan fuera del encuadre de Vandermaelen.
4. **Luz** (`guiones/04_relieve_blender.py`). Sigue la receta del banco de relieve de Art Galápagos:
   - *Resolution bumping* al 50 % (σ = 1,2 km).
   - Exageración vertical **5×**.
   - Sol desde **315° a 25°**, con disco de **3°**.
   - Cycles a 32 muestras con *denoise*, en dos pases (sol y cielo).
   - El mar es plano.
   - Antes probé 8× y 10× con el sol a 25-30°: daba sombras largas y duras sobre el mar. Pasar de 5× empeora; el dramatismo sale de la curva de tono.
5. **Composición** (`guiones/05_componer.py`):
   - Mezcla 55 % sol y 45 % cielo.
   - Curva de tono por percentiles de la tierra: 5 % → 0,14, 50 % → 0,64, 95 % → 1,04. En v2 y v4 es la curva suave: 0,26-0,74 y 0,32-0,76.
   - Sombra sepia rojiza `t = (0,32 0,19 0,11)`.
   - Pie «ART GALÁPAGOS» y fuente fuera de la hoja. Lo impreso en la carta se respeta.

## Reproducir

```sh
PY=<python con numpy, scipy, rasterio, pillow>
# 0. Bajar los tres escaneos (enlaces de la tabla) a descargas/<fuente>/full.*
$PY -I guiones/02_dem.py 2                         # relieve a 2″ (1 para imprenta)
$PY -I guiones/03_georef.py usho1908 4             # 1908 (reducción 4)
$PY -I guiones/03c_por_islas.py colnett1832        # Colnett (reducción 3)
$PY -I guiones/03c_por_islas.py oceanique1827      # Vandermaelen (recorte, reducción 1)
/usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender \
  -b --factory-startup -t 4 -P guiones/04_relieve_blender.py -- trabajo/<fuente>_r<red>_z.npy trabajo/sombras/<nombre> <m_por_px> 5 315 25 32 3 0 0.5
$PY -I guiones/05_componer.py trabajo/<fuente>_r<red>_carta.png trabajo/sombras/<nombre> salida.png z=trabajo/<fuente>_r<red>_z.npy fuentes=<carpeta Jost/Cormorant> [recorte=…] [tono=…] pie="…"
$PY -I guiones/06_hoja_contacto.py hoja.png <fuentes> v1.png "rótulo" …
```

Metros por píxel de la carta: 1908 a reducción 4 → 168; a reducción 8 → 336; Colnett a reducción 3 → 244; Vandermaelen a reducción 1 → 140. Los recortes usados están en el LEEME de la entrega.

## Para el render final

- **Carta de 1908 a resolución completa** (reducción 1, unos 18 600 px):
  - Relieve a 1″.
  - Blender por teselas o con `--px` al tamaño final, a 128 muestras o más.
  - Malla de unos 80 Mpx: conviene teselar o usar un plano con *displacement* en lugar de una malla vértice a vértice.
- **Revisar a ojo los islotes** a resolución completa: a 2000 px no se ven desplazamientos de menos de 1 km.
- **Colnett:** suavizar la sombra que deja la caldera de Fernandina. Probar el corte entre el norte y el sur de Isabela en otra latitud.
- **Vandermaelen:** decidir el encuadre. El recorte parte el rótulo «ILES GALAPAGOS»; la hoja entera lo conserva, pero las islas quedan pequeñas.
- **Emblema:** poner el emblema de Art Galápagos cuando exista. Por ahora el pie es solo texto (fuente Jost, OFL).

---
Código: Apache 2.0 · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya. Las cartas antiguas son de dominio público; el relieve conserva su licencia Copernicus.
