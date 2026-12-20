# Relieve en STL

Los doce cuadros del póster «Calderas de Galápagos», y algunas islas, como sólidos para imprimir en 3D y vaciar en yeso. De cada pieza sale el positivo, una versión ligera y el molde. Los STL no se versionan (pesan unos 800 MB); solo los guiones.

| Archivo | Qué hace |
|---|---|
| `piezas.json` | Encuadres, exageración y tamaños |
| `alturas.py` | Copernicus GLO-30 → milímetros: detalle mínimo de 0,8 mm, escalón de costa, pendiente máxima |
| `malla.py` | Rejilla → sólido cerrado, con arista redondeada y desmoldeo, y su molde |
| `comprobar.py` | Relee el STL: aristas, caras repetidas, normales, volumen y socavados |
| `generar.py` | Genera y comprueba todo; guarda `medidas.json` |
| `vista_blender.py`, `revelar.py` | La foto de las piezas en yeso |
| `leeme.py` | El LEEME de la entrega, con las medidas |

```sh
export DEM_DIR=…/geodatos/descargas/dem
P="geodatos/.venv/bin/python -I"; D=arte-mapas/relieve-stl        # además: numba y tifffile
$P $D/generar.py SALIDA                  # todo; o: generar.py SALIDA calderas
blender -b -t 4 --factory-startup -P $D/vista_blender.py -- \
  '{"stl": ["…_positivo.stl"], "columnas": 3, "vista": "cenital", "lado_px": 6400, "muestras": 128, "salida": "foto.npy"}'
$P $D/revelar.py foto.npy SALIDA/vista-relieve
$P $D/leeme.py SALIDA
```

Los encuadres de las calderas salen de `arte-mapas/posters/01-calderas/medidas.json` (pull request 174). Relieve: Copernicus DEM GLO-30, con mención obligatoria. Es una pieza artística, no un dato oficial.

## Estado y formatos

- **terminada**. Calderas y archipiélago esculpido aceptados por Julián (PR 181 y 161); archipiélago esculpido listo en 200, 300 y 400 mm (guion en el PR 161).

