#!/usr/bin/env bash
# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
#
# Reconstruye la serie de cuatro hojas (Santa Cruz, San Cristóbal, Floreana y Santiago)
# en vista previa de 2000 px, los montajes de la serie y los tres recortes al 100 % en A2.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$DIR/../.." && pwd)"
PY="${PY:-$ROOT/geodatos/.venv/bin/python}"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
ENTREGAS="${ENTREGAS:-$ROOT/entregas}"
ENTREGA="${1:-$ENTREGAS/relieve-sobre-carta/serie-de-islas-en-hojas}"

echo "=== 1. Preparar DEM Copernicus y base histórica 1953 ==="
/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10 "$PY" -I "$DIR/01_preparar_datos.py"

for isla in santa_cruz san_cristobal floreana santiago; do
  echo "=== 2. Piel cartográfica 2000 px: $isla ==="
  nice -n 10 "$PY" -I "$DIR/02_piel_cuadrangulo.py" --isla "$isla" --alto 2000

  read -r mw mh m_px margen exag < <("$PY" -c "
import json
lay = json.load(open('$DIR/render/${isla}_layout_2000.json'))
meta = json.load(open('$DIR/datos/dem/${isla}_meta.json'))
cfg = json.load(open('$DIR/islas.json'))['islas']['$isla']
print(lay['mw'], lay['mh'], meta['m_px'], meta['margen_dem'], cfg['exag'])
")

  echo "=== 3. Relieve Blender Cycles 2000 px: $isla (${mw}x${mh}) ==="
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
    "$BLENDER" -b --factory-startup -t 4 -P "$DIR/03_relieve_blender.py" -- \
    --dem "$DIR/datos/dem/${isla}_dem.npy" --m-px "$m_px" --margen "$margen" \
    --exag "$exag" --ancho "$mw" --alto "$mh" --muestras 64 \
    --salida "$DIR/render/${isla}_2000"

  echo "=== 4. Componer hoja: $isla ==="
  nice -n 10 "$PY" -I "$DIR/04_componer.py" --isla "$isla" --alto 2000 --modo reinhard \
    --salida "$DIR/salida/${isla}_2000_reinhard.png"
done

echo "=== 4b. Variante luz suave para Santa Cruz ==="
nice -n 10 "$PY" -I "$DIR/04_componer.py" --isla santa_cruz --alto 2000 --modo suave \
  --salida "$DIR/salida/santa_cruz_2000_suave.png"

mkdir -p "$ENTREGA/avances"
cp "$DIR/salida/santa_cruz_2000_reinhard.png" "$ENTREGA/avances/01-santa-cruz-hoja.png"
cp "$DIR/salida/santa_cruz_2000_suave.png" "$ENTREGA/avances/02-santa-cruz-luz-suave.png"

echo "=== 5. Piel A2 (300 ppp) de Santa Cruz + montajes + recortes 100 % ==="
/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10 \
  "$PY" -I "$DIR/02_piel_cuadrangulo.py" --isla santa_cruz --alto 7016
nice -n 10 "$PY" -I "$DIR/05_montaje_y_recortes.py" --entrega "$ENTREGA" --modo reinhard
