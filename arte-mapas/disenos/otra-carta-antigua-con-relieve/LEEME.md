# La carta de *La Vénus* (1842) con las islas en relieve

Lámina de Art Galápagos. Una carta francesa grabada en cobre, con las islas levantadas del papel como un gofrado y alumbradas por una ventana.

**La carta.** «Carte d'une partie de l'archipel des Galapagos, levée et dressée en 1838 à bord de la Vénus», de Urbain Dortet de Tessan, ingeniero hidrógrafo de la fragata de Abel du Petit-Thouars. La grabó C. E. Collin, escribió la letra J. M. Hacq y la publicó el Dépôt général de la Marine (París, 1842).

**Por qué funciona.** De Tessan solo achuró las islas que midió él. Albemarle (Isabela), Narborough (Fernandina), James (Santiago) e Indefatigable (Santa Cruz) las tomó de la carta de FitzRoy y las dejó como un contorno punteado, casi vacío. Ese hueco es el que llena el relieve.

## Estado y formatos

- **faltan formatos**. Las tres van a imprenta; faltan PDF y tamaños menores.

Los archivos no van a git: están en la carpeta de entregas, en `disenos/otra-carta-antigua-con-relieve/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `v1-hoja-entera` | A0 | JPEG, TIFF | 9933 × 14043 px, 300 ppp |
| `v2-islas-y-perfiles` | A1 | JPEG, TIFF | 7016 × 9933 px, 300 ppp |
| `v3-azul-luz-de-tarde` | A2 | JPEG, TIFF | 7016 × 4961 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Luz de cada versión (mañana, etc.) | `04_componer.py`: `LUZ` |
| Color del papel | `02_luz.py`: `PAPEL` |
| Tamaño y resolución | `04_componer.py --ancho --ppp` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Las tres versiones

| | Qué es | Tinta y luz |
|---|---|---|
| `v1-hoja-entera` | La hoja completa, con su marco, el título, el «Avertissement» y las ocho vistas de costa | Negro del grabado. Sol de la mañana, del noroeste |
| `v2-islas-y-perfiles` | Las islas más grandes en la página y, debajo, las ocho vistas de costa como una lámina de gabinete. Es una composición: el mapa, el título y las vistas son trozos de la misma carta, todos a la misma escala, recolocados. El filete del marco es nuevo | Igual que v1 |
| `v3-azul-luz-de-tarde` | Apaisada, solo el archipiélago, con el título de la carta al pie. También recolocado | Tinta azul de Prusia. Sol más bajo, del oeste-noroeste |

## Lo que conviene saber al mirarla

- **Hay montañas grabadas fuera de su isla, y así está en el original.** De Tessan situó las cumbres con sus propias observaciones y calcó la costa de FitzRoy, que estaba corrida. Por eso el volcán achurado de Narborough asoma al noroeste de la isla, y el «Sommet Nord» cae en el mar al este de Albemarle. El relieve moderno va dentro de la costa punteada.
- **La costa es la de 1842, no la real.** El relieve se estira para caber en ella. Quedan planos los islotes menores.
- **El pico junto a C. Woodford es real:** un cono de 257 m del Copernicus.
- **Barrington** (Santa Fe) aparece dos veces en la carta, achurada y punteada. El relieve va en la achurada.
- Se taparon con papel vecino las marcas de la biblioteca: dos sellos, un número de inventario y anotaciones a lápiz. El ancla del Dépôt de la Marine se conserva en v1 porque es de la edición de 1842.
- **La mancha tenue junto al borde izquierdo del mapa** es una calca de tinta del propio ejemplar. La dejé.
- Alturas exageradas 4,8 veces (4,4 en v3).

## Fuentes

| Fuente | Enlace | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|---|
| Carta de *La Vénus*, 1842. Escaneo de la Bibliothèque Sainte-Geneviève, FOL LA ROQ 1494 NOR, 8837 × 12 496 px | https://archive.org/details/FOLLAROQ1494NOR | Public Domain Mark 1.0; «domaine public», puesta por la propia biblioteca | **Sí** (ver nota) | Bibliothèque Sainte-Geneviève, París, FOL LA ROQ 1494 NOR |
| Copernicus DEM GLO-30 | https://registry.opendata.aws/copernicus-dem/ | Licencia Copernicus | **Sí**, con atribución | © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto por COPERNICUS para la Unión Europea y la ESA; todos los derechos reservados |
| Cormorant Garamond (pie) | https://github.com/CatharsisFonts/Cormorant | SIL OFL 1.1 | **Sí** | No la exige |
| Emblema de Art Galápagos | propio | propio | **Sí** | — |

Las atribuciones de la carta y de Copernicus ya van en el pie de cada lámina.

**Nota sobre la biblioteca.** La obra y el archivo están marcados como dominio público por la misma biblioteca. Aparte, su [servicio de reproducción de pago](https://www.bsg.univ-paris3.fr/iguana/www.main.cls?surl=repro_doc_patrimonial) pide autorización previa para el uso público de las copias que encarga ese servicio. Entiendo que no alcanza a este archivo, pero no lo he confirmado con ellos. Un correo de cortesía antes de vender lo despejaría.

## Cartas que descarté

| Carta | Motivo |
|---|---|
| Teodoro Wolf, 1892 (recuadro de Galápagos, UWM `agdm/35820`) | La segunda mejor, muy bella: ocre sobre mar verde. El recuadro mide unos 3900 × 3400 px y no llega a A2 a 250 ppp |
| Vacas Galindo, *Mapa Geográfico-Histórico*, 1906 (Wikimedia Commons, CC0, 18 751 × 16 495 px) | El recuadro de Galápagos ocupa menos de una sexta parte del ancho |
| *Albatross*, 1891 (Harvard) | El GeoTIFF es «solo uso educativo, no comercial». La lámina del *Bulletin MCZ* (4368 × 2912 px) se queda en A3 |
| Atlas del siglo XIX con Galápagos (Migeon, Flemming, Letts, Colton) | Los escaneos grandes que encontré son de David Rumsey, CC BY-NC |
| Academia de Ciencias de California, 1905-1906 | No encontré un mapa general a buen tamaño |

**No comprobadas:** Petermanns Mitteilungen y el Depósito Hidrográfico de Madrid, porque no di con un escaneo. La Biblioteca del Congreso rechaza las consultas automáticas.

## Referencias

- Relieve sobre carta antigua, familia 2 del tablero de referencias de Art Galápagos (`versiones-modernas/referencias/TABLERO.md`).
- Método: pull requests [#158](https://github.com/mayait/sosgalapagos-datos/pull/158), [#162](https://github.com/mayait/sosgalapagos-datos/pull/162) y [#165](https://github.com/mayait/sosgalapagos-datos/pull/165).
- La escena de luz (papel mate, sol ancho, cielo de estudio) y la idea de la fibra parten de `carta-1953-relieve/luz-fisica`, de otra sesión de Art Galápagos. Aquí la luz no se calcula con Blender sino con numpy (`02_luz.py`). La comparé con un render de Blender del grupo central, con los mismos parámetros: correlación de 0,98 en el sol y 0,89 en el cielo.

## Tamaños

| Versión | Tamaño del máster | Píxeles | ppp reales del escaneo | Archivo (`.tif` y `.jpg`) |
|---|---|---|---|---|
| v1 | A0 vertical, 300 ppp | 9933 × 14 043 | **250** (A1: 354; A2: 500) | `master/v1-hoja-entera_A0_300ppp` |
| v2 | A1 vertical, 300 ppp | 7016 × 9933 | **282** (A2: 399; A0: 199, no recomendado) | `master/v2-islas-y-perfiles_A1_300ppp` |
| v3 | A2 horizontal, 300 ppp | 7016 × 4961 | **299** (A1: 211, no recomendado) | `master/v3-azul-luz-de-tarde_A2_300ppp` |

Los másteres están a 300 ppp, pero el detalle de la carta es el de la columna «ppp reales»: en v1 y v2 el escaneo se amplió un poco. **Solo v1 llega al objetivo de A0.**

## Cómo se rehace

```sh
export DATOS=<carpeta de trabajo>  DEM_DIR=<teselas Copernicus de Galápagos>
# $DATOS/fuentes/venus/plano.tif  el escaneo de Internet Archive en TIFF RGB
# $DATOS/dem/                      teselas N01 W092 y N01 W093 (Darwin y Wolf)
# $DATOS/                          emblema-art-galapagos.svg y CormorantGaramond-Medium.ttf
python -I 01_ajuste.py             # relieve dentro de la costa grabada (costas.json)
python -I 02_luz.py manana; python -I 02_luz.py tarde   # sol, cielo y sombras
python -I 03_tinta.py              # separa tinta y papel
python -I 04_componer.py v1 v1.tif --ancho 9933     # A0 (v2: 7016, A1; v3: 7016, A2)
python -I 05_entrega.py <carpeta>  # JPEG, vistas, recortes y hoja de contacto
```

Las texturas de fibra y el grano se generan por código con semilla fija. No se usó ningún generador de imágenes.

---
SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>. Código: Apache 2.0. Textos y composición propios: CC BY 4.0. La carta y el Copernicus conservan su licencia.
