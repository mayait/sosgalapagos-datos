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

`datos/` (modelo, fuentes, caché) y `salida/` no van a git. El modelo de elevación se busca en `$GEODATOS_DESCARGAS/dem` y el emblema en `$ENTREGAS/carta-galapagos/` (ver `arte-mapas/NORMAS.md`); las rutas están al principio de `medir.py` y `componer.py`. El cálculo de la luz tarda cerca de medio minuto por cuadro y se guarda en `datos/cache/`.

Las medidas son propias, hechas sobre un modelo de superficie de 30 m. Son para apreciar el arte: no son datos oficiales ni sirven para navegar.

Datos: Copernicus WorldDEM-30 © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados.

## Estado y formatos

- **terminada**.

Los archivos no van a git: están en la carpeta de entregas, en `posters/01-calderas/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `v1-hueso-y-sepia` | 594mm | JPEG, PDF, TIFF | 7016 × 7016 px, 300 ppp |
| `v1-hueso-y-sepia` | 840mm | JPEG, PDF, TIFF | 9921 × 9921 px, 300 ppp |
| `v2-grabado-de-curvas` | 594mm | JPEG, PDF, TIFF | 7016 × 7016 px, 300 ppp |
| `v2-grabado-de-curvas` | 840mm | JPEG, PDF, TIFF | 9921 × 9921 px, 300 ppp |
| `v3-dieciseis-volcanes` | 700mm | JPEG, PDF, TIFF | 8268 × 8268 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Títulos de cada isla | `componer.py`: `TITULOS` |
| Colores de papel y tinta | `componer.py`: `PAPEL`, `TINTA` |
| Hojas y tamaños | `componer.py`: `HOJAS`, `--ppp` |
| Margen del terreno | `relieve.py`: `MARGEN` |
| Perfil de color | `componer.py`: `ICC` lee el perfil sRGB de macOS (`/System/Library/ColorSync/…`): en otra máquina hay que cambiar esa ruta |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- la tabla de fuentes no tiene la columna «¿Permite venta?» con la atribución exacta de cada una: falta revisarla.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

