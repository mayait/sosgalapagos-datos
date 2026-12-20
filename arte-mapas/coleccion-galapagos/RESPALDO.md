# Respaldo del 20-dic-2026

Colección Galápagos: acercamientos de la carta de 1953 con relieve, con la identidad de «Volcanes del oeste». **No está en el catálogo**: falta que Julián diga si es una pieza. Sale del espacio `prowfish` (rama `mayait/relieve-moderno-carta-antigua`, PR 166), sin subir. Lee `arte-mapas/volcanes-del-oeste/descargas/` (de la 166). La carpeta `trabajo/` (280 MB de rejillas) no se sube.

Copiado tal cual, sin ejecutarlo, en la rama común `arte/en-proceso`; solo se cambió esto:

- Las rutas personales del Mac de Julián se cambiaron por variables de entorno con un valor por omisión: `ENTREGAS` (carpeta de entregas), `GEODATOS_DESCARGAS` (`geodatos/descargas`), `ARTE_TRABAJO` (carpeta de trabajo temporal), `ARTE_MAPAS` y `REPO`. La lista está en `arte-mapas/LEEME.md`.
- No se suben renders, escaneos ni rejillas: se quedan en la carpeta de entregas.

Todos los guiones compilan (`python -m py_compile`); ninguno se ha vuelto a correr después del cambio de rutas. Quien retome la pieza debe correrlos una vez y comprobar que encuentra sus archivos.
