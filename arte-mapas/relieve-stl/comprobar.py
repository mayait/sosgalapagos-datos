# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Relieve en STL · vuelve a leer un STL del disco y comprueba que es un sólido limpio."""
import os

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from malla import TIPO


def lee(ruta):
    with open(ruta, "rb") as f:
        f.seek(80)
        n = int(np.frombuffer(f.read(4), "<u4")[0])
        a = np.fromfile(f, TIPO)
    assert len(a) == n and os.path.getsize(ruta) == 84 + 50 * n, f"{ruta}: tamaño"
    return a


def comprueba(ruta, es_molde=False):
    a = lee(ruta)
    t = a["v"].astype(np.float64)
    b = a["v"].reshape(-1, 3) + np.float32(0)                       # +0: que −0 y 0 sean el mismo vértice
    _, ids = np.unique(np.ascontiguousarray(b).view("V12").ravel(), return_inverse=True)
    F = ids.reshape(-1, 3)
    nv = int(ids.max()) + 1
    d = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]).astype(np.int64)
    ida, vuelta = np.sort(d[:, 0] * nv + d[:, 1]), np.sort(d[:, 1] * nv + d[:, 0])
    cr = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    area = np.linalg.norm(cr, axis=1) / 2
    nz = cr[:, 2] / np.maximum(2 * area, 1e-30)
    lo, hi = t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)
    f = np.unique(np.sort(F, 1), axis=0)
    r = {"triangulos": len(F), "MB": round(os.path.getsize(ruta) / 1e6, 1),
         "mm": [round(float(v), 2) for v in hi - lo],
         "aristas_abiertas": int((ida != vuelta).sum()),            # cada arista, una vez en cada sentido
         "aristas_repetidas": int((ida[1:] == ida[:-1]).sum()),
         "caras_repetidas": len(F) - len(f), "caras_sin_area": int((area < 1e-9).sum()),
         "piezas": int(connected_components(coo_matrix((np.ones(len(d), np.int8), (d[:, 0], d[:, 1])), (nv, nv)), directed=False)[0]),
         "euler": nv - len(d) // 2 + len(F),
         "volumen_ml": round(float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6000), 1)}
    if es_molde:
        # Hueco = todo menos el fondo de la caja (z = 0) y su pared de fuera. Ninguna cara puede mirar abajo.
        fuera = (t[:, :, 2].min(1) < 1e-6)
        r["hueco_mirando_abajo"] = int((nz[~fuera] < -1e-9).sum())
        r["desmoldeo_min_grados"] = round(float(np.degrees(np.arcsin(nz[~fuera].min()))), 2)
    else:
        arriba = nz > 1e-3
        p = np.degrees(np.arccos(np.clip(nz[arriba], -1, 1)))
        r["pendiente_relieve_p999"] = round(float(np.percentile(p, 99.9)), 1)
    r["cerrado"] = not (r["aristas_abiertas"] or r["aristas_repetidas"] or r["caras_repetidas"] or r["caras_sin_area"]) \
        and r["piezas"] == 1 and r["euler"] == 2 and r["volumen_ml"] > 0 and not r.get("hueco_mirando_abajo")
    return r
