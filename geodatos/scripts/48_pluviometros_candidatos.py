# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (6): lista única de sitios candidatos, a partir de dos inventarios independientes.

- Une por UBICACIÓN (< 250 m y < 40 m de desnivel), nunca por nombre: un mismo nombre aparece en lugares distintos en cada inventario.
- Clase frente al requisito firme de energía e internet (manda el peor de los dos):
    cumple con evidencia = los dos «sí» con fuente publicada; probable = hay indicio de los dos; no cumple = alguno «no»; preguntar al Parque = instalación del propio Parque
    sin indicio de servicios (se resuelve preguntando); sin verificar = el resto.
  Las evidencias «altas» del segundo inventario se deducen del tipo de sitio y no traen fuente: no suben de clase a nadie.
- zona: sector y franja de cota; grupo: sitios a < 1 km y < 100 m de desnivel (enlace completo). En la optimización entra uno por grupo y clase.
Entradas y salidas LOCALES (estudios/pluviometros/local/, fuera de git): llevan nombres y coordenadas de anfitriones.
Uso: .venv/bin/python -I scripts/48_pluviometros_candidatos.py
"""
import json
import pathlib
import sys

import numpy as np
import rasterio
from pyproj import Transformer
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

LOC = P.EST / "local"; T = Transformer.from_crs(4326, P.EPSG, always_xy=True).transform
leer = lambda n: json.loads((LOC / "entrada" / n).read_text())
dem = rasterio.open(P.DEM); cota = lambda lo, la: float(next(dem.sample([(lo, la)]))[0])
CLASES = ["cumple con evidencia", "probable", "preguntar al Parque", "sin verificar", "no cumple"]


def clase(en, it):
    if "no" in (en, it): return CLASES[4]
    if en == it == "sí": return CLASES[0]
    return CLASES[1] if {en, it} <= {"sí", "probable"} else CLASES[3]


def zona(lo, la, z):
    if la > -.60 or (z >= 440 and la > -.632): return "norte"
    if z >= 650: return "cumbre"
    if z >= 440 and -90.36 < lo < -90.29: return "cabecera de Bellavista (450–620 m)"
    if lo <= -90.385: return "Santa Rosa y oeste"
    if lo <= -90.345: return "ladera oeste (130–340 m)" if z < 450 else "norte de Miconia (450–620 m)"
    if z < 90: return "Puerto Ayora y costa"
    if lo > -90.295: return "El Cascajo y este (240–440 m)"
    if z < 160: return "vía Puerto Ayora–Bellavista (110–155 m)"
    return "Bellavista (170–220 m)" if z < 240 else "Bellavista–El Camote (270–390 m)"


a1, a2, aj = leer("inventario_1.geojson"), leer("inventario_2.geojson"), leer("ajustes_candidatos.json"); sit = []
for f in a1["features"]:
    p = f["properties"]; lo, la = f["geometry"]["coordinates"][:2]
    sit.append(dict(id=p["id"], nombre=p["nombre"], tipo=p["tipo_anfitrion"], lon=lo, lat=la, energia=p["energia"], internet=p["internet"], evidencia=p["evidencia"], exposicion=p["exposicion"],
                    acceso=p["acceso_seguridad"], precision_m=p["precision_m"], confianza=p["confianza"], inventarios="1", nota=aj["notas"].get(p["id"], p.get("nota", ""))))
XY = np.array([T(s["lon"], s["lat"]) for s in sit]); Z = np.array([cota(s["lon"], s["lat"]) for s in sit]); unidos = []
rosa = T(-90.4076, -.6516)
for f in a2["features"]:
    p = f["properties"]; lo, la = f["geometry"]["coordinates"][:2]
    if p.get("estado") == "en_instalacion": continue                              # ya es parte de la red
    x = np.array(T(lo, la)); d = np.hypot(*(XY - x).T); i = int(d.argmin())
    if d[i] < 250 and abs(Z[i] - cota(lo, la)) < 40:
        sit[i]["inventarios"] = "1 y 2"; unidos.append((p["id"], sit[i]["id"], round(d[i]))); continue
    urbano = (la < -.733 and cota(lo, la) < 60) or np.hypot(*(x - rosa)) < 500      # institución o negocio dentro de un centro poblado: indicio, no prueba
    v = "probable" if urbano else "no verificado"
    sit.append(dict(id=p["id"].lower().replace("-", "_"), nombre=p["nombre"], tipo=p["categoria"], lon=lo, lat=la, energia=v, internet=v, evidencia="Solo en el segundo inventario; " + ("dentro de un centro poblado con servicios." if urbano else "sin fuente publicada de energía ni de internet."),
                    exposicion="No evaluada.", acceso="Permiso por gestionar.", precision_m=p["precision_m"], confianza="baja", inventarios="2", nota=""))
for p in aj["nuevos"]:
    sit.append(dict(id=p["id"], nombre=p["nombre"], tipo=p["tipo_anfitrion"], lon=p["lon"], lat=p["lat"], energia=p["energia"], internet=p["internet"], evidencia=p["evidencia"], exposicion="Abierta (imagen satelital).",
                    acceso="Por gestionar.", precision_m=100, confianza="baja", inventarios="este estudio", nota=""))
for s in sit:                                                                     # correcciones de la revisión independiente del 23-dic-2026
    q = aj["cambios"].get(s["id"], {}); s |= {k: v for k, v in q.items() if k != "evidencia_mas"}; s["evidencia"] = (s["evidencia"] + " " + q.get("evidencia_mas", "")).strip()
XY = np.array([T(s["lon"], s["lat"]) for s in sit]); Z = np.array([max(cota(s["lon"], s["lat"]), 1) for s in sit])
D = np.maximum(np.hypot(*(XY[:, None] - XY[None]).transpose(2, 0, 1)) / 1000, abs(Z[:, None] - Z[None]) / 100); np.fill_diagonal(D, 0)
g = fcluster(linkage(squareform(D, checks=False), "complete"), 1.0, "distance")
E = P.estaciones(); hoy = ["evolucion", "casa_marina", "epmapasc_espol", "miconia", "n_glps09", "n_glps06"]; ex = E.loc[hoy, ["x", "y"]].to_numpy()
for i, s in enumerate(sit):
    d = np.hypot(*(ex - XY[i]).T)
    s |= dict(cota_m=round(Z[i]), clase="preguntar al Parque" if s["id"] in aj["preguntar_al_parque"] else clase(s["energia"], s["internet"]), zona=zona(s["lon"], s["lat"], Z[i]), grupo=int(g[i]), estacion_operativa_cercana=P.CORTO[hoy[int(d.argmin())]], dist_estacion_operativa_km=round(d.min() / 1000, 2))
fc = dict(type="FeatureCollection", name="candidatos_clasificados", nota="Trabajo de gabinete de SOS Galápagos, no oficial: ningún sitio se visitó ni se habló con ningún anfitrión. Cotas del relieve de Santa Cruz (Copernicus GLO-30 / DTM 1 m SGIAR). Ubicaciones: OpenStreetMap (ODbL), IGM y MSP.",
          features=[dict(type="Feature", geometry=dict(type="Point", coordinates=[round(s["lon"], 6), round(s["lat"], 6)]), properties={k: v for k, v in s.items() if k not in ("lon", "lat")}) for s in sit])
(LOC / "capas").mkdir(parents=True, exist_ok=True); (LOC / "capas/candidatos_clasificados.geojson").write_text(json.dumps(fc, ensure_ascii=False, indent=1))
import pandas as pd
t = pd.DataFrame(sit); print(len(a1["features"]), len(a2["features"]), "→", len(t), "| unidos:", len(unidos)); print(t.clase.value_counts().to_string()); print(t.groupby(["zona", "clase"]).size().unstack(fill_value=0).to_string())
print("uniones:", unidos); print(t.sort_values(["zona", "cota_m"])[["id", "cota_m", "clase", "zona", "grupo", "inventarios"]].to_string())
(LOC / "resumen_candidatos.json").write_text(json.dumps(dict(inventario_1=len(a1["features"]), inventario_2=len(a2["features"]), unidos=len(unidos), total=len(t), clases=t.clase.value_counts().to_dict(), grupos=int(g.max()),
    cabecera_450_620={c: int(((t.zona == "cabecera de Bellavista (450–620 m)") & (t.clase == c)).sum()) for c in CLASES}), ensure_ascii=False, indent=1))
