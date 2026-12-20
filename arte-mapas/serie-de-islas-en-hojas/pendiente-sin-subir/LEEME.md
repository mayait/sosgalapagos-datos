# Pendiente de la PR 167 (serie de islas en hojas)

Cambios que estaban sin subir en el espacio `batfish` (rama `mayait/relieve-moderno-carta-antigua-4`, commit `e5609163`) el 20-dic-2026. Se guardan aquí para no perderlos y para no chocar con la rama de la PR 167.

- Guiones y datos nuevos: `A01_preparar_planos.py`, `A02_componer_y_masters.py`, `C01_masters_serie_C.py`, `tinta_litografica.py`, `prueba_paletas_y_suite_en.py`, `prueba_tinta_puerto_ayora.py`, `islas_en.json`, `serie_A_planos_1953.json`.
- `02_piel_cuadrangulo.patch`: el cambio sin subir a `02_piel_cuadrangulo.py` (se aplica con `git apply` en la rama de la 167).

Quien retome la 167: mueve estos archivos a `arte-mapas/serie-de-islas-en-hojas/`, aplica el parche y borra esta carpeta. Las rutas personales se cambiaron por variables de entorno (`ENTREGAS`, `GEODATOS_DESCARGAS`). Compilan; no se han corrido.
