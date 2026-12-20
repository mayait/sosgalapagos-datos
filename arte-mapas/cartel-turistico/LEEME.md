# Cartel turístico de época · Galápagos con la isla en relieve

Colección «Art Galápagos». Carteles en el género de los carteles turísticos litográficos de
principios del siglo XX: tintas planas, tipografía grande de época y la isla protagonista en
relieve 3D (Blender), saliendo del papel con su sombra. Las islas vecinas quedan planas. Formato
vertical 50 × 70 cm; vistas previas de 1429 × 2000 px.

## Estado y formatos

- **falta el final**. A imprenta el de Isabela 1905.

Los archivos no van a git: están en la carpeta de entregas, en `versiones-opus/cartel-turistico/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

Todavía no hay archivos finales con nombre de tamaño (solo avances).

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Versiones | `cartel.py`: `VERSIONES` |
| Datos | variables `DEM_DIR` y `COSTA_OSM` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- la tabla de fuentes no tiene la columna «¿Permite venta?» con la atribución exacta de cada una: falta revisarla.
- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Versiones

| | Protagonista | Época y tipografía | Paleta |
|---|---|---|---|
| **v1** `v1-isabela-fernandina-1905.png` | Isabela y Fernandina. «ISABELA» enorme que la isla tapa en parte; línea equinoccial por el volcán Wolf; travesía en lancha a Puerto Ayora y crucero por el oeste | 1905, art nouveau: Smythe, Federant, League Gothic, IM Fell, Jost | la de la referencia: mar celeste, tierra crema y ocre, rojo de ruta |
| **v2** `v2-santa-cruz-1930.png` | Santa Cruz, con Baltra, Pinzón, Santa Fe y Rábida planas; carretera de Itabaca a Puerto Ayora y travesías a Isabela, San Cristóbal y Floreana | 1930, art déco: Limelight, Big Shoulders Display, Poiret One, Josefin Sans | mar turquesa con abanico de rayos, coral y oro |
| **v3** `v3-archipielago-1890.png` | El archipiélago entero en relieve, con las travesías entre los cuatro puertos habitados y la salida «al continente» | 1890, tipos de madera: Ultra, Alfa Slab One, Rokkitt, Playfair SC, IM Fell; líneas de agua de grabado alrededor de las costas | papel ocre, mar verde gris, bermellón |

Los textos son verdad para Galápagos y van sin precios, empresas ni caza. «A mil kilómetros del
continente» es la distancia aproximada de Guayaquil a las islas. Las cotas son las conocidas:
Wolf 1707 m, Cerro Azul 1640 m, La Cumbre 1476 m, Darwin 1330 m, Alcedo 1130 m, Sierra Negra
1124 m, Ecuador 790 m, Cerro Crocker 864 m.

**Recomiendo la v1.** Es la que mejor cumple el género de la referencia: el título enorme bajo la
isla, rutas rojas y textos montados sobre el mar. Además Isabela da el relieve más dramático, con
seis calderas y la línea equinoccial que la cruza. La v3 es la más «de colección» y la que mejor se
lee de lejos. La v2 es la más gráfica, pero el relieve de Santa Cruz es más suave y su ladera sur
queda algo oscura.

## Relieve: técnica y parámetros

Es la técnica de Huffman, con la receta del banco de relieve de la colección.

- **Modelo:** Copernicus GLO-30 recortado con la costa de OSM. Se le aplica *resolution bumping* (Patterson): `z = g + b·(z − g)`, con `g` gaussiano de σ = 1,2 km.
- **Escena:** la isla se levanta sobre un zócalo y el mar es el plano z = 0 (el papel), así que la sombra cae sobre el mar. Cámara ortográfica cenital.
- **Render:** Cycles con GPU Metal, en dos pases (sol solo y cielo blanco solo).
- **Mezcla en tierra:** cada pase se divide por su mediana en tierra. Después se aplica la curva de tono por percentiles: 5 % → 0,14, 50 % → 0,64 y 95 % → 1,04.
- **Color:** la sombra se tiñe de sepia rojizo (0,32 0,19 0,11). La piel de la isla lleva tintas hipsométricas en pardos y ocres.
- **El mar:** se normaliza con el papel plano y no se aclara por rebote.

| | Exageración | Sol (azimut / altura / disco) | Bumping | Zócalo | Malla (vértices de ancho) | Mezcla sol/cielo | Curva |
|---|---|---|---|---|---|---|---|
| v1 | 5× | 315° / 22° / 3° | 0,8 | 1,0 km | 1988 (≈ 100 m) | 65/35 | 0,14 · 0,64 · 1,04 |
| v2 | 3,5× | 315° / 28° / 3° | 0,55 | 0,45 km | 1988 (≈ 40 m) | 65/35 | 0,26 · 0,70 · 1,05 |
| v3 | 5× | 315° / 24° / 3° | 0,5 | 0,8 km | 1626 (≈ 180 m) | 55/45 | 0,14 · 0,64 · 1,04 |

Qué se probó:
- Con 8× o el sol a 20° la isla parece una maqueta.
- En Santa Cruz, a 5×, la cumbre echa sobre la ladera sur una sombra que parece una mancha. Por eso v2 baja a 3,5×.
- El sol del noreste de la referencia se cambió por el del noroeste, que lee mejor las calderas.

## Reproducir

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # o el .venv de geodatos
DEM_DIR=<teselas Copernicus_DSM_COG_10_*_DEM.tif> COSTA_OSM=<costa.json de Overpass> \
  .venv/bin/python -I cartel.py [v1 v2 v3]          # salida/ ; ESCALA=… cambia el tamaño
```

