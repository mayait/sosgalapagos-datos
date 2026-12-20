# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Relieve en STL · genera las piezas: positivo, positivo ligero y molde, y comprueba cada archivo en disco.

  DEM_DIR=… python arte-mapas/relieve-stl/generar.py SALIDA [calderas | isabela-y-fernandina | archipielago | …]
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alturas as A  # noqa: E402
import malla as M  # noqa: E402
from comprobar import comprueba  # noqa: E402

TRABAJO = os.environ.get("TRABAJO", os.path.join(A.RAIZ, "geodatos", "descargas", "relieve-stl"))


def pieza(z, tam, inf, carpeta, nombre, borde_max=None, fuera=None):
    os.makedirs(carpeta, exist_ok=True)
    g = np.hypot(*np.gradient(z, tam[1] / (z.shape[0] - 1), tam[0] / (z.shape[1] - 1)))
    inf = {**inf, "cara_mm": [round(v, 1) for v in tam], "relieve_mm": round(float(z.max()), 2),
           "pendiente_max": round(float(np.degrees(np.arctan(g.max()))), 1), "archivos": {}}
    for tipo, tol, tope in (("positivo", .01, 2_000_000), ("ligero", .05, 200_000), ("molde", .01, 2_000_000)):
        sup, tol = M.solido(z, tam, tol, tope, borde_max, fuera)
        V, F = M.molde(sup) if tipo == "molde" else M.positivo(sup)
        ruta = os.path.join(carpeta, f"{nombre}_{tipo}.stl")
        M.escribe_stl(ruta, V, F, f"{nombre} {tipo} mm. Copernicus DEM GLO-30. SOS Galapagos USFQ")
        r = comprueba(ruta, tipo == "molde")
        r["tolerancia_mm"] = round(tol, 4)
        inf["archivos"][tipo] = r
        assert r["cerrado"], (ruta, r)
    print(nombre, inf["relieve_mm"], "mm", {k: (v["triangulos"], v["MB"], v["mm"], v["volumen_ml"]) for k, v in inf["archivos"].items()},
          "pend", inf["pendiente_max"], flush=True)
    return inf


def plancha(hs, lado):
    """Las doce en una sola placa, con la retícula del póster (3 × 4, hueco del 17,4 % del cuadro)."""
    n, hueco = 1024, 178
    R, C = 4992, 3840                                               # múltiplos de 128 celdas
    g = np.zeros((R + 1, C + 1), np.float32)
    mi, mj = (R - 4 * n - 3 * hueco) // 2, (C - 3 * n - 2 * hueco) // 2
    for k, (h, *_) in enumerate(hs.values()):
        i, j = mi + (k // 3) * (n + hueco), mj + (k % 3) * (n + hueco)
        g[i:i + n + 1, j:j + n + 1] = h + 1.0                       # cada cuadro asoma 1 mm: así se lee el marco
    c = lado / n
    # Los bordes que cortan terreno alto caen hacia el hueco en talud; dentro del cuadro no se toca nada.
    g = -A.limita(-g, np.tan(np.radians(A.PENDIENTE)), c, c)
    return g, (C * c, R * c)


def main():
    sal, que = sys.argv[1], sys.argv[2:] or ["calderas", *A.PIEZAS["islas"]["sitios"]]
    os.makedirs(TRABAJO, exist_ok=True)
    rj = os.path.join(TRABAJO, "medidas.json")
    res = json.load(open(rj)) if os.path.exists(rj) else {}
    for q in que:
        if q == "calderas":
            P = A.PIEZAS["calderas"]
            for lado in P["tamanos_mm"]:
                hs = {c: A.caldera(c, lado) for c in P["sitios"]}
                tope = max(max(h[0].max(), h[-1].max(), h[:, 0].max(), h[:, -1].max()) for h, *_ in hs.values())
                if lado == P["tamanos_mm"][0]:
                    n = "calderas-las-doce_plancha"
                    g, tam = plancha(hs, lado)
                    inf = {"nombre": "Las doce en una plancha", "exageracion": P["exag"], "escala": round(P["lado_m"] * 1000 / lado)}
                    np.save(os.path.join(TRABAJO, n + ".npy"), g)
                    res[n] = pieza(g, tam, inf, os.path.join(sal, "2-las-doce-en-una-plancha"), n)
                    del g
                for k, (c, (h, tam, fuera, inf)) in enumerate(hs.items(), 1):
                    n = f"caldera-{k:02d}-{c}_{lado}mm"
                    np.save(os.path.join(TRABAJO, n + ".npy"), h)
                    res[n] = pieza(h, tam, inf, os.path.join(sal, f"1-calderas_{lado}mm"), n, float(tope) + .5, fuera)
        else:
            o = list(A.PIEZAS["islas"]["sitios"]).index(q) + 3
            for lado in A.PIEZAS["islas"]["tamanos_mm"]:
                h, tam, _, inf = A.isla(q, lado)
                if h.max() < 6:                                     # encargo: nunca menos de 6 mm de relieve
                    ex = np.ceil(A.PIEZAS["islas"]["exag"] * 6.2 / h.max() * 2) / 2
                    h, tam, _, inf = A.isla(q, lado, float(ex))
                n = f"{q}_{lado}mm"
                np.save(os.path.join(TRABAJO, n + ".npy"), h)
                res[n] = pieza(h, tam, inf, os.path.join(sal, f"{o}-{q}"), n)
        json.dump(res, open(rj, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
