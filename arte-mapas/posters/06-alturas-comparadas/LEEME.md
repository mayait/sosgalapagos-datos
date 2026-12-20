# 06 · Alturas comparadas

Las cumbres de Galápagos puestas en fila, como los cuadros de «alturas comparadas» de los atlas del siglo XIX: 29 cimas a una misma escala, del volcán Wolf (1707 m) a Plaza Sur (25 m). Cada perfil es el del volcán real, visto en horizontal desde un rumbo elegido y ajustado en vertical a su altura publicada. No hay ningún monte inventado.

## Estado y formatos

- **terminada**. A 600 ppp; ya en main.

Los archivos no van a git: están en la carpeta de entregas, en `posters/06-alturas-comparadas/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `v1-macizo-vertical` | A0 | JPEG, PDF, TIFF | 13245 × 18725 px, 400 ppp |
| `v1-macizo-vertical` | A1 | JPEG, PDF, TIFF | 14032 × 19867 px, 600 ppp |
| `v2-cordillera-horizontal` | A0 | JPEG, PDF, TIFF | 18725 × 13245 px, 400 ppp |
| `v2-cordillera-horizontal` | A1 | JPEG, PDF, TIFF | 19867 × 14032 px, 600 ppp |
| `v3-solo-tinta` | A1 | JPEG, PDF, TIFF | 9355 × 13245 px, 400 ppp |
| `v3-solo-tinta` | A2 | JPEG, PDF, TIFF | 9922 × 14032 px, 600 ppp |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.

## Las versiones

| Versión | Qué es |
|---|---|
| **v1 · Macizo coloreado a mano** (la principal) | A1 vertical. Las altas al fondo, los islotes delante. Tinta sepia y cuatro lavados: oliva, ocre, rosa tierra y azul. |
| **v2 · Cordillera en fila** | A1 horizontal. De mayor a menor, de izquierda a derecha. El cielo que queda libre lleva el título y la lista, como en la lámina de Thomson. |
| **v3 · Solo tinta** | A2 vertical, con otra composición. Sin color: trama más cerrada, cielo rayado a buril y la huella de la plancha en el papel. |

## Decisiones

- **Anchura reducida**: a 1/14 en v1 y v3, y a 1/18 en v2 (29 cumbres en fila no caben a 1/14). Es igual para todas las de una lámina y lo dice el pie. Por eso los volcanes se ven empinados y los islotes, como agujas.
- **Qué es dato y qué es dibujo.** Son datos la silueta (ajustada en vertical a la altura publicada), las crestas interiores, la dirección de los trazos y la ladera en sombra (luz desde la izquierda). Son dibujo los colores, el borde del lavado, el mar, el cielo, las aves y el barco. Los colores solo separan un monte de otro; no significan nada más.
- **Los seis volcanes de Isabela** se separaron por las cuencas del relieve. Donde un volcán se une al vecino, ese corte se dejó detrás o tapado por otro monte.
- **El barco** mide 30 m de la línea de agua al tope, a la escala de las alturas. Las aves no están a escala, y el pie lo dice.
- **La garúa**: la nubecita de la escala marca unos 400 m, el borde inferior de la capa de niebla en la ladera de barlovento de Santa Cruz según [Pryet y otros, 2012](https://doi.org/10.1016/j.agrformet.2012.03.018), *Agricultural and Forest Meteorology*. Vale para esa ladera, no para todo el archipiélago.

## Las alturas

La lámina rotula las alturas **publicadas** (decisión de Julián, 20-dic-2026), no las medidas en el relieve. Cada perfil se estira o se encoge en vertical hasta su cifra, así que el dibujo, la escala y la lista dicen lo mismo. La forma sigue siendo la del Copernicus.

| N.º | Cumbre | Copernicus (m) | SRTM (m) | Publicada, en la lámina (m) | Fuente | Otras publicadas (m) | Ajuste vertical |
|---|---|---|---|---|---|---|---|
| 1 | Volcán Wolf, Isabela | 1705 | 1707 | **1707** | FCD | 1710 (GVP); 1707 (JR, W) | 0 % |
| 2 | Cerro Azul, Isabela | 1674 | 1678 | **1640** | GVP | ≈ 1689 (FCD); 1640 (OSM) | −2 % |
| 3 | La Cumbre, Fernandina | 1474 | 1481 | **1476** | GVP | 1494 (FCD, JR, W) | 0 % |
| 4 | Volcán Darwin, Isabela | 1401 | 1409 | **1330** | GVP | 1330 (OSM) | −5 % |
| 5 | Volcán Alcedo, Isabela | 1173 | 1176 | **1130** | GVP | 1130 (OSM) | −4 % |
| 6 | Sierra Negra, Isabela | 1132 | 1132 | **1124** | GVP | — | −1 % |
| 7 | Isla Santiago | 908 | 909 | **920** | GVP | 920 (FCD); 906 (JR); 907 (W) | +1 % |
| 8 | Cerro Crocker, Santa Cruz | 861 | 863 | **864** | GVP | 870 (FCD); 864 (JR, W) | 0 % |
| 9 | Volcán Ecuador, Isabela | 894 | 894 | **790** | GVP | 790 (OSM) | −12 % |
| 10 | Cerro San Joaquín, San Cristóbal | 724 | 720 | **730** | FCD | 707 (GVP); 716 (JR); 896 (W) | +1 % |
| 11 | Cerro Pajas, Floreana | 573 | 568 | **640** | GVP | 550 (FCD); 640 (JR, W) | +12 % |
| 12 | Isla Pinta | 639 | 634 | **635** | FCD | 729 (GVP); 777 (JR); 850 (W); 636 (OSM) | −1 % |
| 13 | Isla Pinzón | 453 | 455 | **458** | GVP | 435 (FCD); 458 (JR, W) | +1 % |
| 14 | Isla Marchena | 340 | 337 | **343** | GVP | 340 (FCD); 343 (JR, W); 337 (OSM) | +1 % |
| 15 | Isla Rábida | 357 | 353 | **340** | FCD | 338 (GVP); 367 (JR, W) | −5 % |
| 16 | Isla Santa Fe | 268 | 266 | **255** | FCD | 200 (GVP); 259 (JR, W) | −5 % |
| 17 | Isla Española | 215 | 211 | **220** | FCD | 198 (JR); 206 (W) | +2 % |
| 18 | Cuatro Hermanos, el del sur | 181 | 183 | **≈ 180** | Sin cifra publicada fiable: medida | — | −1 % |
| 19 | Cuatro Hermanos, el del centro | 152 | 145 | **≈ 150** | Sin cifra publicada fiable: medida | — | −1 % |
| 20 | Daphne Mayor | 108 | 100 | **120** | FCD | 119 (JR); 120 (OSM) | +11 % |
| 21 | Isla Bartolomé | 104 | 102 | **114** | FCD | 109 (JR); 114 (W) | +10 % |
| 22 | Isla Baltra | 65 | 71 | **100** | FCD | 346 (JR, errónea); 100 (W) | +54 % |
| 23 | Islote Cowley | 76 | 70 | **≈ 80** | Sin cifra publicada fiable: medida | 47 (Wikidata, cargada por un robot) | +5 % |
| 24 | Isla Genovesa | 76 | 204 (error) | **76** | FCD | 64 (GVP); 76 (JR, W); 77 (OSM) | 0 % |
| 25 | Islote Edén | 89 | 85 | **71** | JR | — | −20 % |
| 26 | Islote Gardner, junto a Española | 55 | 54 | **49** | JR | 47 (W) | −11 % |
| 27 | Sombrero Chino | 42 | 43 | **≈ 40** | Sin cifra publicada fiable: medida | ≈ 52 (dos páginas de viajes, sin origen) | −5 % |
| 28 | Seymour Norte | 34 | 37 | **30** | FCD | 147 (JR, errónea); 28 (W) | −12 % |
| 29 | Plaza Sur | 15 | 18 | **25** | FCD | 94 (JR, errónea); 23 (W) | +67 % |

**Fuentes de las cifras**

- **GVP**: Smithsonian Institution, [Global Volcanism Program](https://volcano.si.edu/), base *Volcanoes of the World*. Catálogo científico.
- **FCD**: Fundación Charles Darwin, [*Galápagos, nuestras islas*](https://www.darwinfoundation.org/en/documents/49/fcd_ea_1994_galapagosnuestrasislas.pdf), 1994, «altura máxima» de cada isla (edición con autorización IGM-9404007). Da como aproximadas las de Daphne Mayor, Baltra, Seymour Norte, Plaza Sur y Genovesa.
- **JR**: Johnson y Raven, 1973, *Science* 179: 893–895, leído en la [copia de sus datos](http://www.stat.nthu.edu.tw/~swcheng/Teaching/stat5410/data/gala.data), no en el artículo.
- Solo para comparar: **W**, Wikipedia; **OSM**, OpenStreetMap.

**Cómo se eligió.** Primero el GVP. Se cambió por la FCD cuando ninguna otra publicación repetía la cifra del GVP y la de la FCD quedaba más cerca del relieve medido: Wolf, San Cristóbal, Pinta, Rábida, Santa Fe y Genovesa. Las islas que no están en el GVP van con la FCD y, si tampoco están ahí, con Johnson y Raven (Edén y Gardner).

**Sin cifra publicada fiable (cuatro)**: los dos Cuatro Hermanos, Cowley y Sombrero Chino. Llevan la medida en el Copernicus más 2,5 m (el modelo queda de 2 a 3 m bajo las cotas del IGM), redondeada a la decena, y en la lista van con «≈».

**Dónde más se aparta lo publicado de lo medido.** En nueve cumbres el perfil se movió alrededor de un 10 % o más: Baltra y Plaza Sur crecen más de la mitad; Pajas, Daphne Mayor y Bartolomé, entre un 10 y un 12 %; el volcán Ecuador, Edén, Gardner y Seymour Norte se encogen entre un 11 y un 20 %. En el volcán Ecuador (790 frente a 894) y el Darwin (1330 frente a 1401) los dos modelos del relieve coinciden entre sí y no con la cifra publicada; conviene saberlo si alguien pregunta.

**Islas Wolf y Darwin: siguen fuera.** Hay altura publicada (253 y 168 m), pero el Copernicus les da 131 y 82 m: son paredes tan estrechas que un modelo de 30 m no las resuelve. Habría que estirarlas al doble y la silueta no sería la suya. Por lo mismo faltan Tortuga, León Dormido, Gardner por Floreana, Caldwell, Enderby, Campeón y Daphne Menor.

## Tamaños

| Versión | Tamaño | Papel y color en el PDF | TIFF y JPEG | Texto mínimo | Archivo en `master/` |
|---|---|---|---|---|---|
| v1 | **A1, 594 × 841 mm (recomendado)** | 600 ppp | 600 ppp | 6,6 pt | `v1-macizo-vertical_A1` |
| v1 | A0, 841 × 1189 mm | 424 ppp | 400 ppp | 9,3 pt | `v1-macizo-vertical_A0` |
| v2 | **A1, 841 × 594 mm (recomendado)** | 600 ppp | 600 ppp | 6,6 pt | `v2-cordillera-horizontal_A1` |
| v2 | A0, 1189 × 841 mm | 424 ppp | 400 ppp | 9,3 pt | `v2-cordillera-horizontal_A0` |
| v3 | **A2, 420 × 594 mm (recomendado)** | 600 ppp | 600 ppp | 6 pt | `v3-solo-tinta_A2` |
| v3 | A1, 594 × 841 mm | 424 ppp | 400 ppp | 8,5 pt | `v3-solo-tinta_A1` |

**Qué mandar a la imprenta**: el PDF `_con-sangre.pdf`. La línea y la letra son vectoriales, así que salen a la resolución de la máquina. Lleva 5 mm de papel fuera del corte (7 mm en el tamaño mayor), con la caja de corte marcada en el archivo.

- `.pdf`: lo mismo, a tamaño exacto y sin sangre.
- `.tif` (LZW, sin pérdida) y `.jpg` (calidad 96, 4:4:4, sacado del TIFF): a tamaño exacto, para quien no acepte PDF.
- **Color**: todo va en sRGB, declarado dentro de cada archivo. No hay CMYK: la conversión depende de la máquina y del papel, y la hace la imprenta con su perfil. Conviene pedir una prueba de color.

No hay A3 (ni A2 de v1 y v2): los créditos bajarían de 5 pt.

Las manchas del lavado y del papel se calculan en una malla de 0,15 mm y se amplían; el grano se añade a la resolución final. Es suave a propósito: lo nítido es la línea.

## Referencias

- [John Thomson, 1824](https://commons.wikimedia.org/wiki/File:1824_-_John_Thomson_-_Table_of_the_Comparative_Heights_of_the_Principal_Mountains_of_the_World.jpg): la fila de mayor a menor, la lista en el cielo libre, los rasgos de pluma y el mar al pie.
- [Anthony Finley, 1829](https://commons.wikimedia.org/wiki/File:Table_of_the_Comparative_Heights_of_the_Principal_Mountains_%26c_in_the_World.jpg): el macizo vertical, las escalas en tiras de color, los lavados planos y la lista numerada.

Solo se miraron. En la lámina no hay ni un píxel de ellas (el escaneo de Thomson viene de la colección David Rumsey).

## Fuentes

| Fuente | Uso | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|---|
| Copernicus DEM GLO-30 | Todo el relieve | Licencia Copernicus, gratuita | Sí, con atribución | «Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved» (en el pie) |
| SRTM de 1″ (NASA), por las teselas abiertas de AWS | Solo para comprobar alturas; no se dibuja | Dominio público | Sí | No la exige |
| Smithsonian GVP; Fundación Charles Darwin, 1994; Johnson y Raven, 1973 | Solo las cifras de altura | Las obras tienen sus propios derechos | Sí: se usan datos sueltos (una cifra por cumbre), no sus textos, mapas ni tablas | Se citan en el pie |
| OpenStreetMap y Wikipedia | Solo para comprobar nombres y alturas; no se dibuja nada suyo | ODbL y CC BY-SA | No se usan en la lámina | No hace falta en el pie |
| Bodoni Moda, Old Standard TT, Pinyon Script | Tipografía | SIL OFL 1.1 | Sí | No la exige en la lámina; las licencias van con las fuentes |
| Emblema de Art Galápagos | Pie | Propio | Sí | — |

## Cómo se rehace

```
geodatos/.venv/bin/python arte-mapas/posters/06-alturas-comparadas/lamina.py      # los PDF (--borrador para probar)
geodatos/.venv/bin/python arte-mapas/posters/06-alturas-comparadas/master.py      # TIFF, JPEG, vistas y recortes
```

`relieve.py` calcula las vistas, `grabado.py` las convierte en trazos, `lavado.py` pinta el color, `adornos.py` dibuja el mar, el barco y las aves, y `versiones.py` guarda las tres composiciones. Las teselas del Copernicus se buscan en `DEM_GLO30`.
