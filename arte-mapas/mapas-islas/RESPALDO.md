# Respaldo del 20-dic-2026

Serie de islas en cuatro paletas. Sale del espacio `seadevil` (rama local `mayait/feat-mapas-artisticos-galapagos`, carpeta `laminas/`). Se pasó a `arte-mapas/mapas-islas/`: la raíz del repositorio ahora es `parents[2]`. Las siete vistas previas en PNG de `laminas/salida/` no se suben. `ESTADO.md` es la nota que dejó el agente al pausar (19-dic).

Copiado tal cual, sin ejecutarlo, en la rama común `arte/en-proceso`; solo se cambió esto:

- Las rutas personales del Mac de Julián se cambiaron por variables de entorno con un valor por omisión: `ENTREGAS` (carpeta de entregas), `GEODATOS_DESCARGAS` (`geodatos/descargas`), `ARTE_TRABAJO` (carpeta de trabajo temporal), `ARTE_MAPAS` y `REPO`. La lista está en `arte-mapas/LEEME.md`.
- No se suben renders, escaneos ni rejillas: se quedan en la carpeta de entregas.

Todos los guiones compilan (`python -m py_compile`); ninguno se ha vuelto a correr después del cambio de rutas. Quien retome la pieza debe correrlos una vez y comprobar que encuentra sus archivos.