- **Fuentes tipográficas:** se bajan de `github.com/google/fonts` a `trabajo/fuentes/` (ver la lista de arriba).
- **Datos:** `costa.json` es la respuesta de Overpass a `way["natural"="coastline"](-1.7,-92.3,1.9,-89.0); out geom;`.
- **Blender:** corre sin ventana y en cola con `lockf` sobre `/tmp/art-galapagos-blender.lock`, con `-t 4`. Los renders se guardan en caché en `trabajo/render/`.
- **Emblema:** `emblema.svg` es el emblema de Art Galápagos. Se rasteriza con `rsvg-convert`.
- **Qué no va a git:** `trabajo/`, `salida/` y los PNG.

## Fuentes y licencias

- Relieve: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo el programa COPERNICUS por la Unión Europea y la ESA. Uso libre con atribución.
- Costa: © colaboradores de OpenStreetMap, ODbL 1.0.
- Tipografías: SIL Open Font License 1.1 (Smythe, Federant, League Gothic, IM Fell, Jost, Josefin Sans, Limelight, Big Shoulders Display, Poiret One, Alfa Slab One, Rokkitt, Playfair Display SC). Ultra va bajo Apache 2.0.
- Los créditos de los datos van impresos en el pie de cada cartel, fuera del marco.
- Código: Apache 2.0. Diseño de los carteles: CC BY 4.0, Art Galápagos.

## Para el render final (impresión 50 × 70 cm a 300 ppp = 5906 × 8268 px)

- `ESCALA=2.756`. Todo está escrito en unidades del cartel, así que tipografía y trazos escalan solos.
- **Relieve a resolución completa (30 m):**
  - en Isabela son unos 6700 vértices de ancho, unos 45 M de vértices;
  - conviene recortar la rejilla a la caja de la isla (el mar es plano) o renderizar por teselas;
  - subir a 128–256 muestras.
- **Revisar a tamaño real:**
  - que los rótulos no pisen el relieve;
  - el grosor de las líneas de agua (v3);
  - el cuerpo de los créditos.
- **Envejecido:** su grano está pensado para la vista previa. A tamaño de imprenta hay que escalar el ruido fino o bajarlo.
