# Carta de 1953 con relieve · «luz física»

La carta n.º 1375 del Almirantazgo («Archipiélago de Colón», 1953) tratada como un objeto fotografiado: una hoja de papel con las islas gofradas, alumbrada por una ventana ancha al noroeste. Los archivos de imprenta están en `final/`, en los dos encuadres.

## Estado y formatos

- **terminada**. Se ofrecen todos los tamaños.

Los archivos no van a git: están en la carpeta de entregas, en `carta-1953-relieve/luz-fisica/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `carta-1953-luz-fisica-encuadre` | A0 | JPEG, PDF, TIFF, TIFF 16 bits | 14043 × 9933 px, 300 ppp |
| `carta-1953-luz-fisica-encuadre` | A1 | JPEG, PDF, TIFF | 9933 × 7016 px, 300 ppp |
| `carta-1953-luz-fisica-encuadre` | A2 | JPEG, PDF, TIFF | 7016 × 4961 px, 300 ppp |
| `carta-1953-luz-fisica-encuadre` | A3 | JPEG, PDF, TIFF | 4961 × 3508 px, 300 ppp |
| `carta-1953-luz-fisica-lamina` | A0 | JPEG, PDF, TIFF, TIFF 16 bits | 9933 × 14043 px, 300 ppp |
| `carta-1953-luz-fisica-lamina` | A1 | JPEG, PDF, TIFF | 7016 × 9933 px, 300 ppp |
| `carta-1953-luz-fisica-lamina` | A2 | JPEG, PDF, TIFF | 4961 × 7016 px, 300 ppp |
| `carta-1953-luz-fisica-lamina` | A3 | JPEG, PDF, TIFF | 3508 × 4961 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Luz (sol, exageración, muestras) | `02_luz.py`: `BASE` (`exag`, `sol_acimut`, `sol_altura`, `sol_disco`) |
| Color del papel para los rebotes | `02_luz.py`: `PAPEL` |
| Altura de la tierra dibujada | `01_alturas.py`: `PEDESTAL` |
| Créditos y emblema | `03_componer.py`: `CREDITOS`; variable `EMBLEMA_SVG` |
| Datos | variables `DATOS_1953` y `DEM_DIR` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Qué cambió y por qué se ve más natural

| Antes | Ahora |
|---|---|
| El relieve se calculaba a unos 240 m por píxel y se ampliaba: degradado liso, de plástico | Alturas cada 24 m y luz calculada al 100 % del A0. Las coladas, los conos y los bordes de caldera dan la textura que en FitzRoy da el achurado |
| Verde oliva pintado por altura | Sin color por altura. Es el ocre de la propia carta, algo más cargado, con grano de piedra litográfica |
| Sombra marrón, larga y de borde limpio sobre el mar | Sol de 16° de disco a 32° de altura, más un cielo de estudio: la sombra es corta, se deshace al alejarse y deja leer las sondas |
| Papel casi blanco: la ladera al sol no podía brillar | Papel crema de tono medio, así que la luz también aclara, no solo oscurece |
| La luz iba encima del papel | La fibra del papel recibe el mismo sol que las islas: se nota en la ladera rasante y desaparece en la sombra. Las laderas se prestan luz cálida entre sí |
| Manchas de relieve fuera de la costa | El relieve termina en la línea de costa dibujada, con el canto redondeado |
| Bordes azules y rojos del escáner en las letras | Casi eliminados; la tinta morada de los faros se conserva |
| Hoja sobre un fondo gris con sombra de programa | Una sola hoja: el margen es el mismo papel y el pie está impreso en él |

La luz sale de Blender (Cycles) y se multiplica por el escaneo en luz lineal. La carta no pasa por el render: la letra sale directa del escaneo. La fibra se calcula fuera de Blender, con el mismo sol, porque el quitarruido de Cycles la borra.

## Los dos encuadres

- **Lámina entera** (A0 vertical): la carta general completa, sin los planos de bahías.
- **Encuadre de las islas** (A0 horizontal): las islas salen un 33 % más grandes y llenan la hoja. **Es un montaje:** el mapa se corta al norte de Pinta y al sur de Española (quedan fuera Darwin, Wolf, las notas y las dos tablas), y el marco graduado, el título y el escudo son los de la carta, acercados. Dentro del mapa no se mueve ni se tapa nada. El emblema de Art Galápagos hace pareja con el escudo.

## Archivos de imprenta

Por cada encuadre y tamaño, en `final/`: `carta-1953-luz-fisica-<encuadre>_<tamaño>_300ppp.tif` (sin pérdida, 8 bits, sRGB), `…_300ppp.jpg` (calidad 96, 4:4:4) y `…_<tamaño>.pdf` (página exacta, con ese mismo JPEG dentro sin recomprimir). El máster de 16 bits de cada encuadre es `…_A0_300ppp_master-16bits.tif`. Todos están a 300 ppp. Cada tamaño se compuso desde el escaneo, no se redujo del A0, así que la fibra del papel mide siempre lo mismo.

«ppp reales» es lo que da el escaneo a ese tamaño; por encima de 300 sobra detalle. La letra más pequeña que importa son las sondas (21 px de alto en el escaneo).

| Encuadre | Tamaño | Página (mm) | ppp reales | Alto de las sondas | Cuerpo equivalente | ¿Se recomienda? |
|---|---|---|---|---|---|---|
| `lamina` | A0 | 841 × 1189 | 285 | 1,9 mm | 7,6 pt | **Sí, la mejor** |
| `lamina` | A1 | 594 × 841 | 404 | 1,3 mm | 5,4 pt | Sí |
| `lamina` | A2 | 420 × 594 | 570 | 0,9 mm | 3,8 pt | No: bajo los 5 pt |
| `lamina` | A3 | 297 × 420 | 806 | 0,7 mm | 2,7 pt | No: solo como imagen, las sondas no se leen a simple vista |
| `encuadre` | A0 | 1189 × 841 | 214 | 2,5 mm | 10,1 pt | Sí, con la tinta afilada |
| `encuadre` | A1 | 841 × 594 | 303 | 1,8 mm | 7,1 pt | **Sí, la mejor** |
| `encuadre` | A2 | 594 × 420 | 428 | 1,2 mm | 5,0 pt | Sí, es el límite |
| `encuadre` | A3 | 420 × 297 | 606 | 0,9 mm | 3,6 pt | No: bajo los 5 pt |

**Los A2 y A3 de la lámina y el A3 del encuadre no cumplen los 5 pt de `FORMATOS.md`.** Están porque se pidieron los cuatro tamaños; no conviene ofrecerlos como carta legible.

**Hasta dónde es nítida la tinta del encuadre:** hasta A1 el escaneo da 300 ppp reales o más y la letra es tan nítida como la carta. En A0 el escaneo se amplía 1,4 veces; la tinta se afiló, igual que en A1 (`afilar` en `03_componer.py`: se rehace el borde de cada trazo a doble resolución, sin mover ni inventar trazos) y el borde queda limpio al 300 %, aunque los remates finos salen algo más redondos que en A1. Por encima de A0 ya no se ve nítida: no conviene ampliarla.

**Recomendación:** el encuadre de las islas en A1 para vender como lámina de pared; la lámina entera en A0 para quien quiera el documento.

## Se quitó de la carta

Un «35» a lápiz en la esquina inferior derecha del marco (anotación de archivo) y, en el encuadre, los rótulos «50′» que el corte dejaba a medias. Se conservan el pliegue, las manchas atenuadas y una raya a lápiz al este de San Cristóbal.

## Límites

- Darwin, Wolf, Tortuga, las Daphne y otros islotes dibujados solo con tinta van planos.
- Las motas de la cima de Santa Cruz son conos y cráteres reales, comprobados en las alturas (se ven Los Gemelos), pero algunos caen bajo las cotas «2553» y «2835». En las laderas, parte de la rugosidad es vegetación (el Copernicus mide copas). Está suavizada, no borrada.
- La caldera de Fernandina quedaba entera en sombra (unos 900 m de hondo, exagerados 6 veces) y tapaba la curva y el rótulo «Crater». Se aclaró solo ahí, a mano (`relleno` en `03_componer.py`): la sombra sigue, pero la tinta se lee.
- La tierra queda más clara que en FitzRoy: aquí no hay achurado que la oscurezca. Si se quiere más dramatismo, se sube `contraste` en `03_componer.py` sin volver a renderizar.

## Fuentes

| Qué | Fuente | Licencia | ¿Permite venta? |
|---|---|---|---|
| Carta n.º 1375, edición de 1953 con correcciones hasta 1979 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Archipelago_de_Colon_(Galapagos),_Published_1953.jpg), 16 342 × 11 237 px | Dominio público, según su ficha en Commons. La copia lleva correcciones hasta 1979 y el sello «Crown Copyright Reserved» | Por confirmar (lo añadido hasta 1979) |
| Relieve | Copernicus DEM GLO-30. «Hecho con Copernicus WorldDEM-30 © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto por COPERNICUS para la Unión Europea y la ESA; todos los derechos reservados» | Licencia Copernicus, con esa atribución (va en el pie) | Sí |
| Fibra del papel y grano de la tinta | Generados por código en `03_componer.py` | Propios | Sí |
| Tipografía del pie | Cormorant Garamond | SIL Open Font License | Sí |
| Emblema | Art Galápagos | Propio | Sí |

Las obras de Scott Reinhard y Muir Way solo se miraron como referencia; nada de ellas entra en la lámina.

## Cómo se rehace

Datos en `geodatos/descargas/carta-1953/` (fuera de git): el escaneo (`carta1375_1953.jpg`), `ajuste.json` y `alturas.npz` de `arte-mapas/hoja-antigua-relieve/01_ajuste_1953.py`, `emblema.svg` y las carpetas `fuentes/` y `dem/` (teselas de Darwin y Wolf).

```sh
P="geodatos/.venv/bin/python -I"; D=arte-mapas/carta-1953-relieve/luz-fisica
DEM_DIR=geodatos/descargas/dem $P $D/01_alturas.py
$D/render.sh '[{"nombre":"santa-cruz","caja":[4420,5860,5848,6812],"escala":1.0504},
               {"nombre":"isabela","caja":[1985,5310,3413,6262],"escala":1.0504},
               {"nombre":"san-cristobal","caja":[6440,6400,7868,7352],"escala":1.0504}]'
$D/render.sh "[$($P $D/03_componer.py trabajo lamina),$($P $D/03_componer.py trabajo encuadre)]"
$P $D/03_componer.py recorte santa-cruz --salida santa-cruz.png     # --sin-sombra-mar para la otra prueba
$P $D/03_componer.py encuadre --salida encuadre.png                 # o lamina
$P $D/04_comparar.py anterior.png nueva.png fitzroy.png comparacion.png

# Imprenta: teselas de luz a 1,4 px por px del escaneo (de 4 en 4), unión y archivos
$D/render.sh "[$($P $D/05_imprenta.py trabajos | head -4 | paste -sd, -)]"   # repetir hasta que no falte ninguna
$P $D/05_imprenta.py luz
/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock $P $D/05_imprenta.py encuadre A0 --salida final --master   # o lamina; A1, A2, A3
```
