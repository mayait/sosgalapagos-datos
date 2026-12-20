# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""FitzRoy por zonas · color de época: la tierra que dibujó FitzRoy (máscara y altura), para saber dónde va cada aguada.

La costa es la de la carta, no la de hoy: el mar se «inunda» por el papel en blanco hasta la línea de costa.
Los rótulos, sondas y líneas que quedan dentro del mar se quitan con una apertura; los islotes que el relieve
no levanta (Tower, Daphne…) entran por su lugar en la carta, porque un colorista sí los habría pintado.
"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from tinta import BASE, Tinta

# Islotes sin relieve, por un punto de su dibujo (px del escaneo) y el radio donde se buscan.
ISLOTES = [(4055, 2870, 75), (3075, 4552, 14), (3101, 4554, 14), (2164, 5543, 20), (2086, 5519, 14), (2118, 5521, 12),
           (2235, 5518, 12), (2590, 5112, 14), (2510, 4553, 14), (4990, 5400, 12), (3592, 4892, 10), (4715, 6680, 26)]


# Mar entre la costa oeste de Narborough y el marco: una mancha del papel lo hace parecer tierra. Polígono en px del escaneo.
MAR_MANCHADO = [(240, 4455), (249, 4457), (274, 4477), (289, 4510), (291, 4557), (289, 4600), (294, 4632), (317, 4649), (340, 4679),
                (364, 4712), (383, 4755), (383, 4762), (380, 4800), (180, 4800), (180, 4455)]

# Letras y señales pegadas a una costa que la máscara tomaba por tierra: (x0, y0, x1, y1).
NO_ES_TIERRA = [(4792, 6780, 4900, 6840)]


def disco(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def alturas(caja):
    """Cota del relieve (m) en la caja, a la resolución del escaneo."""
    x0, y0, x1, y1 = caja
    z = np.zeros((y1 - y0, x1 - x0), np.float32)
    aj = json.load(open(os.path.join(BASE, "1841", "ajuste.json")))
    alt = np.load(os.path.join(BASE, "1841", "alturas.npz"))
    for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
        a, b, c, d = max(ya, y0), min(yb, y1), max(xa, x0), min(xb, x1)
        if b > a and d > c:
            s = (slice(a - y0, b - y0), slice(c - x0, d - x0))
            z[s] = np.maximum(z[s], alt[f"z{k}"][a - ya:b - ya, c - xa:d - xa])
    return z


def tierra(T, m=300):
    """(máscara de tierra, cotas, caja) de la zona de la Tinta T, con m px de margen."""
    x0, y0, x1, y1 = T.caja
    ma = [min(m, x0 - T.ox), min(m, y0 - T.oy), min(m, T.ox + T.a.shape[1] - x1), min(m, T.oy + T.a.shape[0] - y1)]
    caja = (x0 - ma[0], y0 - ma[1], x1 + ma[2], y1 + ma[3])
    a = T.a[caja[1] - T.oy:caja[3] - T.oy, caja[0] - T.ox:caja[2] - T.ox]
    z = alturas(caja)
    rel = z > 0.5
    papel = ~ndi.binary_closing(a > 0.28, structure=np.ones((3, 3), bool))
    et, _ = ndi.label(papel)
    n = np.bincount(et.ravel())
    dentro = np.bincount(et[ndi.binary_erosion(rel, iterations=6)].ravel(), minlength=len(n))
    mar = (n > 12000) & (dentro < 0.35 * n)
    mar[0] = False
    mar = mar[et]
    if caja[0] < 244:
        mar[:, :244 - caja[0]] = True                      # la escala graduada de la izquierda
    # La línea de costa tiene huecos: lo que el relieve tiene bien adentro es tierra aunque el mar se cuele.
    t = ~mar | (ndi.binary_erosion(rel, iterations=7) & ~ndi.binary_erosion(mar, iterations=12))
    t = ndi.binary_opening(t, structure=disco(6))
    et, _ = ndi.label(t)
    n = np.bincount(et.ravel())
    con = np.bincount(et[rel].ravel(), minlength=len(n))
    vale = con > 0.30 * n
    vale[0] = False
    t = ndi.binary_fill_holes(vale[et])
    if caja[0] < 244:
        p = Image.new("1", (t.shape[1], t.shape[0]), 0)
        ImageDraw.Draw(p).polygon([(x - caja[0], y - caja[1]) for x, y in MAR_MANCHADO], fill=1)
        t = ndi.binary_opening(t & ~np.asarray(p), structure=disco(3))
        et, _ = ndi.label(t)
        n = np.bincount(et.ravel())
        n[0] = 0
        t = (n > 1500)[et] | (t & (np.arange(t.shape[1]) + caja[0] > 400))
    for xa, ya, xb, yb in NO_ES_TIERRA:
        t[max(ya - caja[1], 0):max(yb - caja[1], 0), max(xa - caja[0], 0):max(xb - caja[0], 0)] = False
    tinta = ndi.binary_fill_holes(ndi.binary_closing(a > 0.28, iterations=1))
    for x, y, r in ISLOTES:
        i, j = x - caja[0], y - caja[1]
        if r < i < t.shape[1] - r and r < j < t.shape[0] - r:
            s = (slice(j - r, j + r + 1), slice(i - r, i + r + 1))
            c = ndi.binary_opening(tinta[s] & disco(r), structure=disco(2 if r < 30 else 5))
            e, k = ndi.label(c)
            if k:
                c = e == 1 + int(np.argmax(ndi.sum(c, e, range(1, k + 1))))
                t[s] |= ndi.binary_fill_holes(c)
    return t, z, caja
