# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Costa real (OpenStreetMap, ODbL) de Isabela y Fernandina en mm de la lámina 1."""
import json, os
import numpy as np, cv2
import shapely.geometry as sg
from shapely.affinity import affine_transform
GEO = os.environ.get("GEODATOS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../geodatos"))
ESC, LON0, LAT0, X0, Y0 = 780, -91.22, .17, 420.5, 88


def mm(lon, lat):
    return X0 + (lon - LON0) * ESC, Y0 + (LAT0 - lat) * ESC


def islas():
    d = json.load(open(GEO + "/capas/osm/islas.geojson"))
    r = {}
    for f in d["features"]:
        g = affine_transform(sg.shape(f["geometry"]), [ESC, 0, 0, -ESC, X0 - LON0 * ESC, Y0 + LAT0 * ESC])
        for p in getattr(g, "geoms", [g]):
            if -91.75 < (p.centroid.x - X0) / ESC + LON0 < -90.75 and p.area > 3 and (p.centroid.x - X0) / ESC + LON0 < -90.78:
                r.setdefault(f["properties"]["name"], []).append(p)
    return r


def mascara(polis, w, h, e):
    m = np.zeros((h, w), np.uint8)
    for p in polis:
        cv2.fillPoly(m, [np.round(np.array(p.exterior.coords) * e * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    return m
