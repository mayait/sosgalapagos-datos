# Carta de 1953 con relieve · «luz física»

La carta n.º 1375 del Almirantazgo («Archipiélago de Colón», 1953) tratada como un objeto fotografiado: una hoja de papel con las islas gofradas, alumbrada por una ventana ancha al noroeste. Fase de vistas: nada está todavía a tamaño de impresión.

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

La luz sale de Blender (Cycles) y se multiplica por el escaneo en luz lineal. La carta no pasa por el render y la tinta no se umbraliza: por eso la letra no pierde nitidez. La fibra se calcula fuera de Blender, con el mismo sol, porque el quitarruido de Cycles la borra.

## Los dos encuadres

- **Lámina entera** (A0 vertical): la carta general completa, sin los planos de bahías.
- **Encuadre de las islas** (A0 horizontal): las islas salen un 33 % más grandes y llenan la hoja. **Es un montaje:** el mapa se corta al norte de Pinta y al sur de Española (quedan fuera Darwin, Wolf, las notas y las dos tablas), y el marco graduado, el título y el escudo son los de la carta, acercados. Dentro del mapa no se mueve ni se tapa nada. El emblema de Art Galápagos hace pareja con el escudo.

**Recomendación:** el encuadre de las islas para vender como lámina de pared; la entera para quien quiera el documento.

## Se quitó de la carta

Un «35» a lápiz en la esquina inferior derecha del marco (anotación de archivo) y, en el encuadre, los rótulos «50′» que el corte dejaba a medias. Se conservan el pliegue, las manchas atenuadas y una raya a lápiz al este de San Cristóbal.

## Qué falta

- Render a tamaño completo y archivos de `FORMATOS.md`. Los tres recortes y las comparaciones están a la escala de la **lámina entera**; `recorte-santa-cruz-100-del-encuadre.png` enseña la del encuadre. El encuadre amplía el escaneo 1,4 veces (unos 214 ppp reales en A0); la lámina entera, 1,05 veces (unos 285). Al 100 % la tinta del encuadre se ve limpia; al 300 % el borde es algo blando, así que antes del A0 conviene afilarla como se hizo con FitzRoy (`00_reconstruir_tinta.py`).
- Darwin, Wolf, Tortuga, las Daphne y otros islotes dibujados solo con tinta van planos.
- Las motas de la cima de Santa Cruz son conos y cráteres reales, comprobados en las alturas (se ven Los Gemelos), pero algunos caen bajo las cotas «2553» y «2835». En las laderas, parte de la rugosidad es vegetación (el Copernicus mide copas). Está suavizada, no borrada.
- La caldera de Fernandina queda entera en sombra: tiene unos 900 m de hondo y va exagerada 6 veces. El rótulo se lee, con menos contraste que al sol.
- La tierra queda más clara que en FitzRoy: aquí no hay achurado que la oscurezca. Si se quiere más dramatismo, se sube `contraste` en `03_componer.py` sin volver a renderizar.

## Fuentes

| Qué | Fuente | Licencia | ¿Permite venta? |
|---|---|---|---|
| Carta n.º 1375, edición de 1953 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Archipelago_de_Colon_(Galapagos),_Published_1953.jpg), 16 342 × 11 237 px | Dominio público, según su ficha | Sí |
| Relieve | Copernicus DEM GLO-30. «Hecho con Copernicus WorldDEM-30 © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto por COPERNICUS para la Unión Europea y la ESA; todos los derechos reservados» | Licencia Copernicus, con esa atribución (va en el pie) | Sí |
| Fibra del papel y grano de la tinta | Generados por código en `03_componer.py` | Propios | Sí |
| Tipografía del pie | Cormorant Garamond | SIL Open Font License | Sí |
| Emblema | Art Galápagos | Propio | Sí |

Las obras de Scott Reinhard y Muir Way solo se miraron como referencia; nada de ellas entra en la lámina.

## Cómo se rehace

Datos en `geodatos/descargas/carta-1953/` (fuera de git): el escaneo (`carta1375_1953.jpg`), `ajuste.json` y `alturas.npz` de `laminas/hoja-antigua-relieve/01_ajuste_1953.py`, `emblema.svg` y las carpetas `fuentes/` y `dem/` (teselas de Darwin y Wolf).

```sh
P="nice -n 10 geodatos/.venv/bin/python -I"; D=arte-mapas/carta-1953-relieve/luz-fisica
DEM_DIR=geodatos/descargas/dem $P $D/01_alturas.py
$D/render.sh '[{"nombre":"santa-cruz","caja":[4420,5860,5848,6812],"escala":1.0504},
               {"nombre":"isabela","caja":[1985,5310,3413,6262],"escala":1.0504},
               {"nombre":"san-cristobal","caja":[6440,6400,7868,7352],"escala":1.0504}]'
$D/render.sh "[$($P $D/03_componer.py trabajo lamina),$($P $D/03_componer.py trabajo encuadre)]"
$P $D/03_componer.py recorte santa-cruz --salida santa-cruz.png     # --sin-sombra-mar para la otra prueba
$P $D/03_componer.py encuadre --salida encuadre.png                 # o lamina
$P $D/04_comparar.py anterior.png nueva.png fitzroy.png comparacion.png
```
