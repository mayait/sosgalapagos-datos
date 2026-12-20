# Estado (19-dic-2026)

**Hecho**
- Fuente: no hay ningún mapa geológico abierto de Galápagos; se hace la versión B, «Lavas y vegetación» (ESA WorldCover 2021, Copernicus GLO-30, GMRT y GVP).
- Rejillas (`preparar.py`), luz de Isabela (`salida/isabela/luz_x5_e22.png`) y composición (`componer.py`).
- Borrador 1: Isabela y Fernandina, paleta litografía, en entregas/…/avances/01-isabela-fernandina-litografia.png.

**Falta**: la luz del archipiélago (Blender), la paleta atrevida, la hoja de contacto, el LEEME y el PR.

**Para retomar** (desde `arte-mapas/tematico-geologico/`; Python = `~/orca/workspaces/sosgalapagos-datos/seadevil/geodatos/.venv/bin/python -I`)
```
/usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 \
  -P guiones/relieve_blender.py -- archipielago --exag 7 --elev 22 --muestras 20
$PY guiones/componer.py archipielago litografia salida/archipielago/luz_x7_e22.png salida/v1.png --exag-mapa 7
$PY guiones/componer.py isabela atrevida salida/isabela/luz_x5_e22.png salida/v3.png
```

**Encargo del coordinador para el próximo turno (esperar su aviso)**
1. Relieve mucho más dramático: más exageración (probar ×10–12 en el archipiélago y ×8 en Isabela), sol más bajo (≈15°), un escalón de costa mayor y sombras más profundas en `componer.py`.
2. Rótulos de los volcanes legibles: reserva clara o fuera, con línea guía.
3. Recolocar «CANAL BOLÍVAR».
4. Lava reciente o antigua: WorldCover no las distingue; solo se separan si hay un dato abierto (no lo hay a mano) → se deja un solo tono y se dice en el LEEME.
