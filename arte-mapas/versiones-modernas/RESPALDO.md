# Respaldo del 20-dic-2026

Versiones modernas: hipsométrico vibrante (descartado por Julián) y tablero de referencias (se conserva). `hipso.py` y `run.sh` salen del espacio `leviathan` (rama local `mayait/versiones-entrega-comun`, carpeta `arte-mapas/hipsometrico-vibrante/`); `montar_hojas.py` sale de `entregas/versiones-modernas/referencias/`. Las rejillas de `datos/` (39 MB) no se suben; `hipso.py` las rehace.

Copiado tal cual, sin ejecutarlo, en la rama común `arte/en-proceso`; solo se cambió esto:

- Las rutas personales del Mac de Julián se cambiaron por variables de entorno con un valor por omisión: `ENTREGAS` (carpeta de entregas), `GEODATOS_DESCARGAS` (`geodatos/descargas`), `ARTE_TRABAJO` (carpeta de trabajo temporal), `ARTE_MAPAS` y `REPO`. La lista está en `arte-mapas/LEEME.md`.
- No se suben renders, escaneos ni rejillas: se quedan en la carpeta de entregas.

Todos los guiones compilan (`python -m py_compile`); ninguno se ha vuelto a correr después del cambio de rutas. Quien retome la pieza debe correrlos una vez y comprobar que encuentra sus archivos.
