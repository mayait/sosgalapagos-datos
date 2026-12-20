# Estado (pausa del 19-dic-2026)

**Hecho**
- Fuente: no hay mapa geológico abierto de Galápagos (GVP solo da puntos; el artículo de GSA Today es CC BY-NC). Se hace la versión B: «Lavas y vegetación», con ESA WorldCover 2021 (CC BY 4.0), el relieve Copernicus GLO-30 y los volcanes del GVP.
- `guiones/preparar.py`: rejillas `salida/{archipielago,isabela}/rejilla.npz`. Hecho.
- `guiones/relieve_blender.py`: pasada de luz en gris. Pruebas en `salida/pruebas/` (montaje.png). Elegido: sol a 22° desde 315°, sol energía 0,8, cielo 0,12.
- `salida/isabela/luz_x5_e22.png`: hecho.

**Falta**
1. La luz del archipiélago (no llegó a escribirse).
2. `guiones/componer.py` (por escribir): tintas × luz, líneas de contacto, marco graduado, título grabado, leyenda en resalte, perfil Fernandina–San Cristóbal (GMRT de volute, lectura) y marca ART GALÁPAGOS.
3. Las versiones v1 a v3 (y v4), la hoja de contacto, el LEEME y el PR.

**Para retomar** (desde `arte-mapas/tematico-geologico/`)
```
/usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 \
  -P guiones/relieve_blender.py -- archipielago --exag 7 --elev 22 --muestras 20
```
Python: `~/orca/workspaces/sosgalapagos-datos/seadevil/geodatos/.venv/bin/python -I`
