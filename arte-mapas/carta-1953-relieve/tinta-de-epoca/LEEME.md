# La carta de 1953 con relieve en tinta de época

Carta n.º 1375 del Almirantazgo, «Archipiélago de Colón (Galapagos Islands)», 1953, con el relieve sombreado como si lo hubiera dibujado a lápiz un litógrafo de la época y la imprenta lo hubiera tirado en dos tintas más. No usa Blender ni generadores de imagen: es un cálculo con numpy, scipy y numba.

## Qué cambió y por qué se ve más natural

- **La tierra tiene trazo.** La sombra ya no es un degradado: son trazos cortos de lápiz que bajan por la ladera, rotos por el grano de la piedra. Cumplen el papel del achurado en la carta de FitzRoy. Debajo va una aguada suave con el detalle fino del terreno.
- **El grano se hace al tamaño de impresión** (300 ppp) y no se amplía nunca.
- **No hay sombra arrojada sobre el mar.** El volumen sale del sombreado: luz del noroeste que gira un poco según la ladera, tres escalas de forma, la pendiente fuerte más oscura y más contraste en las cumbres.
- **Dos tintas apagadas, multiplicadas sobre el escaneo:** un gris cálido para la sombra y un oliva muy suave en la franja media y alta. El ocre de la tierra es el impreso en 1953.
- **La tinta se detiene en la costa dibujada en 1953,** no en la de hoy, con medio píxel de desajuste de registro.
- **La letra manda.** El lápiz se aligera alrededor de rótulos y cotas. El escaneo estaba sobreexpuesto: se le devuelve algo de tono al papel y de negro a la tinta, en proporción a la que ya había. El morado de los faros no se toca.

## Los dos encuadres

| Archivo | Encuadre | Escala sobre el escaneo | ppp reales en A0 |
|---|---|---|---|
| `01-lamina-entera.png` | Carta general completa, A0 vertical | 1,05 | 285 |
| `02-encuadre-cercano.png` | Islas y rosa de los vientos, A0 horizontal; islas 1,56 veces más grandes | 1,64 | 183 |

Ningún recorte horizontal tiene a la vez el título y las islas: sale casi cuadrado. Por eso, en el encuadre cercano el título impreso (escudo, rótulo y advertencias) se lleva a la columna de la derecha. **Eso cambia la composición original**, y el pie lo dice. El mapa no se altera: no se borra ninguna sonda dentro del encuadre. El marco de ese encuadre es nuevo, porque el graduado queda fuera.

Los recortes 03, 04 y 05 son de la lámina entera; el 06 es del encuadre cercano. Todos miden 1500 × 1000 px al 100 % de un A0. La columna «vista previa anterior» de las comparaciones está recalculada a esa escala con la luz y el guion originales.

## Qué falta

- Que Julián elija encuadre. Después, las láminas finales con las reglas de `FORMATOS.md`.
- En el encuadre cercano, afilar la línea negra: a 183 ppp reales se ve algo más blanda que el grano, que es nativo.
- Darwin y Wolf (Culpepper y Wenman) van sin relieve: en la carta miden unos milímetros.
- Se conservan las manchas, los pliegues, el sello rojo y las rayas de lápiz del ejemplar escaneado. Si se quieren quitar, es otro paso.
- Donde la costa de 1953 no coincide con la de hoy (sobre todo en Floreana y en San Cristóbal), el relieve queda corrido algunos cientos de metros respecto al dibujo.
- En los volcanes, el borde moderno de la caldera no siempre cae sobre la curva de nivel de 1953. Es la diferencia entre los dos levantamientos.
- Falta una prueba en papel: el grano fino puede cerrarse un poco con la ganancia de punto de la imprenta.

## Fuentes

| Qué | Fuente | Licencia | ¿Permite venta? |
|---|---|---|---|
| Carta n.º 1375, edición de 1953 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Archipelago_de_Colon_(Galapagos),_Published_1953.jpg), 16 342 × 11 237 px | Dominio público (según la ficha de Commons) | Sí |
| Elevación | Copernicus DEM GLO-30 | Licencia libre de Copernicus, con el aviso obligatorio del pie | Sí, con el aviso |
| Grano, trazo y papel del margen | Generados por código en `02_tinta.py` y `03_laminas.py` | Propio | Sí |
| Tipografía del pie | Cormorant Garamond | SIL Open Font License | Sí |
| Emblema | Art Galápagos | Propio | Sí |

Aviso de Copernicus que va en el pie: «Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved».

## Cómo se rehace

Antes hace falta `laminas/hoja-antigua-relieve/01_ajuste_1953.py` (lleva la elevación a los píxeles de la carta), y para las comparaciones, los pases de luz de esa misma carpeta. Los datos viven en `geodatos/descargas/hoja-antigua/`, fuera de git, junto con el emblema (`emblema-art-galapagos.svg`).

```sh
P="/usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 geodatos/.venv/bin/python -I"
$P arte-mapas/carta-1953-relieve/tinta-de-epoca/01_sombreado.py              # planchas de sombra y de oliva
$P arte-mapas/carta-1953-relieve/tinta-de-epoca/03_laminas.py --salida DIR   # vistas, recortes y comparaciones
```

Además de `geodatos/requirements.txt`, necesita `numba` y `rsvg-convert`. Todo el proceso tarda unos 4 minutos.
