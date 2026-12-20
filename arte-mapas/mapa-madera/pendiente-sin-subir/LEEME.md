# Pendiente de la PR 170 (mapa de madera)

Cambios que estaban sin subir en el espacio `weakfish` (rama `mayait/mapa-madera-galapagos`, commit `c9348902`) el 20-dic-2026. Se guardan aquí para no perderlos y para no chocar con la rama de la PR 170.

- `07_comparar.py`: guion nuevo.
- `cambios-sin-subir.patch`: los cambios a `01_descargar.py`, `04_blender.py`, `06_lamina.py` y `LEEME.md` (rutas de `arte/mapa-madera/`; tras «arte/ordenar» la carpeta es `arte-mapas/mapa-madera/`, así que se aplica con `git apply -p1 --directory=…` o antes de mover).

Quien retome la 170: aplica el parche, mueve `07_comparar.py` a la carpeta de la pieza y borra esta carpeta.
