# La carta de *La Vénus* (1842) con las islas en relieve

Lámina de Art Galápagos. Una carta francesa grabada en cobre, con las islas levantadas del papel como un gofrado y alumbradas por una ventana.

**La carta.** «Carte d'une partie de l'archipel des Galapagos, levée et dressée en 1838 à bord de la Vénus», de Urbain Dortet de Tessan, ingeniero hidrógrafo de la fragata de Abel du Petit-Thouars. La grabó C. E. Collin, escribió la letra J. M. Hacq y la publicó el Dépôt général de la Marine (París, 1842).

**Por qué funciona.** De Tessan solo achuró las islas que midió él. Albemarle (Isabela), Narborough (Fernandina), James (Santiago) e Indefatigable (Santa Cruz) las tomó de la carta de FitzRoy y las dejó como un contorno punteado, casi vacío. Ese hueco es el que llena el relieve.

## Estado y formatos

- **Terminada.** Las tres versiones van a imprenta (decisión de Julián, 20-dic-2026). Cada tamaño se entrega en TIFF, JPEG y PDF a página exacta. El tamaño mayor de cada versión tiene además su máster de 16 bits.

Los archivos no van a git. Están en la carpeta de entregas, en `disenos/otra-carta-antigua-con-relieve/master/`.

| Versión | Tamaño | Píxeles (300 ppp) | ppp reales del escaneo | TIFF | JPEG | PDF | Máster de 16 bits | Recomendado |
|---|---|---|---|---|---|---|---|---|
| `v1-hoja-entera` | A0 vertical | 9933 × 14 043 | 250 | ✓ | ✓ | ✓ | ✓ | **A0**: es el tamaño de la hoja original |
| `v1-hoja-entera` | A1 vertical | 7016 × 9933 | 354: detalle pleno | ✓ | ✓ | ✓ | — | |
| `v1-hoja-entera` | A2 vertical | 4961 × 7016 | 501: detalle pleno | ✓ | ✓ | ✓ | — | Solo como lámina pequeña (ver abajo) |
| `v2-islas-y-perfiles` | A1 vertical | 7016 × 9933 | 282 | ✓ | ✓ | ✓ | ✓ | **A1** |
| `v2-islas-y-perfiles` | A2 vertical | 4961 × 7016 | 399: detalle pleno | ✓ | ✓ | ✓ | — | |
| `v3-azul-luz-de-tarde` | A2 horizontal | 7016 × 4961 | 299 | ✓ | ✓ | ✓ | ✓ | **A2** |

Nombres: `<versión>_<tamaño>_300ppp.tif` y `.jpg`, `<versión>_<tamaño>.pdf` y `<versión>_<tamaño>_300ppp_16bits.tif`.

- **«ppp reales»** son los píxeles del escaneo por pulgada impresa. Por debajo de 300 (v1 en A0, v2 en A1) el escaneo se amplía un poco. Por encima, se reduce, y el archivo a 300 ppp ya lleva todo el detalle que cabe.
- **No se entregan.** v2 en A0 (199 ppp reales) y v3 en A1 (211): no llegan a 250. Tampoco hay A3: no se pidió.
- **Letra más pequeña.** La del pie mide 13 pt en v1 A0, 6,6 pt en v1 A2 y 7,6 pt en v2 A2. Lo más pequeño del grabado son las cifras de sonda («325»): en v1 A2 tienen 1,3 mm de alto, unos 5 pt. Se leen en el archivo al 100 %, pero en papel quedan justas. Por eso, para leer la carta, v1 va mejor en A1 o en A0.
- **TIFF:** RGB, compresión Deflate, sRGB incrustado y 300 ppp escritos. **JPEG:** calidad 96, 4:4:4, línea base, sacado del TIFF del mismo tamaño. **PDF:** página A exacta que envuelve ese JPEG sin recomprimirlo, en RGB con perfil sRGB (la imprenta convierte a CMYK). **16 bits:** el mismo cálculo guardado sin redondear a 8 bits; difiere del TIFF de 8 bits en un escalón como mucho.
- Los tamaños menores no son una reducción del máster. Cada uno se calcula de nuevo desde el escaneo a su ancho, con la misma composición: todas las medidas de `PAG` escalan juntas y la fibra del papel conserva su tamaño real.
- Revisado el 20-dic-2026 al 100 % y al 300 % en cada tamaño (tinta fina, relieve y texto pequeño), comparando también el JPEG con el TIFF y abriendo el PDF.

