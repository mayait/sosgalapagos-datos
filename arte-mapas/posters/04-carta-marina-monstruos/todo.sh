#!/usr/bin/env bash
# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).

set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
PY="${PY:-geodatos/.venv/bin/python}"

echo "1/3 Descargando láminas de Garman (1899) y batimetría GMRT..."
"$PY" -I "$DIR/descargar.py"

echo "2/3 Extrayendo las 12 litografías de peces abisales a resolución nativa..."
"$PY" -I "$DIR/peces.py"

echo "3/3 Componiendo y exportando los másters A0/A1 (300 ppp), vistas y recortes..."
/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock "$PY" -I "$DIR/exportar.py" --version todas --escala 1.0
