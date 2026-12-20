# Respaldo del 20-dic-2026

FitzRoy por zonas: composiciones. Sale del espacio `kraken` (rama local `mayait/laminas-posters-zonas-carta`, sobre el PR 162). Importa el código de `arte-mapas/hoja-antigua-relieve/` (antes `laminas/hoja-antigua-relieve/`), que entra con «arte/ordenar»; ya apunta a la carpeta nueva.

Copiado tal cual, sin ejecutarlo, en la rama común `arte/en-proceso`; solo se cambió esto:

- Las rutas personales del Mac de Julián se cambiaron por variables de entorno con un valor por omisión: `ENTREGAS` (carpeta de entregas), `GEODATOS_DESCARGAS` (`geodatos/descargas`), `ARTE_TRABAJO` (carpeta de trabajo temporal), `ARTE_MAPAS` y `REPO`. La lista está en `arte-mapas/LEEME.md`.
- No se suben renders, escaneos ni rejillas: se quedan en la carpeta de entregas.

Todos los guiones compilan (`python -m py_compile`); ninguno se ha vuelto a correr después del cambio de rutas. Quien retome la pieza debe correrlos una vez y comprobar que encuentra sus archivos.
