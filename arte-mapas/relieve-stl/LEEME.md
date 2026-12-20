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
