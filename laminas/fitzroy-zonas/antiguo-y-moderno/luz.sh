#!/bin/sh
# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
# Luz de las zonas (Isabela dos veces: con fondo marino y con el mar llano) en un solo turno de Blender. Uso: lockf -k /tmp/art-galapagos-blender.lock sh luz.sh [escala]
AQUI=$(dirname "$0")
B="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
E=${1:-1.3}
for z in '"oeste","exag":8' '"oeste","exag":8,"salida":"oeste_llano","mar":false' '"sureste","exag":9' '"centro","exag":9,"mar":false' '"norte","exag":10'; do
  "$B" -b --factory-startup -P "$AQUI/luz_blender.py" -- "{\"zona\":$z,\"escala\":$E}" | grep -E "franja|listo|Error|vértices" || exit 1
done
