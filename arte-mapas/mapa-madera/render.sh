#!/bin/sh
# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
# Lanza Blender en cola (un solo Blender a la vez en la máquina) y con 4 hilos.
# Uso: ./render.sh --vista frente --ancho 2000 --muestras 64 --salida salida/vistas/frente.png
cd "$(dirname "$0")" || exit 1
exec /usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 -P 04_blender.py -- "$@"
