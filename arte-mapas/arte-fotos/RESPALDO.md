# Respaldo del 20-dic-2026

Arte con fotos («Archivo Vivo · Galápagos» y otras series de pósters con fotos y láminas históricas de dominio público, más fondos hechos con Nano Banana). **No está en el catálogo**: falta que Julián diga si es una pieza. Sale del espacio `prowfish` (carpeta `arte-fotos/` en la raíz), sin subir. Las tipografías (Cormorant Garamond, Jost, Old Standard) no se suben porque venían sin su licencia: son OFL y se bajan de Google Fonts a `fuentes/`. No había claves en el código.

Copiado tal cual, sin ejecutarlo, en la rama común `arte/en-proceso`; solo se cambió esto:

- Las rutas personales del Mac de Julián se cambiaron por variables de entorno con un valor por omisión: `ENTREGAS` (carpeta de entregas), `GEODATOS_DESCARGAS` (`geodatos/descargas`), `ARTE_TRABAJO` (carpeta de trabajo temporal), `ARTE_MAPAS` y `REPO`. La lista está en `arte-mapas/LEEME.md`.
- No se suben renders, escaneos ni rejillas: se quedan en la carpeta de entregas.

Todos los guiones compilan (`python -m py_compile`); ninguno se ha vuelto a correr después del cambio de rutas. Quien retome la pieza debe correrlos una vez y comprobar que encuentra sus archivos.
