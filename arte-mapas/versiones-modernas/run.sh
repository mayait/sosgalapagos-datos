#!/bin/sh
# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0. Uso: sh run.sh <v1|v2|v3> [nombre.png]  (una versión a la vez, con nice)
W=${GEODATOS_DESCARGAS:-geodatos/descargas}/mapa-madera
OUT=${OUT:-${ENTREGAS:-entregas}/versiones-modernas/hipsometrico-vibrante/prueba}
cd "$(dirname "$0")"
nice -n 10 ~/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I hipso.py --version "$1" \
  --cop $W/dem --gmrt $W/bati/gmrt_high.tif --fuentes $W/fuentes \
  --emblema ${ENTREGAS:-entregas}/carta-galapagos/emblema-art-galapagos.svg \
  --salida "$OUT" --nombre "${2:-$1.png}"
