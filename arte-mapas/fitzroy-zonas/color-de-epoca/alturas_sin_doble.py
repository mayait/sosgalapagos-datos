# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""FitzRoy por zonas · color de época: alturas sin islas repetidas, antes de pedirle la luz a Blender.

Los parches de `alturas2.npz` son rectángulos que se solapan: el de Isabela trae también media Fernandina y la punta de
Santiago. Dos mallas casi iguales en el mismo sitio se hacen sombra entre sí y la luz sale con bandas negras y puntitos.
Aquí cada isla se queda solo en el parche que la trae más completa. Además, en Fernandina el relieve de hoy se sale por
el oeste de la costa que dibujó FitzRoy: se lleva a cero hasta la costa de la carta.

  HOJA_DIR=…/hoja-antigua python alturas_sin_doble.py SALIDA/alturas2.npz
"""
import json
import os
import sys

import numpy as np
from scipy import ndimage as ndi

import costa
import tinta as ti

D = os.path.join(ti.BASE, "1841")
sal = sys.argv[1]
if os.path.islink(sal):
    sys.exit(f"{sal} es un enlace a los datos de otra carpeta: quítalo antes para no escribir a través de él")
par = json.load(open(os.path.join(D, "ajuste.json")))["parches"]
alt = {k: v.astype(np.float32) for k, v in np.load(os.path.join(D, "alturas2.npz")).items()}
F = 2
X, Y = max(p[2] for p in par) * F, max(p[3] for p in par) * F
todo = np.zeros((Y, X), bool)
vent = []
for k, (xa, ya, xb, yb) in enumerate(par, start=1):
    h, w = alt[f"z{k}"].shape
    s = (slice(ya * F, ya * F + h), slice(xa * F, xa * F + w))
    vent.append(s)
    todo[s] |= alt[f"z{k}"] > 0
et, n = ndi.label(todo, structure=np.ones((3, 3)))
cuanto = np.stack([np.bincount(et[s][alt[f"z{k}"] > 0], minlength=n + 1) for k, s in enumerate(vent, start=1)])
duena = cuanto.argmax(0)
for k, s in enumerate(vent, start=1):
    z = alt[f"z{k}"]
    fuera = (z > 0) & (duena[et[s]] != k - 1)
    z[fuera] = 0
    print(f"parche {k}: {int(fuera.sum())} celdas repetidas fuera")

g = np.load(os.path.join(ti.TRABAJO, "tierra_oeste.npz"))     # la costa de la carta (la guarda lamina.py)
xa, ya, xb, yb = par[4]
c = g["c"]
t = g["t"][ya - c[1]:yb - c[1], xa - c[0]:xb - c[0]]
adentro = np.clip(ndi.distance_transform_edt(t) / 22.0, 0, 1)
baja = ndi.zoom(adentro * adentro * (3 - 2 * adentro), F, order=1)
z = alt["z5"]
h, w = min(z.shape[0], baja.shape[0]), min(z.shape[1], baja.shape[1])
oeste = np.clip((520 * F - (np.arange(w) + xa * F)) / (80.0 * F), 0, 1)      # solo la costa oeste
z[:h, :w] *= 1 - oeste * (1 - baja[:h, :w])
np.savez_compressed(sal, **{k: v.astype(np.float32) for k, v in alt.items()})
print("listo:", sal)