Los archivos no van a git: están en la carpeta de entregas, en `relieve-stl/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `caldera-01-sierra-negra (ligero)` | 100mm | STL | — |
| `caldera-01-sierra-negra (ligero)` | 150mm | STL | — |
| `caldera-01-sierra-negra (molde)` | 100mm | STL | — |
| `caldera-01-sierra-negra (molde)` | 150mm | STL | — |
| `caldera-01-sierra-negra (positivo)` | 100mm | STL | — |
| `caldera-01-sierra-negra (positivo)` | 150mm | STL | — |
| `caldera-02-alcedo (ligero)` | 100mm | STL | — |
| `caldera-02-alcedo (ligero)` | 150mm | STL | — |
| `caldera-02-alcedo (molde)` | 100mm | STL | — |
| `caldera-02-alcedo (molde)` | 150mm | STL | — |
| `caldera-02-alcedo (positivo)` | 100mm | STL | — |
| `caldera-02-alcedo (positivo)` | 150mm | STL | — |
| `caldera-03-marchena (ligero)` | 100mm | STL | — |
| `caldera-03-marchena (ligero)` | 150mm | STL | — |
| `caldera-03-marchena (molde)` | 100mm | STL | — |
| `caldera-03-marchena (molde)` | 150mm | STL | — |
| `caldera-03-marchena (positivo)` | 100mm | STL | — |
| `caldera-03-marchena (positivo)` | 150mm | STL | — |
| `caldera-04-fernandina (ligero)` | 100mm | STL | — |
| `caldera-04-fernandina (ligero)` | 150mm | STL | — |
| `caldera-04-fernandina (molde)` | 100mm | STL | — |
| `caldera-04-fernandina (molde)` | 150mm | STL | — |
| `caldera-04-fernandina (positivo)` | 100mm | STL | — |
| `caldera-04-fernandina (positivo)` | 150mm | STL | — |
| `caldera-05-wolf (ligero)` | 100mm | STL | — |
| `caldera-05-wolf (ligero)` | 150mm | STL | — |
| `caldera-05-wolf (molde)` | 100mm | STL | — |
| `caldera-05-wolf (molde)` | 150mm | STL | — |
| `caldera-05-wolf (positivo)` | 100mm | STL | — |
| `caldera-05-wolf (positivo)` | 150mm | STL | — |
| `caldera-06-darwin (ligero)` | 100mm | STL | — |
| `caldera-06-darwin (ligero)` | 150mm | STL | — |
| `caldera-06-darwin (molde)` | 100mm | STL | — |
| `caldera-06-darwin (molde)` | 150mm | STL | — |
| `caldera-06-darwin (positivo)` | 100mm | STL | — |
| `caldera-06-darwin (positivo)` | 150mm | STL | — |
| `caldera-07-ecuador (ligero)` | 100mm | STL | — |
| `caldera-07-ecuador (ligero)` | 150mm | STL | — |
| `caldera-07-ecuador (molde)` | 100mm | STL | — |
| `caldera-07-ecuador (molde)` | 150mm | STL | — |
| `caldera-07-ecuador (positivo)` | 100mm | STL | — |
| `caldera-07-ecuador (positivo)` | 150mm | STL | — |
| `caldera-08-cerro-azul (ligero)` | 100mm | STL | — |
| `caldera-08-cerro-azul (ligero)` | 150mm | STL | — |
| `caldera-08-cerro-azul (molde)` | 100mm | STL | — |
| `caldera-08-cerro-azul (molde)` | 150mm | STL | — |
| `caldera-08-cerro-azul (positivo)` | 100mm | STL | — |
| `caldera-08-cerro-azul (positivo)` | 150mm | STL | — |
| `caldera-09-santiago (ligero)` | 100mm | STL | — |
| `caldera-09-santiago (ligero)` | 150mm | STL | — |
| `caldera-09-santiago (molde)` | 100mm | STL | — |
| `caldera-09-santiago (molde)` | 150mm | STL | — |
| `caldera-09-santiago (positivo)` | 100mm | STL | — |
| `caldera-09-santiago (positivo)` | 150mm | STL | — |
| `caldera-10-genovesa (ligero)` | 100mm | STL | — |
| `caldera-10-genovesa (ligero)` | 150mm | STL | — |
| `caldera-10-genovesa (molde)` | 100mm | STL | — |
| `caldera-10-genovesa (molde)` | 150mm | STL | — |
| `caldera-10-genovesa (positivo)` | 100mm | STL | — |
| `caldera-10-genovesa (positivo)` | 150mm | STL | — |
| `caldera-11-pinta (ligero)` | 100mm | STL | — |
| `caldera-11-pinta (ligero)` | 150mm | STL | — |
| `caldera-11-pinta (molde)` | 100mm | STL | — |
| `caldera-11-pinta (molde)` | 150mm | STL | — |
| `caldera-11-pinta (positivo)` | 100mm | STL | — |
| `caldera-11-pinta (positivo)` | 150mm | STL | — |
| `caldera-12-san-cristobal-el-junco (ligero)` | 100mm | STL | — |
| `caldera-12-san-cristobal-el-junco (ligero)` | 150mm | STL | — |
| `caldera-12-san-cristobal-el-junco (molde)` | 100mm | STL | — |
| `caldera-12-san-cristobal-el-junco (molde)` | 150mm | STL | — |
| `caldera-12-san-cristobal-el-junco (positivo)` | 100mm | STL | — |
| `caldera-12-san-cristobal-el-junco (positivo)` | 150mm | STL | — |
| `calderas-las-doce_plancha_ligero (ligero)` | — | STL | — |
| `calderas-las-doce_plancha_molde (molde)` | — | STL | — |
| `calderas-las-doce_plancha_positivo (positivo)` | — | STL | — |
| `isabela-y-fernandina (ligero)` | 200mm | STL | — |
| `isabela-y-fernandina (ligero)` | 300mm | STL | — |
| `isabela-y-fernandina (molde)` | 200mm | STL | — |
| `isabela-y-fernandina (molde)` | 300mm | STL | — |
| `isabela-y-fernandina (positivo)` | 200mm | STL | — |
| `isabela-y-fernandina (positivo)` | 300mm | STL | — |
| `archipielago (ligero)` | 200mm | STL | — |
| `archipielago (ligero)` | 300mm | STL | — |
| `archipielago (molde)` | 200mm | STL | — |
| `archipielago (molde)` | 300mm | STL | — |
| `archipielago (positivo)` | 200mm | STL | — |
| `archipielago (positivo)` | 300mm | STL | — |
| `santa-cruz-y-santiago (ligero)` | 200mm | STL | — |
| `santa-cruz-y-santiago (ligero)` | 300mm | STL | — |
| `santa-cruz-y-santiago (molde)` | 200mm | STL | — |
| `santa-cruz-y-santiago (molde)` | 300mm | STL | — |
| `santa-cruz-y-santiago (positivo)` | 200mm | STL | — |
| `santa-cruz-y-santiago (positivo)` | 300mm | STL | — |
| `san-cristobal (ligero)` | 200mm | STL | — |
| `san-cristobal (ligero)` | 300mm | STL | — |
| `san-cristobal (molde)` | 200mm | STL | — |
| `san-cristobal (molde)` | 300mm | STL | — |
| `san-cristobal (positivo)` | 200mm | STL | — |
| `san-cristobal (positivo)` | 300mm | STL | — |
| `archipielago-esculpido` | 200mm | 3MF | — |
| `archipielago-esculpido` | 300mm | 3MF | — |
| `archipielago-esculpido` | 400mm | STL | — |
| `vista-color` | — | JPEG, TIFF | 6400 × 4224 px,  ppp |
| `archipielago-esculpido (ligero)` | 200mm | STL | — |
| `archipielago-esculpido (ligero)` | 300mm | STL | — |
| `archipielago-esculpido (ligero)` | 400mm | STL | — |
| `archipielago-esculpido (molde)` | 200mm | STL | — |
| `archipielago-esculpido (molde)` | 300mm | STL | — |
| `archipielago-esculpido (molde)` | 400mm | STL | — |
| `archipielago-esculpido (positivo)` | 200mm | STL | — |
| `archipielago-esculpido (positivo)` | 300mm | STL | — |
| `archipielago-esculpido (positivo)` | 400mm | STL | — |
| `guia-de-color` | — | JPEG, TIFF | 6370 × 5530 px,  ppp |
| `vista-yeso` | — | JPEG, TIFF | 6400 × 4224 px,  ppp |
| `vista-yeso_cenital` | — | JPEG, TIFF | 6400 × 5561 px,  ppp |
| `vista-relieve` | — | JPEG, TIFF | 4925 × 6400 px,  ppp |
| `vista-relieve_perspectiva` | — | JPEG, TIFF | 6400 × 4800 px,  ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Piezas, tamaños y alturas | `piezas.json` |
| Malla y comprobaciones | `malla.py`, `comprobar.py` |
| DEM y carpeta de trabajo | variables `DEM_DIR` y `TRABAJO` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- la tabla de fuentes no tiene la columna «¿Permite venta?» con la atribución exacta de cada una: falta revisarla.
- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

