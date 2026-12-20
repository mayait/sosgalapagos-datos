# 01 · Calderas de Galápagos

Lámina cuadrada de la colección «Art Galápagos»: los volcanes de las islas en una rejilla, todos a la misma escala (cuadros de 12 × 12 km), con el norte arriba y la misma luz.

| Guion | Qué hace |
|---|---|
| `medir.py` | Traza el borde de cada caldera sobre el Copernicus GLO-30, lo mide y escribe `medidas.json` (y una hoja de control) |
| `relieve.py` | Sol, sombras arrojadas y cielo de un cuadro; mar, piso de la caldera y lagos |
| `componer.py` | Compone `v1`, `v2` o `v3` y escribe TIFF, JPEG y PDF |
| `hoja.py` | Recortes al 100 % y hoja de contacto |
| `todo.sh` | Corre las cinco láminas, una detrás de otra |

```sh
uv venv --python 3.14 datos/venv && uv pip install --python datos/venv/bin/python -r requirements.txt
# en datos/fuentes/: CormorantGaramond-{Medium,SemiBold}.ttf e IBMPlexMono-Regular.ttf (Google Fonts, SIL OFL)
datos/venv/bin/python -I medir.py
./todo.sh <carpeta de entrega> && datos/venv/bin/python hoja.py <carpeta de entrega>
```

`datos/` (modelo, fuentes, caché) y `salida/` no van a git. Las rutas del modelo de elevación y del emblema son las de la Mac de Julián y están al principio de `medir.py` y `componer.py`. El cálculo de la luz tarda cerca de medio minuto por cuadro y se guarda en `datos/cache/`.

Las medidas son propias, hechas sobre un modelo de superficie de 30 m. Son para apreciar el arte: no son datos oficiales ni sirven para navegar.

Datos: Copernicus WorldDEM-30 © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados.
