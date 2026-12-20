#!/bin/sh
# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
# Dibuja las tres versiones a 300 ppp y la hoja de contacto. PY es el Python del entorno (ver requirements.txt).
set -e
cd "$(dirname "$0")"
PY="${PY:-python3}"
for v in v1 v2 v3 hoja; do
  /usr/bin/lockf -k /tmp/art-galapagos-memoria.lock "$PY" $v.py 300 --final
done
