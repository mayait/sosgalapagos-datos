# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Saca la tinta de la carta núm. 1798 (1908) sin su papel: una plancha en grises para estampar en la lámina 2.

    python 05_carta.py <full.jpg de purl.stanford.edu/xm057sb2070>
"""
import os, sys
import numpy as np, cv2
T = os.environ.get("GABINETE", os.path.expanduser("~/.cache/gabinete"))
X, Y, W, H = 5143, 3056, 8227, 11245                       # ventana: de Culpepper a San Cristóbal

a = cv2.imread(sys.argv[1])[Y:Y + H, X:X + W, 2].astype(np.float32)     # canal rojo: borra casi todo el papel pardo
p = cv2.resize(a, (W // 16, H // 16), interpolation=cv2.INTER_AREA)
p = cv2.morphologyEx(p, cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
p = cv2.GaussianBlur(p, (0, 0), 14)
fondo = cv2.resize(p, (W, H), interpolation=cv2.INTER_LINEAR)
a = cv2.GaussianBlur(a, (0, 0), .7) / fondo
t = np.clip((.90 - a) / .34, 0, 1)                          # .90: el grano del papel queda fuera
for x, y in ((7222, 108), (2497, 1070)):                    # dos manchas de óxido del papel
    cv2.circle(t, (x, y), 70, 0, -1)
# motas sueltas: grupos diminutos sin nada alrededor
z = cv2.dilate((t > .12).astype(np.uint8), np.ones((61, 61), np.uint8))
n, et = cv2.connectedComponents(z)
area = np.bincount(et.ravel(), weights=(t > .12).ravel())
t[(area < 320)[et]] = 0
cv2.imwrite(f"{T}/planchas/carta1908.png", (t * 255).astype(np.uint8))
print(t.shape, round(float((t > .5).mean()), 4))
