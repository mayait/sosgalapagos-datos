#!/bin/sh
# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
# Corre todas las láminas, una detrás de otra, con el candado de memoria de la Mac.
set -e
cd "$(dirname "$0")"
PY=datos/venv/bin/python
for t in "v1 840" "v2 840" "v3 700" "v1 594" "v2 594"; do
  /usr/bin/lockf -k /tmp/art-galapagos-memoria.lock $PY componer.py $t ${1:+--salida "$1"}
  echo "listo $t"
done
