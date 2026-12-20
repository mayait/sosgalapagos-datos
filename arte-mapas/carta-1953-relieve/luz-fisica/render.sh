#!/bin/sh
# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
# Un solo Blender a la vez en la Mac compartida. Uso: render.sh '<JSON de trabajos>'
AQUI=$(cd "$(dirname "$0")" && pwd)
exec nice -n 10 /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
  /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup -P "$AQUI/02_luz.py" -- "$1"
