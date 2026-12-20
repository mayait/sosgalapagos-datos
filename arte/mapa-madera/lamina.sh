#!/bin/sh
# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
# Renderiza la lámina de frente por teselas, una tras otra, y salta las que ya existen (se puede retomar).
# Uso: ./lamina.sh <carpeta> <ancho_px> <n> <m> [argumentos extra de 04_blender.py]
#   A0 apaisado a 300 ppp:  ./lamina.sh salida/lamina-a0 14043 6 4 --margen 0.137
#   A2 (pieza reducida):    ./lamina.sh salida/lamina-a2 7016 3 2 --margen 0.11 --factor 0.5 --texturas salida/render-reducida
cd "$(dirname "$0")" || exit 1
dir=$1; ancho=$2; n=$3; m=$4; shift 4
mkdir -p "$dir"
j=0
while [ "$j" -lt "$m" ]; do
  i=0
  while [ "$i" -lt "$n" ]; do
    if [ ! -f "$dir/hecha-$i-$j" ]; then
      ./render.sh --vista frente --ancho "$ancho" --aspecto 0.70733 --muestras 96 --tesela "$i,$j,$n,$m" --salida "$dir/t.png" "$@" > "$dir/log-$i-$j.txt" 2>&1 \
        && grep -q "escrito:" "$dir/log-$i-$j.txt" && touch "$dir/hecha-$i-$j" && echo "tesela $i,$j lista $(date +%H:%M:%S)"
    fi
    i=$((i + 1))
  done
  j=$((j + 1))
done
echo "fin $(date +%H:%M:%S)"
