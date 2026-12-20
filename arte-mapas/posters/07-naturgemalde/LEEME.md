# Póster 07 · Naturgemälde

Cuadro físico de la isla Santa Cruz, a la manera de la lámina de Humboldt y Bonpland (1807): la isla cortada y llena de nombres de plantas y animales, cada uno a la altura donde vive. Es una lámina para mirar, no un mapa de riesgo ni un dato oficial.

| Archivo | Qué hace |
|---|---|
| `v1.py` | Humboldt coloreado: ladera del norte pintada, ladera del sur cortada. 1100 × 733 mm |
| `v2.py` | Corte entero en tinta, las dos laderas. 1100 × 733 mm |
| `v3.py` | Vertical A1, solo la ladera del sur, con un friso de las seis regiones |
| `hoja.py` | Hoja de contacto |
| `base.py`, `escena.py`, `plantas.py` | Relieve, letra, tramas, nubes, colocación de nombres, plantas a pluma y salida |
| `especies.tsv` | Los 190 nombres: región en cada ladera, ladera donde va en la versión 2 y clase (p planta, a animal, m marino) |
| `comprobar_especies.py` | Busca repetidos y contrasta cada nombre con GBIF |

## Estado y formatos

- **terminada**.

Los archivos no van a git: están en la carpeta de entregas, en `posters/07-naturgemalde/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `v1-humboldt-coloreado` | 1100x733mm | JPEG, PDF, TIFF | 12992 × 8657 px, 300 ppp |
| `v2-corte-en-tinta` | 1100x733mm | JPEG, PDF, TIFF | 12992 × 8657 px, 300 ppp |
| `v3-ladera-del-sur` | A1 | JPEG, PDF, TIFF | 7016 × 9933 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Colores de papel, cielo y tinta | `base.py`: `PAPEL`, `CIELO`, `TINTA` |
| Zonas de vegetación y alturas | `base.py`: `ZONAS_SUR`, `ZONAS_NORTE`; colores en `escena.py`: `COLOR_ZONA` |
| Versión solo tinta | `plantas.py`: `SOLO_TINTA` |
| Resolución | `v1.py PPP --final` |
| DEM y salida | variables `NG07_DEM` y `NG07_SALIDA` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Correr

```sh
python3.12 -m venv /private/tmp/ng07/venv && /private/tmp/ng07/venv/bin/pip install -r requirements.txt
PY=/private/tmp/ng07/venv/bin/python ./todo.sh        # todo a 300 ppp
/private/tmp/ng07/venv/bin/python v3.py 150            # prueba rápida, en NG07_TRABAJO
```

- `NG07_TRABAJO` (por defecto `/private/tmp/ng07`): en `fonts/` van los archivos variables de EB Garamond y el de Libre Caslon Display, bajados de Google Fonts, con el nombre que espera `carga_fuentes()`.
- `NG07_DEM`: carpeta con las teselas Copernicus GLO-30. `NG07_SALIDA`: carpeta de entrega.
- Los másteres no van a git.

## Regiones

Itow (1971 y 1992, tabla 1). Manda esa tabla; GBIF solo respalda.

| Región | Ladera del sur | Ladera del norte |
|---|---|---|
| Seca | 0–40 m | 0–430 m |
| De transición | 40–180 m | 430–560 m |
| De la Scalesia | 180–280 m | 560–670 m |
| Parda, de las hepáticas | 280–420 m | no hay |
| De la Miconia | 420–580 m | no hay |
| Pampa de helechos y ciperáceas | 580 m a la cumbre | 670 m a la cumbre |

## Fuentes

| Qué | Fuente | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|---|
| Relieve, perfil y alturas de las cumbres | [Copernicus DEM GLO-30](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) | Licencia de Copernicus DEM | Sí, con la mención | © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, facilitado bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados (en el pie) |
| Regiones, alturas, lava desnuda y temperaturas | S. Itow, [Noticias de Galápagos 17, 1971](https://www.darwinfoundation.org/en/documents/389/NG_17_April_1971.pdf) y [Pacific Science 46, 1992](https://web.archive.org/web/20090920081607id_/http://scholarspace.manoa.hawaii.edu/bitstream/10125/725/1/v46n2-251-268.pdf) | Artículos con derechos de autor | Sí: solo se toman cifras y hechos; el texto de la lámina es propio y no se copia ninguna figura | Cita en el pie |
| Lluvia y garúa | M. Trueman y N. d’Ozouville, [Galapagos Research 67, 2010](https://www.darwinfoundation.org/en/documents/387/GR_67_2010.pdf) | Artículo con derechos de autor | Sí: solo cifras, con cita | Cita en el pie |
| Ortografía y nomenclatura de los 190 nombres | [Galapagos Species Database](https://datazone.darwinfoundation.org/en/checklist/), Fundación Charles Darwin | No publica una licencia clara | Sí: los nombres científicos son hechos; no se copió texto, foto ni ficha | Cita en el pie |
| Comprobación de presencia en la isla | [GBIF](https://www.gbif.org/) | Cada conjunto, la suya | No se imprime ningún registro; solo sirvió para comprobar | Cita en el pie |
| Letra de texto | EB Garamond | SIL OFL 1.1 | Sí | No la exige en la lámina |
| Letra del título | Libre Caslon Display | SIL OFL 1.1 | Sí | No la exige en la lámina |
| Emblema | Art Galápagos | Propio | Sí | — |
| Plantas, nubes, mar y tramas | Dibujadas por el guion | Propio | Sí | — |
