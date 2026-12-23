# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (10): ¿se ve el terreno libre entre un equipo autónomo y un punto con internet?

Perfil sobre el modelo de superficie de 30 m, con curvatura terrestre (radio 4/3) y el 60 % de la primera zona de Fresnel a 915 MHz. Antena del equipo a 3 m y
la del otro extremo a 10 m. No es un estudio de radio: no modela árboles más finos que la celda, ruido ni permisos; solo descarta los enlaces que tapa una loma.
Los puntos se leen de local/entrada/ajustes_recomendacion.json («enlace»); entrada y salida son locales.
Uso: .venv/bin/python -I scripts/52_pluviometros_enlace.py
"""
import json
import pathlib
import sys

import numpy as np
import rasterio
from pyproj import Transformer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

LOC = P.EST / "local"; T = Transformer.from_crs(4326, P.EPSG, always_xy=True).transform; Ti = Transformer.from_crs(P.EPSG, 4326, always_xy=True).transform
CU = json.loads((LOC / "entrada/ajustes_recomendacion.json").read_text())["enlace"]; PT = {f["properties"]["id"]: f["geometry"]["coordinates"] for f in json.loads((LOC / "capas/candidatos_clasificados.geojson").read_text())["features"]}
d = rasterio.open(P.DEM); o = {}
for a in CU["equipos"]:
    for b in CU["destinos"]:
        p, q = np.array(T(*PT[a])), np.array(T(*PT[b])); L = float(np.hypot(*(q - p))); n = max(int(L / 20), 10); t = np.linspace(0, 1, n + 1); xy = p[None] + t[:, None] * (q - p)[None]
        z = np.array([v[0] for v in d.sample(list(zip(*Ti(xy[:, 0], xy[:, 1]))))], float); s = t * L; ray = (z[0] + 3) + t * ((z[-1] + 10) - (z[0] + 3)); curva = s * (L - s) / (2 * 6371000 * 4 / 3); f = .6 * np.sqrt(.3276 * s * (L - s) / L)
        libre = (ray - curva - z); m = (s > 60) & (s < L - 60); o[f"{a}|{b}"] = dict(km=round(L / 1000, 2), despeje_minimo_m=round(float(libre[m].min()), 1), despeje_menos_fresnel_m=round(float((libre - f)[m].min()), 1), a_km_del_equipo=round(float(s[m][(libre - f)[m].argmin()] / 1000), 2), despejado=bool((libre - f)[m].min() > 0))
        print(a, b, o[f"{a}|{b}"])
(LOC / "enlaces.json").write_text(json.dumps(o, ensure_ascii=False, indent=1))