## Dónde se cambia lo habitual


| Qué | Dónde |
|---|---|
| Encuadre y lo que entra en cada versión | `04_componer.py`: `PAG` (piezas del escaneo, marco, emblema, pie) |
| Color del papel y de la tinta | `04_componer.py`: `PAG[…]["papel"]` y `["tinta"]` |
| Texto del pie | `04_componer.py`: `CREDITO` |
| Luz en la composición (sol, cielo, brillo de las laderas) | `04_componer.py`: `LUZ` |
| Dirección del sol y exageración del relieve | `02_luz.py`: `L` (y se vuelve a correr) |
| Color del rebote en la sombra | `02_luz.py`: `PAPEL` |
| Tamaño y resolución | `04_componer.py --ancho --ppp --bits`. Los altos exactos de A0, A1 y A2 están en la tabla de `H` |

## Decisiones de Julián

- **20-dic-2026, 10:35.** Las tres versiones van a imprenta: v1 en A0, v2 en A1 y v3 en A2, más los tamaños menores que el escaneo sostenga (v1 en A1 y A2, v2 en A2).
- **19 y 20-dic-2026**, para toda la colección: se vende como arte. Cada tamaño se entrega en TIFF, JPEG y PDF, y siempre queda un máster de alta calidad (`entregas/FORMATOS.md`).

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

## Cómo se rehace

```sh
export DATOS=<carpeta de trabajo>  DEM_DIR=<teselas Copernicus de Galápagos>
# $DATOS/fuentes/venus/plano.tif  el escaneo de Internet Archive en TIFF RGB
# $DATOS/dem/                      teselas N01 W092 y N01 W093 (Darwin y Wolf)
# $DATOS/                          emblema-art-galapagos.svg y CormorantGaramond-Medium.ttf
python -I 01_ajuste.py             # relieve dentro de la costa grabada (costas.json)
python -I 02_luz.py manana; python -I 02_luz.py tarde   # sol, cielo y sombras
python -I 03_tinta.py              # separa tinta y papel
M=<carpeta de entrega>/master
L="/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10"
$L python -I 04_componer.py v1 $M/v1-hoja-entera_A0_300ppp.tif --ancho 9933        # anchos: A0 9933, A1 7016, A2 4961
$L python -I 04_componer.py v1 $M/v1-hoja-entera_A0_300ppp_16bits.tif --ancho 9933 --bits 16
#   y lo mismo con v1 A1 y A2, v2 A1 y A2, v3 A2 (v3 es apaisada: su A2 tiene 7016 de ancho)
python -I 05_entrega.py <carpeta de entrega>   # vistas de 2000 px, recortes y hoja de contacto
python -I 06_imprenta.py $M/*_300ppp.tif       # JPEG y PDF de cada TIFF de 8 bits
```

**Tiempos en el Mac (M-series, 20-dic-2026).** `04_componer.py` tarda 42 s en un A0 y llega a 4,8 GB de memoria; por eso va detrás del candado de memoria. Un A1 o un A2 tarda de 10 a 25 s. Los seis JPEG y PDF de `06_imprenta.py` salen en unos 10 s. Los pasos 1 a 3 no los he vuelto a medir: el más largo es `02_luz.py`, con unos minutos por luz. No descargan nada: el escaneo y las teselas tienen que estar ya en `$DATOS`.

Las texturas de fibra y el grano se generan por código con semilla fija. No se usó ningún generador de imágenes.

---
SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>. Código: Apache 2.0. Textos y composición propios: CC BY 4.0. La carta y el Copernicus conservan su licencia.
