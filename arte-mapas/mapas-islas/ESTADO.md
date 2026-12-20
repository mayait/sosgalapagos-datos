# Estado de las láminas artísticas (pausado el 19-dic-2026 por orden del coordinador)

**Hecho**
- `arte-mapas/mapas-islas/laminas.py` (datos, veriles vectoriales, composición, título, pie) y `arte-mapas/mapas-islas/relieve_blender.py` (relieve 3D con Cycles: pases «sol» y «cielo»).
- Datos en `geodatos/descargas/laminas/` (fuera de git): costa OSM, Copernicus GLO-30, GMRT de Santa Cruz (61 m) y de todo el archipiélago (122 m, respaldo), fuentes Cormorant Garamond y Jost.
- Siete islas y siete paletas definidas. Borrador 01 de Santa Cruz en `~/.orca/bots/sosgalapagos/entregas/mapas-islas/avances/`.
- Blender se lanza con `lockf -k /tmp/art-galapagos-blender.lock` y `-t 4`; la vista previa es de 1500 × 2000 px.

**Borrador 02 de Santa Cruz entregado el 19-dic (forma ×6,5, detalle ×6, sol a 32°); espero respuesta del coordinador.**

**Lo que iba a hacer**
- Borrador 02 de Santa Cruz (render sin terminar): exageración a dos escalas (forma ×11, detalle ×6), sol a 27°, veriles más gruesos, más cortes en el fondo del noreste, encuadre más cerrado y créditos más grandes.
- Luego: las otras seis islas en borrador, las paletas, el render a 300 ppp (solo con visto bueno), hojas de contacto, recortes al 100 %, LEEME, `.gitignore` de `arte-mapas/mapas-islas/salida/` y el PR.

**Cómo se retoma** (desde la raíz del worktree; falta el enlace `geodatos/.venv` → `~/dev/sosgalapagos-datos/geodatos/.venv`, ya creado aquí)

    geodatos/.venv/bin/python -I arte-mapas/mapas-islas/laminas.py santa-cruz clasica --rehacer-relieve

Sale `arte-mapas/mapas-islas/salida/santa-cruz-clasica.png`. Nada está en git todavía (carpeta `laminas/` sin añadir).

**Respuesta al borrador 02 (19-dic): la receta sirve con cuatro ajustes, para todas las islas**
1. Aclarar la sombra densa al sur de la cumbre.
2. Tierra con más contraste: tintas hipsométricas más saturadas (verdes oliva y musgo).
3. Línea de costa más gruesa y en azul marino oscuro.
4. Créditos del pie un poco más grandes.

**Siguiente turno (cuando avisen):** aplicar los cuatro ajustes en `laminas.py`, sacar en borrador las otras seis islas y rehacer Santa Cruz:

    geodatos/.venv/bin/python -I arte-mapas/mapas-islas/laminas.py serie --rehacer-relieve

**Ronda 2 entregada (19-dic):** siete borradores a 75 ppp en `avances/` (03 a 09) y hoja de conjunto (10), con la receta del banco de relieve (bumping 50 %, sol 25°, disco 3°, 65/35 sol-cielo, tono por percentiles). Espero respuesta. Pendiente conocido: raya del multihaz de GMRT arriba en el archipiélago; todas las paletas para Santa Cruz y San Cristóbal; render a 300 ppp; contactos; recortes; LEEME; PR.

**Respuesta a la ronda 2 (19-dic):** aprobada. En espera de que Julián elija las paletas; no sacar aún Santa Cruz y San Cristóbal en todas. Para el siguiente turno: quitar la raya de sonda de GMRT del archipiélago y vigilar que la sombra de la cumbre de Santa Cruz no se empaste.
