# Respaldo del 20-dic-2026

AGS 1948 con relieve 3D. El guion y el LEEME estaban sueltos en `entregas/restauracion-ags1948-3d/`. El LEEME es el de entregas. Usa datos de otros espacios de trabajo (GMRT, GEBCO, el DEM de la carta náutica): ahora se buscan en `$GEODATOS_DESCARGAS` y `$ARTE_MAPAS`.

Copiado tal cual, sin ejecutarlo, en la rama común `arte/en-proceso`; solo se cambió esto:

- Las rutas personales del Mac de Julián se cambiaron por variables de entorno con un valor por omisión: `ENTREGAS` (carpeta de entregas), `GEODATOS_DESCARGAS` (`geodatos/descargas`), `ARTE_TRABAJO` (carpeta de trabajo temporal), `ARTE_MAPAS` y `REPO`. La lista está en `arte-mapas/LEEME.md`.
- No se suben renders, escaneos ni rejillas: se quedan en la carpeta de entregas.

Todos los guiones compilan (`python -m py_compile`); ninguno se ha vuelto a correr después del cambio de rutas. Quien retome la pieza debe correrlos una vez y comprobar que encuentra sus archivos.
