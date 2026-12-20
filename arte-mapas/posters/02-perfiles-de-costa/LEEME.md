# 02 · Vistas de costa de las islas Galápagos

Perfiles de las islas vistos desde el mar, uno detrás de otro, grabados en línea como las vistas que el Almirantazgo británico ponía en el margen de sus cartas. Cada silueta sale del relieve real: se calcula qué terreno ve un ojo a 5 m sobre el mar, desde unos 8 km de la costa más cercana, con la curvatura de la Tierra. No hay ningún perfil inventado ni suavizado.

## Estado y formatos

- **terminada**.

Los archivos no van a git: están en la carpeta de entregas, en `posters/02-perfiles-de-costa/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `v1-grabado-linea-negra` | 1000x250mm | JPEG, PDF, TIFF | 11812 × 2953 px, 300 ppp |
| `v1-grabado-linea-negra` | 1500x375mm | JPEG, PDF, TIFF | 17717 × 4430 px, 300 ppp |
| `v2-coloreada-a-mano` | 1000x250mm | JPEG, PDF, TIFF | 11812 × 2953 px, 300 ppp |
| `v2-coloreada-a-mano` | 1500x375mm | JPEG, PDF, TIFF | 17717 × 4430 px, 300 ppp |
| `v3-dos-filas` | 1189x396mm | JPEG, PDF, TIFF | 14044 × 4678 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Exageración vertical | `lamina.py`: `EXAG` |
| Pie de la lámina | `lamina.py`: `PIE` |
| Títulos de las versiones | `master.py`: `TITULOS` |
| DEM y entregas | variables `GEODATOS_DESCARGAS` y `ENTREGAS` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.

## Las versiones

| Versión | Qué es |
|---|---|
| **v1 · Grabado en línea negra** (la principal) | Una sola fila, 1:4. Ocho vistas: Fernandina, Isabela (dos), Santiago, Floreana, Santa Cruz, Española y San Cristóbal. Tinta sepia `#2A241E` sobre crema `#EFE6D2`. |
| **v2 · Coloreada a mano** | La misma, con lavado tenue: ocre en la lava y las tierras bajas, verde gris en las zonas altas de Santiago, Santa Cruz, San Cristóbal y Floreana. Tres colores con la tinta. |
| **v3 · Dos filas** | 1:3. Arriba el oeste, con una tercera vista de Isabela (volcanes Darwin y Wolf desde el este); abajo el este, con Pinzón. Las islas salen un 15 % más grandes que en v1. |

## Decisiones

- **Exageración vertical ×2**, no ×1,5. Está dentro del margen del encargo y lo dice el pie. Los volcanes de escudo son muy tendidos y a ×1,5 la cinta se quedaba en un hilo.
- **Todas las vistas de una lámina tienen la misma escala.** Por eso Española sale tan baja al lado de Cerro Azul: es así.
- **La escala de millas** solo vale a diez millas de distancia, y la lámina lo dice. En una vista en perspectiva no hay una escala única.
- **Lo que asoma detrás es real**: el volcán Darwin junto a Fernandina, y Rábida junto a Santiago.
- **Las líneas siguen la pendiente del terreno** y engruesan en la sombra. El mar, los reflejos y el límite exacto de los lavados son dibujo, no datos.
- El verde se pone por altura (desde 220–480 m según la isla); no es un mapa de vegetación.
- Encuadres: donde una isla es más larga que la vista, la tinta se apaga en el borde, como una viñeta.
- El papel va en crema liso. No se imitó textura: la pone el papel de algodón de la impresión.

## Tamaños

| Tamaño | ppp reales | Texto mínimo | Archivos en `master/` |
|---|---|---|---|
| **1500 × 375 mm (recomendado)** | vectorial; TIFF y JPEG a 300 (17 717 × 4430 px) | 9,4 pt | `v1-grabado-linea-negra_1500x375mm`, `v2-coloreada-a-mano_1500x375mm` |
| 1000 × 250 mm | vectorial; TIFF y JPEG a 300 (11 812 × 2953 px) | 6,3 pt | `v1-grabado-linea-negra_1000x250mm`, `v2-coloreada-a-mano_1000x250mm` |
| 1189 × 396 mm | vectorial; TIFF y JPEG a 300 (14 044 × 4678 px) | 9,4 pt | `v3-dos-filas_1189x396mm` |

Cada uno va en `.pdf` (vectorial, página en milímetros), `_300ppp.tif` (LZW, sRGB) y `_300ppp.jpg` (calidad 97, 4:4:4, sacado del TIFF). El de 1000 mm está grabado de nuevo, no reducido: la línea más fina sigue siendo de 0,08 mm. **Para imprenta, el PDF.** No hay A0–A3: la pieza es panorámica a propósito.

## Referencias

- [Carta del Almirantazgo n.º 1855, Fayal, Pico y San Jorge (Azores), levantada por Vidal, publicada en 1849](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1855_Azores_Fayal_Pico_and_San_Jorge,_Published1849.jpg): la referencia principal. Sus vistas de Pico enseñan las líneas que siguen la ladera, lo cercano oscuro, lo lejano claro y los nombres en cursiva sobre cada cumbre.
- [Carta n.º 1689, Funchal, 1843](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1689_Funchal,_Surveyed_1843.jpg): el mar rayado y los reflejos.
- [Carta n.º 1375, Galápagos (FitzRoy), 1841](https://commons.wikimedia.org/wiki/File:Admiralty_Chart_No_1375_Galapagos_Islands,_Published_1841.jpg): la rotulación. Tiene planos de fondeaderos, no vistas de costa.
- [John Thomson, cuadro comparativo de montañas, 1824](https://commons.wikimedia.org/wiki/File:1824_-_John_Thomson_-_Table_of_the_Comparative_Heights_of_the_Principal_Mountains_of_the_World.jpg): comparar todo a una misma escala.

Ninguna imagen de estas cartas aparece en la lámina; solo se estudiaron.

## Fuentes

| Fuente | Uso | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|---|
| Copernicus DEM GLO-30 | Todo el relieve | Licencia Copernicus, gratuita | Sí, con atribución | «Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved» (en el pie) |
| IM Fell English (Igino Marini) | Tipografía | SIL OFL 1.1 | Sí | No la exige en la lámina; `OFL.txt` va con las fuentes |
| Emblema de Art Galápagos | Pie | Propio | Sí | — |

Los nombres de las cumbres son topónimos de uso común. Los rumbos, las distancias y las alturas con que se sitúan salen del modelo de elevación.

## Cómo se rehace

```
geodatos/.venv/bin/python arte-mapas/posters/02-perfiles-de-costa/lamina.py
geodatos/.venv/bin/python arte-mapas/posters/02-perfiles-de-costa/master.py
```

`vistas.py` traza los rayos, `grabado.py` convierte el terreno en línea, `lamina.py` compone los PDF y `master.py` saca los TIFF, JPEG, vistas y recortes.
