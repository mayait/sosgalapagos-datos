# La carta de 1953 con relieve en tinta de época

Carta n.º 1375 del Almirantazgo, «Archipiélago de Colón (Galapagos Islands)», 1953, con las islas achuradas como en un grabado y, en la versión principal, levantadas del papel. No usa Blender ni generadores de imagen: es un cálculo con numpy, scipy y numba.

## Estado y formatos

- **terminada**. Se ofrecen todos los tamaños.

Los archivos no van a git: están en la carpeta de entregas, en `carta-1953-relieve/tinta-de-epoca/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `carta-1953-levantado-cercano` | A0 | JPEG, PDF, TIFF, TIFF 16 bits | 14043 × 9933 px, 300 ppp |
| `carta-1953-levantado-cercano` | A1 | JPEG, PDF, TIFF | 9933 × 7016 px, 300 ppp |
| `carta-1953-levantado-cercano` | A2 | JPEG, PDF, TIFF | 7016 × 4961 px, 300 ppp |
| `carta-1953-levantado-cercano` | A3 | JPEG, PDF, TIFF | 4961 × 3508 px, 300 ppp |
| `carta-1953-levantado-entera` | A0 | JPEG, PDF, TIFF, TIFF 16 bits | 9933 × 14043 px, 300 ppp |
| `carta-1953-levantado-entera` | A1 | JPEG, PDF, TIFF | 7016 × 9933 px, 300 ppp |
| `carta-1953-levantado-entera` | A2 | JPEG, PDF, TIFF | 4961 × 7016 px, 300 ppp |
| `carta-1953-levantado-entera` | A3 | JPEG, PDF, TIFF | 3508 × 4961 px, 300 ppp |
| `carta-1953-tinta-cercano` | A0 | JPEG, PDF, TIFF, TIFF 16 bits | 14043 × 9933 px, 300 ppp |
| `carta-1953-tinta-cercano` | A1 | JPEG, PDF, TIFF | 9933 × 7016 px, 300 ppp |
| `carta-1953-tinta-cercano` | A2 | JPEG, PDF, TIFF | 7016 × 4961 px, 300 ppp |
| `carta-1953-tinta-cercano` | A3 | JPEG, PDF, TIFF | 4961 × 3508 px, 300 ppp |
| `carta-1953-tinta-entera` | A0 | JPEG, PDF, TIFF, TIFF 16 bits | 9933 × 14043 px, 300 ppp |
| `carta-1953-tinta-entera` | A1 | JPEG, PDF, TIFF | 7016 × 9933 px, 300 ppp |
| `carta-1953-tinta-entera` | A2 | JPEG, PDF, TIFF | 4961 × 7016 px, 300 ppp |
| `carta-1953-tinta-entera` | A3 | JPEG, PDF, TIFF | 3508 × 4961 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Zona sombreada y exageración | `01_sombreado.py`: `ZONA`, `EXAG_PAPEL` |
| Colores de sombra, verde y papel | `02_tinta.py`: `SOMBRA`, `VERDE`, `PAPEL`, `SOMBRA_PAPEL`, `GRANO` |
| Encuadre y escala de la lámina | `03_laminas.py`: `CARTA`, `ESC_ENTERA` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Archivos de imprenta (carpeta `final/`)

> **Antes de vender, confirmar los derechos de la hoja.** La edición es de 1953, pero este ejemplar se imprimió con correcciones hasta **1979**: lo dice su pie («Small corrections 1954 … 1979») y en el mapa hay notas como «Rep.ᵈ (1969)» y «(1977)». También lleva «Crown Copyright Reserved». Wikimedia Commons lo da por dominio público (PD-UKGov) con la fecha de 1953. Esa regla cuenta 50 años desde la publicación: la edición de 1953 la cumple, pero para lo añadido en 1979 el plazo llegaría a finales de 2029. Conviene consultarlo con la Oficina Hidrográfica del Reino Unido (UKHO) o buscar un ejemplar con correcciones anteriores a 1976. Los pies ya dicen «con correcciones hasta 1979».

Cuatro piezas: `carta-1953-levantado-entera`, `carta-1953-tinta-entera`, `carta-1953-levantado-cercano` y `carta-1953-tinta-cercano`. De cada una, en A0, A1, A2 y A3:

| Archivo | Qué es |
|---|---|
| `<pieza>_A1_300ppp.tif` | Para imprenta: TIFF de 8 bits sin pérdida (LZW), sRGB incrustado |
| `<pieza>_A1_300ppp.jpg` | JPEG de calidad 96, 4:4:4, línea base, sacado de ese TIFF |
| `<pieza>_A1.pdf` | Página exacta en milímetros, con ese mismo JPEG dentro, sin recomprimir |
| `<pieza>_A0_300ppp_16bit.tif` | Máster de 16 bits por canal, solo en A0 |

Todos los archivos están a 300 ppp. «ppp reales» es el detalle que aporta el escaneo a ese tamaño; el achurado, el grano y los textos del margen se dibujan de nuevo para cada hoja, así que siempre son nativos. El cuerpo de las sondas se calcula con la altura medida de sus cifras (unos 19 px en el escaneo); las advertencias del título miden lo mismo que las sondas de la lámina entera en los dos encuadres (≈ 5 pt en A1, 3,5 en A2).

**Lámina entera, vertical** (levantado y tinta)

| Tamaño | Hoja | Píxeles | ppp reales | Sondas | Recomendación |
|---|---|---|---|---|---|
| A0 | 841 × 1189 mm | 9933 × 14043 | 285 | ≈ 7 pt | **Recomendado** |
| A1 | 594 × 841 mm | 7016 × 9933 | 404 | ≈ 5 pt | Sí; es el mínimo con las sondas legibles |
| A2 | 420 × 594 mm | 4961 × 7016 | 572 | ≈ 3,5 pt | Solo decorativo: se leen islas y título, las sondas cuestan |
| A3 | 297 × 420 mm | 3508 × 4961 | 808 | ≈ 2,5 pt | **No recomendado:** sondas y advertencias piden lupa |

**Encuadre cercano, horizontal** (levantado y tinta)

| Tamaño | Hoja | Píxeles | ppp reales | Sondas | Recomendación |
|---|---|---|---|---|---|
| A0 | 1189 × 841 mm | 14043 × 9933 | 183 | ≈ 11 pt | Para ver desde un metro o más; de cerca la tinta de 1953 se ve blanda |
| A1 | 841 × 594 mm | 9933 × 7016 | 259 | ≈ 8 pt | **Recomendado:** nítido de cerca y todo se lee |
| A2 | 594 × 420 mm | 7016 × 4961 | 366 | ≈ 5,5 pt | Sí; es el mínimo con las sondas legibles (las advertencias del título ya cuestan) |
| A3 | 420 × 297 mm | 4961 × 3508 | 518 | ≈ 4 pt | Decorativo: se leen las islas, no las sondas a simple vista |

- **Dónde deja de ser nítido el encuadre cercano:** en A0. Hasta A1 aguanta de cerca. En A0 se afiló el borde de la tinta sin inventar trazos, pero el escaneo no da más.
- **El A3:** nítido, pero demasiado pequeño para leer las sondas en ninguno de los dos encuadres. Si se vende uno, que sea el cercano, como pieza decorativa. El pie sí se lee: nunca baja de 6,5 pt.
- **Cambios frente a los A0 de `avances/`:** el marco derecho de la lámina entera salía cortado, porque la carta está algo girada en el escaneo; ahora se ve completo. Se tapó un número a lápiz que lo cruzaba. Los A0 buenos son los de `final/`.

Se revisó un recorte al 100 % y al 300 % de cada pieza y tamaño, y se comprobaron medidas, perfil, resolución y el JPEG de cada PDF, byte a byte.

## Qué cambió y por qué se ve más natural

- **La tierra tiene achurado.** Son líneas continuas que bajan por la máxima pendiente, en hileras, trazadas una a una a 0,47 mm de distancia (hasta 0,36 mm en los tamaños pequeños). Cuanto más fuerte la ladera, más gruesa la línea; en lo llano el papel queda en blanco. Es lo que da textura a la carta de FitzRoy.
- **El papel está levantado** (versión «levantada»). Las islas suben con un hombro redondo en la costa, como un gofrado, y las alumbra una ventana ancha al noroeste, no un foco. La misma luz despierta la fibra del papel.
- **No hay sombra arrojada sobre el mar.** Solo queda una penumbra de pocos píxeles al pie de la costa.
- **El fondo de las islas no es un relleno.** Es el ocre impreso en 1953, más lavado en alto y al sol, con el grano del papel y un oliva muy suave en la franja media y alta.
- **Todo se dibuja al tamaño de impresión** (300 ppp): las líneas y el grano no se amplían nunca.
- **La tinta y el relieve se detienen en la costa dibujada en 1953,** no en la de hoy.
- **La letra manda.** Alrededor de rótulos y cotas la línea adelgaza y la sombra se aclara. El escaneo estaba sobreexpuesto: se le devuelve algo de tono al papel y de negro a la tinta, en proporción a la que ya había.

No se usó el pase de luz de `luz-fisica`: sigue la costa actual, deja escalones fuera de la costa de 1953 y arroja sombra sobre el mar. La luz de aquí se calcula en `01_sombreado.py`.

## Qué archivo es cada uno (carpeta `avances/`)

| Archivos | Qué son |
|---|---|
| `10`, `11` | **Versión principal, con el papel levantado:** lámina entera y encuadre cercano |
| `12`, `13` | Las mismas, solo con la tinta |
| `20`–`23` y `30`–`33` | Recortes de 1500 × 1000 px al 100 % del A0, con levantado y sin él |
| `40`–`42` | Comparación de tres columnas: vista previa anterior, esta versión y FitzRoy |
| `50`–`52` | Solo tinta junto a papel levantado |
| `01`–`09` | Primer avance, a lápiz litográfico (guion en el commit `935d3585`) |
| `masteres/` | A0 a 300 ppp de cada lámina: TIFF sin pérdida (LZW, 8 bits) y JPEG de calidad 95 |

## Los dos encuadres

| Archivo | Encuadre | Escala sobre el escaneo | ppp reales en A0 |
|---|---|---|---|
| `10` y `12` | Carta general completa, A0 vertical | 1,05 | 285 |
| `11` y `13` | Islas y rosa de los vientos, A0 horizontal; islas 1,56 veces más grandes | 1,64 | 183 |

Ningún recorte horizontal tiene a la vez el título y las islas: sale casi cuadrado. Por eso, en el encuadre cercano el título impreso (escudo, rótulo y advertencias) se lleva a la columna de la derecha. **Eso cambia la composición original**, y el pie lo dice. El mapa no se altera: no se borra ninguna sonda dentro del encuadre. El marco de ese encuadre es nuevo, porque el graduado queda fuera.

Los recortes 20–22 y 30–32 son de la lámina entera; el 23 y el 33, del encuadre cercano. La columna «vista previa anterior» está recalculada a la misma escala con la luz y el guion originales.

## Qué falta

- Confirmar los derechos de la impresión de 1979 (ver arriba).
- Darwin y Wolf (Culpepper y Wenman) van sin relieve: en la carta miden unos milímetros.
- Se conservan las manchas, los pliegues, el sello rojo y las rayas de lápiz del ejemplar escaneado. Si se quieren quitar, es otro paso.
- Donde la costa de 1953 no coincide con la de hoy (sobre todo en Floreana y en San Cristóbal), el relieve queda corrido algunos cientos de metros respecto al dibujo.
- En los volcanes, el borde moderno de la caldera no siempre cae sobre la curva de nivel de 1953. Es la diferencia entre los dos levantamientos.
- Falta una prueba en papel: las líneas más finas miden unos 0,1 mm y el achurado denso puede cerrarse un poco con la ganancia de punto.

## Fuentes

| Qué | Fuente | Licencia | ¿Permite venta? |
|---|---|---|---|
| Carta n.º 1375, edición de 1953 con correcciones hasta 1979 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Archipelago_de_Colon_(Galapagos),_Published_1953.jpg), 16 342 × 11 237 px | Dominio público según la ficha de Commons; la hoja dice «Crown Copyright Reserved» | **Por confirmar** (lo añadido hasta 1979) |
| Elevación | Copernicus DEM GLO-30 | Licencia libre de Copernicus, con el aviso obligatorio del pie | Sí, con el aviso |
| Achurado, grano, luz y papel del margen | Generados por código en estos guiones | Propio | Sí |
| Tipografía del pie | Cormorant Garamond | SIL Open Font License | Sí |
| Emblema | Art Galápagos | Propio | Sí |

Aviso de Copernicus que va en el pie: «Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved».

## Cómo se rehace

Antes hace falta `arte-mapas/hoja-antigua-relieve/01_ajuste_1953.py` (lleva la elevación a los píxeles de la carta), y para las comparaciones, los pases de luz de esa misma carpeta. Los datos viven en `geodatos/descargas/hoja-antigua/`, fuera de git, junto con el emblema (`emblema-art-galapagos.svg`).

```sh
P="geodatos/.venv/bin/python -I"; A=arte-mapas/carta-1953-relieve/tinta-de-epoca
$P $A/01_sombreado.py                                             # planchas: grosor, aguada, oliva y luz
$P $A/03_laminas.py --salida DIR                                  # recortes, vistas y másteres, levantado
$P $A/03_laminas.py --salida DIR --plana                          # ídem, solo tinta
$P $A/04_finales.py --salida DIR                                  # archivos de imprenta, A0 a A3
$P $A/03_laminas.py --salida DIR comparaciones                    # necesita los recortes de las dos
```

Además de `geodatos/requirements.txt`, necesita `rsvg-convert`. Los avances tardan unos 3 minutos y los archivos de imprenta, entre 6 y 7, con un pico de casi 7 GB de memoria.
