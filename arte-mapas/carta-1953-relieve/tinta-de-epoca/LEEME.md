# La carta de 1953 con relieve en tinta de época

Carta n.º 1375 del Almirantazgo, «Archipiélago de Colón (Galapagos Islands)», 1953, con las islas achuradas como en un grabado y, en la versión principal, levantadas del papel. No usa Blender ni generadores de imagen: es un cálculo con numpy, scipy y numba.

## Qué cambió y por qué se ve más natural

- **La tierra tiene achurado.** Son líneas continuas que bajan por la máxima pendiente, en hileras, trazadas una a una a 0,47 mm de distancia. Cuanto más fuerte la ladera, más gruesa la línea; en lo llano el papel queda en blanco. Es lo que da textura a la carta de FitzRoy.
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

- Que Julián elija encuadre y versión. Después, los tamaños A1 a A3, el PDF y el máster de 16 bits que pide `FORMATOS.md`.
- En el encuadre cercano, afilar la línea negra: a 183 ppp reales se ve algo más blanda que el achurado, que es nativo.
- Darwin y Wolf (Culpepper y Wenman) van sin relieve: en la carta miden unos milímetros.
- Se conservan las manchas, los pliegues, el sello rojo y las rayas de lápiz del ejemplar escaneado. Si se quieren quitar, es otro paso.
- Donde la costa de 1953 no coincide con la de hoy (sobre todo en Floreana y en San Cristóbal), el relieve queda corrido algunos cientos de metros respecto al dibujo.
- En los volcanes, el borde moderno de la caldera no siempre cae sobre la curva de nivel de 1953. Es la diferencia entre los dos levantamientos.
- Falta una prueba en papel: las líneas más finas miden unos 0,1 mm y el achurado denso puede cerrarse un poco con la ganancia de punto.

## Fuentes

| Qué | Fuente | Licencia | ¿Permite venta? |
|---|---|---|---|
| Carta n.º 1375, edición de 1953 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Archipelago_de_Colon_(Galapagos),_Published_1953.jpg), 16 342 × 11 237 px | Dominio público (según la ficha de Commons) | Sí |
| Elevación | Copernicus DEM GLO-30 | Licencia libre de Copernicus, con el aviso obligatorio del pie | Sí, con el aviso |
| Achurado, grano, luz y papel del margen | Generados por código en estos guiones | Propio | Sí |
| Tipografía del pie | Cormorant Garamond | SIL Open Font License | Sí |
| Emblema | Art Galápagos | Propio | Sí |

Aviso de Copernicus que va en el pie: «Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved».

## Cómo se rehace

Antes hace falta `laminas/hoja-antigua-relieve/01_ajuste_1953.py` (lleva la elevación a los píxeles de la carta), y para las comparaciones, los pases de luz de esa misma carpeta. Los datos viven en `geodatos/descargas/hoja-antigua/`, fuera de git, junto con el emblema (`emblema-art-galapagos.svg`).

```sh
P="geodatos/.venv/bin/python -I"; A=arte-mapas/carta-1953-relieve/tinta-de-epoca
$P $A/01_sombreado.py                                             # planchas: grosor, aguada, oliva y luz
$P $A/03_laminas.py --salida DIR                                  # recortes, vistas y másteres, levantado
$P $A/03_laminas.py --salida DIR --plana                          # ídem, solo tinta
$P $A/03_laminas.py --salida DIR comparaciones                    # necesita los recortes de las dos
```

Además de `geodatos/requirements.txt`, necesita `rsvg-convert`. Todo el proceso tarda unos 3 minutos.
