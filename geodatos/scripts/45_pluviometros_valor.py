# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (4/5): error de la lluvia de cada cuenca con la red de hoy y valor de información de un pluviómetro nuevo.

Modelo: Z = √(lluvia en 3 h) en un episodio fuerte, campo gaussiano estacionario con el correlograma del script 43
(ρ = (1−ν)·exp(−(h/L)^s), altura con peso κ) y un error de medida τ² = 5 % de la varianza (lo que discrepan estaciones a < 1 km).
Lo que interesa es la lluvia MEDIA de cada cuenca que drena a una zona inundable, no la de un punto.
  - Índice VOI(x) = % de la varianza (ponderada por cuenca) que quita un pluviómetro en x, dada la red existente (reducción de
    varianza de kriging). Es un ÍNDICE relativo, no una probabilidad ni una cantidad de inundaciones evitadas.
  - Contraste: información mutua con el vector de cuencas y con todo el campo de la isla (Krause et al. 2008), y entropía.
  - Robustez: el índice se repite con 300 juegos de parámetros (remuestreo de episodios del script 43) y pesos de cuenca al azar (Dirichlet);
    «frecuencia_top10» = fracción de repeticiones en que la celda queda en el 10 % mejor de la isla.
  - Validación cruzada: se predice cada estación sin ella y cada GRUPO de estaciones sin el grupo.
Cotas: datos/dem_recortes/santa_cruz_dem.tif para todo. Celda de 500 m.
Los sitios candidatos y la tabla por sitio son LOCALES (estudios/pluviometros/local/, fuera de git): llevan nombres y coordenadas de anfitriones.
Uso: .venv/bin/python -I scripts/45_pluviometros_valor.py [--sitios otro_inventario.geojson]
"""
import json
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.warp import Resampling, reproject
from scipy.stats import norm, spearmanr
from shapely.geometry import box, mapping, shape
from shapely.ops import transform as stransform, unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

warnings.filterwarnings("ignore", category=DeprecationWarning)

rng = np.random.default_rng(45); TAU = .05; NB = 300; CEL = 500.
T = Transformer.from_crs(4326, P.EPSG, always_xy=True).transform; Ti = Transformer.from_crs(P.EPSG, 4326, always_xy=True).transform
E = P.estaciones()
leer = lambda f: json.loads((P.GEO / f).read_text())["features"]

# ---------------------------------------------------------------- cuencas de interés
cp = {f["properties"]["id"]: stransform(T, shape(f["geometry"]).buffer(0)) for f in leer("estudios/santa-cruz/datos/cuencas_puntos.geojson")}
# Tomás de Berlanga: el terreno que pasa por Bellavista sale por allí (D8: 8,0–9,5 km² según el relieve y el punto)
cl = {f["properties"]["destino"]: stransform(T, shape(f["geometry"]).buffer(0)) for f in leer("capas/dem/cuencas_localidad.geojson") if f["properties"]["isla"] == "Santa Cruz"}

# peso base ∝ impacto documentado el 30-oct y el 21-nov (3 = barrio bajo el agua con rescates, 2 = desborde con viviendas aisladas, 1 = anegamiento)
CU = {"La Cascada": (unary_union([stransform(T, shape(f["geometry"]).buffer(0)) for f in leer("estudios/la-cascada/datos/cuenca_cascada.geojson")]), 3),
      "Bellavista": (cp["SC-003"], 2), "Tomás de Berlanga": (cl["Bellavista"], 2), "El Bosque y Miramar": (cp["SC-006"], 2),
      "Occidente": (unary_union([cp["SC-043"], cp["SC-024"]]), 1), "Santa Rosa": (cp["SC-036"], 1), "Las Acacias (Puerto Ayora)": (cp["SC-005"], 1), "El Cascajo": (cp["SC-042"], 1)}
NC = list(CU); W0 = np.array([CU[c][1] for c in NC], float); W0 /= W0.sum()
print({c: round(CU[c][0].area / 1e6, 2) for c in NC})

# ---------------------------------------------------------------- malla de la isla
with rasterio.open(P.DEM) as d:
    x0, y0, x1, y1 = [np.floor(v / CEL) * CEL for v in (780000, 9912000, 815000, 9950000)]
    nx, ny = int((x1 - x0) / CEL), int((y1 - y0) / CEL); tr = rasterio.Affine(CEL, 0, x0, 0, -CEL, y1)
    zg = np.full((ny, nx), np.nan, "float32"); reproject(rasterio.band(d, 1), zg, dst_transform=tr, dst_crs=f"EPSG:{P.EPSG}", resampling=Resampling.average, dst_nodata=np.nan)
    tr3 = rasterio.Affine(300, 0, x0, 0, -300, y1); z3 = np.full((int((y1 - y0) / 300), int((x1 - x0) / 300)), np.nan, "float32")
    reproject(rasterio.band(d, 1), z3, dst_transform=tr3, dst_crs=f"EPSG:{P.EPSG}", resampling=Resampling.average, dst_nodata=np.nan)
tierra = np.isfinite(zg) & (zg > .5); r, c = np.where(tierra); lon_, lat_ = Ti(x0 + CEL * (c + .5), y1 - CEL * (r + .5))
q = lon_ > -90.56; r, c = r[q], c[q]                                             # quita islotes al oeste
GX = np.c_[x0 + CEL * (c + .5), y1 - CEL * (r + .5)] / 1000; GZ = zg[r, c] / 1000; GLO, GLA = Ti(GX[:, 0] * 1000, GX[:, 1] * 1000); print(len(GX), "celdas")
BX, BZ, BM = [], [], []                                                        # puntos de 300 m de cada cuenca y matriz de promedios
for i, k in enumerate(NC):
    m = rasterize([(CU[k][0], 1)], out_shape=z3.shape, transform=tr3, all_touched=CU[k][0].area < 2e6).astype(bool) & np.isfinite(z3); rr, cc = np.where(m)
    BX.append(np.c_[x0 + 300 * (cc + .5), y1 - 300 * (rr + .5)] / 1000); BZ.append(z3[rr, cc] / 1000); BM += [i] * len(rr)
BX, BZ, BM = np.vstack(BX), np.concatenate(BZ), np.array(BM); PB = np.stack([(BM == i) / (BM == i).sum() for i in range(len(NC))])


def rho(Xa, Za, Xb, Zb, q):
    L, s, nu, ka = q; h = np.sqrt(((Xa[:, None] - Xb[None]) ** 2).sum(-1) + (ka * (Za[:, None] - Zb[None])) ** 2); return (1 - nu) * np.exp(-(h / L) ** s)


SX = {e: (np.array([E.x[e], E.y[e]]) / 1000, (E.z[e] if np.isfinite(E.z[e]) else 5) / 1000) for e in E.index}
LOC = P.EST / "local"; pk = next(f for f in json.loads((LOC / "entrada/estaciones_actuales.geojson").read_text())["features"] if f["properties"]["id"] == "en_instalacion")      # anfitrión: su nombre y su ubicación son locales
SX["en_instalacion"] = (np.array(T(*pk["geometry"]["coordinates"])) / 1000, pk["properties"]["altitud_dem_m"] / 1000)
HOY = ["evolucion", "casa_marina", "epmapasc_espol", "M0191", "miconia", "n_glps09", "n_glps06"]
REDES = {"hoy segura": HOY, "hoy + Los Guayabillos": HOY + ["n_glps05"], "hoy + Guayabillos + en instalación": HOY + ["n_glps05", "en_instalacion"],
         "30-oct (antes del corte)": ["evolucion", "epmapasc_espol", "M0191", "miconia", "n_glps09", "n_glps05", "n_glps06", "manzanillo_espol"],
         "21-nov": ["evolucion", "casa_marina", "epmapasc_espol", "pa_weatherlink", "miconia", "n_glps09", "n_glps06"],
         "todo reparado + en instalación": HOY + ["n_glps05", "n_glps01", "manzanillo_espol", "en_instalacion"]}


class Campo:
    """Covarianzas condicionadas a una red para un juego de parámetros."""
    def __init__(s, q, media_desconocida=False):
        s.q = q; s.mu = 4.0 if media_desconocida else 0.0                       # varianza de una media común sin conocer (kriging ordinario ≈)
        s.gg = None; s.gb = rho(GX, GZ, BX, BZ, q) @ PB.T + s.mu; s.bb = PB @ rho(BX, BZ, BX, BZ, q) @ PB.T + s.mu

    def red(s, est, extra=()):
        X = np.array([SX[e][0] for e in est] + [GX[i] for i in extra]); Z = np.array([SX[e][1] for e in est] + [GZ[i] for i in extra])
        K = rho(X, Z, X, Z, s.q) + s.mu; np.fill_diagonal(K, 1 + s.mu + TAU); K = np.linalg.inv(K)
        kb = rho(X, Z, BX, BZ, s.q) @ PB.T + s.mu; kg = rho(X, Z, GX, GZ, s.q) + s.mu
        s.Sb = s.bb - kb.T @ K @ kb; s.Sgb = s.gb - kg.T @ K @ kb; s.vg = 1 + s.mu - np.einsum("ij,ik,kj->j", kg, K, kg); s.kg, s.K = kg, K
        return s

    def voi(s, w):
        g = s.Sgb ** 2 / (s.vg[:, None] + TAU); return 100 * g @ w / (np.diag(s.Sb) @ w)

    def mi_cuencas(s):
        S = s.Sb + 1e-3 * np.eye(len(NC)); Si = np.linalg.inv(S); a = np.einsum("ij,jk,ik->i", s.Sgb, Si, s.Sgb) / (s.vg + TAU); return -.5 * np.log(np.clip(1 - a, 1e-9, 1))

    def mi_campo(s, paso=3):
        """Krause: H(x | red) − H(x | red y el resto de la isla), con el resto muestreado cada 1,5 km."""
        j = np.flatnonzero((r % paso == 0) & (c % paso == 0)); Kgj = rho(GX, GZ, GX[j], GZ[j], s.q) + s.mu - s.kg.T @ s.K @ s.kg[:, j]
        Kjj = Kgj[j].copy(); Kjj[np.diag_indices(len(j))] = s.vg[j] + TAU; Q = np.linalg.inv(Kjj); a = np.einsum("ij,jk,ik->i", Kgj, Q, Kgj)
        v = s.vg - a; pos = {k: i for i, k in enumerate(j)}                                              # si x está en la muestra, se quita a sí misma
        for k, i in pos.items(): v[k] = 1 / Q[i, i] - TAU
        return .5 * np.log((s.vg + TAU) / (np.clip(v, 1e-6, None) + TAU))


PR = pd.read_csv(P.DATOS / "parametros_remuestreo.csv"); AJ = json.loads((P.DATOS / "estructura.json").read_text())["ajustes"]
cen = {D: tuple(AJ[f"fuerte_{D}h"][k] for k in ("L_km", "s", "nu", "kappa")) for D in (1, 3, 6)}
rem = {D: PR[PR.horas == D][["L_km", "s", "nu", "kappa"]].to_numpy()[:NB] for D in (1, 3, 6)}
sal = {"parametros_centrales": cen, "cuencas": {k: dict(area_km2=CU[k][0].area / 1e6, peso=W0[i]) for i, k in enumerate(NC)}}

# ---------------------------------------------------------------- validación cruzada
LL, COB = P.leer_series(); LL, COB = LL["2026-05-01":], COB["2026-05-01":]; lab, _ = P.episodios_fuertes(LL, COB); cv, cvres = [], {}
EV = ["evolucion", "casa_marina", "epmapasc_espol", "pa_weatherlink", "M0191", "miconia", "n_glps09", "n_glps05", "manzanillo_espol"]
COSTA = [e for e in EV if P.GRUPO[e] == "costa sur"]
for D in (1, 3):
    R = P.ventanas(LL[EV], COB[EV], D); ep = lab.rolling(D, min_periods=1).max().reindex(R.index).fillna(-1).astype(int); m = (ep >= 0) & (R.max(axis=1) >= 1); R, ep = R[m], ep[m]
    Y = np.sqrt(R); mu, sd = np.nanmean(Y.to_numpy()), np.nanstd(Y.to_numpy()); cvres[f"media_raiz_{D}h"], cvres[f"sd_raiz_{D}h"] = mu, sd
    for esq in ("una estación", "un grupo"):
        for e in EV:
            fuera = {e} if esq == "una estación" else {k for k in EV if P.GRUPO[k] == P.GRUPO[e]}
            if esq == "un grupo" and len(fuera) == 1: continue
            for i, (t, y) in enumerate(Y.iterrows()):
                o = [k for k in EV if k not in fuera and np.isfinite(y[k])]
                if not np.isfinite(y[e]) or len(o) < 2: continue
                X = np.array([SX[k][0] for k in o]); Z = np.array([SX[k][1] for k in o]); xe, ze = SX[e]
                K = rho(X, Z, X, Z, cen[D]); np.fill_diagonal(K, 1 + TAU); k = rho(X, Z, xe[None], np.array([ze]), cen[D])[:, 0]; w = np.linalg.solve(K, k)
                pr = mu + w @ (y[o].to_numpy(float) - mu); v = (1 + TAU - w @ k) * sd ** 2; ce = o[int(np.argmin(((X - xe) ** 2).sum(1)))]
                cv.append(dict(horas=D, esquema=esq, estacion=e, ep=int(ep.iloc[i]), obs=y[e] ** 2, pred=max(pr, 0) ** 2, z=(y[e] - pr) / np.sqrt(v), y=y[e], yp=pr, cercana=y[ce] ** 2, dcerca=np.sqrt(((X - xe) ** 2).sum(1).min())))
cv = pd.DataFrame(cv); fil = []


def resumen(g):
    f = g[g.obs >= 10 * (1 if g.horas.iloc[0] == 1 else 2)]; ev = g.pred >= 30 * (1 if g.horas.iloc[0] == 1 else 2); al = g.obs >= 30 * (1 if g.horas.iloc[0] == 1 else 2)
    return pd.Series(dict(n=len(g), episodios=g.ep.nunique(), vecina_km=round(g.dcerca.median(), 1), rmse_mm=np.sqrt(((g.obs - g.pred) ** 2).mean()), eam_mm=(g.obs - g.pred).abs().mean(), rmse_vecina_mm=np.sqrt(((g.obs - g.cercana) ** 2).mean()),
                          habilidad=1 - ((g.y - g.yp) ** 2).sum() / ((g.y - g.y.mean()) ** 2).sum(), var_z=(g.z ** 2).mean(), n_fuertes=len(f), sesgo_fuertes_mm=(f.pred - f.obs).mean(), eam_fuertes_mm=(f.pred - f.obs).abs().mean(), n_alto=int(al.sum()), alto_visto=int((al & ev).sum())))


t = pd.DataFrame([dict(horas=k[0], esquema=k[1], estacion=k[2]) | resumen(g).round(2).to_dict() for k, g in cv.groupby(["horas", "esquema", "estacion"])]); t["estacion"] = t.estacion.map(P.CORTO); t.to_csv(P.DATOS / "validacion_cruzada.csv", index=False); print(t.to_string())
u = np.arange(21)
for (D, esq), g in cv.groupby(["horas", "esquema"]):
    b = [];
    for _ in range(400):
        s = rng.choice(g.ep.unique(), g.ep.nunique()); h = pd.concat([g[g.ep == k] for k in s]); b.append([np.sqrt(((h.obs - h.pred) ** 2).mean()), (h.z ** 2).mean()])
    b = np.percentile(b, [5, 95], axis=0); a = resumen(g); cvres[f"{D}h, sin {esq}"] = dict(a.round(3)) | dict(rmse_ic90=b[:, 0].tolist(), var_z_ic90=b[:, 1].tolist()); print(D, esq, a.round(2).to_dict(), b.round(2).tolist())
sal["validacion_cruzada"] = cvres
INFL = float(cvres["3h, sin un grupo"]["var_z"]); sal["inflacion_varianza"] = INFL  # la varianza de kriging se corrige por lo que falla de verdad

# ---------------------------------------------------------------- error por cuenca con cada red
err = []
for D in (1, 3):
    sd = cvres[f"sd_raiz_{D}h"]; C0 = Campo(cen[D]); CB = [Campo(tuple(q)) for q in rem[D][:120]]
    for rn, est in REDES.items():
        f0 = np.diag(C0.red(est).Sb) / np.diag(C0.bb); fb = np.array([np.diag(k.red(est).Sb) / np.diag(k.bb) for k in CB]); s0 = np.sqrt(np.diag(C0.Sb) * max(INFL, 1)) * sd
        for i, k in enumerate(NC):
            m0 = 30. * (1 if D == 1 else 2); lo, hi = [max(np.sqrt(m0) + a * s0[i], 0) ** 2 for a in (-1.645, 1.645)]
            lo_, hi_ = np.percentile(fb[:, i], [5, 95]); err.append(dict(horas=D, red=rn, cuenca=k, area_km2=round(CU[k][0].area / 1e6, 1), varianza_sin_explicar_pct=round(100 * f0[i], 1), ic90_lo=round(100 * lo_, 1), ic90_hi=round(100 * hi_, 1),
                            si_estima_mm=m0, real_lo90_mm=round(lo), real_hi90_mm=round(hi)))
err = pd.DataFrame(err); err.to_csv(P.DATOS / "error_por_cuenca.csv", index=False); print(err[err.horas == 3].pivot(index="cuenca", columns="red", values="varianza_sin_explicar_pct").to_string()); print(err[(err.red == "hoy segura")].to_string())

# ---------------------------------------------------------------- valor de información
base = "hoy segura"; capas = {}; K0 = Campo(cen[3]).red(REDES[base]); v0 = K0.voi(W0); capas["voi_pct"] = v0; capas["var_kriging"] = K0.vg
mb, mc = K0.mi_cuencas(), K0.mi_campo(); capas["im_cuencas"], capas["im_campo"] = mb, mc
top = lambda v, p=.1: v >= np.quantile(v, 1 - p); med = lambda v: dict(lon=float(GLO[v.argmax()]), lat=float(GLA[v.argmax()]), z_m=float(1000 * GZ[v.argmax()]))
F = np.zeros(len(GX)); FF = np.zeros(len(GX)); VB = []; BP = []
for j, q in enumerate(rem[3]):
    k = Campo(tuple(q)).red(REDES[base]); VB.append(k.voi(W0)); FF += top(VB[-1]); w = rng.dirichlet(np.ones(len(NC))); v = k.voi(w); F += top(v); BP.append(v.argmax())
VB = np.array(VB); capas["voi_p05"], capas["voi_p95"] = np.percentile(VB, [5, 95], axis=0); capas["frecuencia_top10"] = F / len(rem[3]); capas["frecuencia_top10_peso_base"] = FF / len(rem[3])
for et, rn in (("voi_con_guayabillos", "hoy + Los Guayabillos"), ("voi_con_guayabillos_y_en_instalacion", "hoy + Guayabillos + en instalación")):
    capas[et] = Campo(cen[3]).red(REDES[rn]).voi(W0)
sal["metodos"] = {"mejor_celda": {n: med(v) | dict(valor=float(v.max())) for n, v in (("reducción de varianza", v0), ("información mutua con las cuencas", mb), ("información mutua con el campo (Krause)", mc), ("entropía (varianza de kriging)", K0.vg))},
                  "spearman_con_voi": {n: float(spearmanr(v0, v)[0]) for n, v in (("im_cuencas", mb), ("im_campo", mc), ("entropia", K0.vg))},
                  "coincidencia_top10_con_voi": {n: float((top(v0) & top(v)).sum() / top(v0).sum()) for n, v in (("im_cuencas", mb), ("im_campo", mc), ("entropia", K0.vg))}}
print(json.dumps(sal["metodos"], ensure_ascii=False, indent=1, default=float))
sens = {}
for n, (q, mu, w, red) in {"central 3 h": (cen[3], 0, W0, base), "1 h": (cen[1], 0, W0, base), "6 h": (cen[6], 0, W0, base), "sin altura": ((cen[3][0], cen[3][1], cen[3][2], 0.), 0, W0, base), "altura fuerte (κ=40)": ((cen[3][0], cen[3][1], cen[3][2], 40.), 0, W0, base),
                             "L ÷ 2": ((cen[3][0] / 2, *cen[3][1:]), 0, W0, base), "L × 2": ((cen[3][0] * 2, *cen[3][1:]), 0, W0, base), "media desconocida": (cen[3], 1, W0, base), "cuencas con el mismo peso": (cen[3], 0, np.ones(len(NC)) / len(NC), base),
                             "solo La Cascada": (cen[3], 0, np.eye(len(NC))[0], base), "solo Bellavista": (cen[3], 0, np.eye(len(NC))[1], base), "red + Los Guayabillos": (cen[3], 0, W0, "hoy + Los Guayabillos"), "red + Guayabillos + en instalación": (cen[3], 0, W0, "hoy + Guayabillos + en instalación")}.items():
    v = Campo(q, bool(mu)).red(REDES[red]).voi(w); sens[n] = med(v) | dict(voi_max=float(v.max()), spearman=float(spearmanr(v0, v)[0]), top10_comun=float((top(v0) & top(v)).sum() / top(v0).sum())); print(n, {a: round(b, 3) for a, b in sens[n].items()})
sal["sensibilidad"] = sens

# reparar frente a comprar: qué quita cada opción, con intervalo
op = []
ej = {"Los Guayabillos (vigilar que siga bien)": "n_glps05", "Cerro Crocker (reparar)": "n_glps01", "El Manzanillo (arreglar la transmisión)": "manzanillo_espol", "Estación en instalación": "en_instalacion", "Erna (recuperar)": "pa_weatherlink"}
vt = lambda C, est: np.diag(C.red(est).Sb) @ W0
CB = [Campo(tuple(q)) for q in rem[3][:150]]; C0 = Campo(cen[3])
def anota(n, est, tipo, ex=(), lon=None, lat=None, z=None, base_=HOY):
    otras = {}
    for et, rn in (("voi_con_guayabillos", "hoy + Los Guayabillos"), ("voi_con_guayabillos_y_en_instalacion", "hoy + Guayabillos + en instalación")):
        B_ = REDES[rn]; nu_ = [e for e in est if e not in B_]; otras[et] = round(100 * (1 - (np.diag(C0.red(B_ + nu_, ex).Sb) @ W0) / vt(C0, B_)), 1) if nu_ or ex else 0.0
    a = 100 * (1 - (np.diag(C0.red(base_ + est, ex).Sb) @ W0) / vt(C0, base_)); b = [100 * (1 - (np.diag(k.red(base_ + est, ex).Sb) @ W0) / vt(k, base_)) for k in CB]
    op.append(dict(opcion=n, tipo=tipo, lon=lon, lat=lat, z_m=z, voi_pct=round(a, 1), ic90_lo=round(np.percentile(b, 5), 1), ic90_hi=round(np.percentile(b, 95), 1)) | otras)
for n, e in ej.items(): lo, la = Ti(*(SX[e][0] * 1000)); anota(n, [e], "existente", lon=round(lo, 4), lat=round(la, 4), z=round(1000 * SX[e][1]))
i = int(v0.argmax()); anota("mejor celda nueva", [], "nuevo", (i,), round(GLO[i], 4), round(GLA[i], 4), round(1000 * GZ[i]))
cand = pathlib.Path(sys.argv[sys.argv.index("--sitios") + 1]) if "--sitios" in sys.argv else LOC / "entrada/inventario_1.geojson"
for f in (json.loads(cand.read_text())["features"] if cand.exists() else []):
    p = f["properties"]; lo, la = f["geometry"]["coordinates"][:2]; SX["c_" + p["id"]] = (np.array(T(lo, la)) / 1000, p["altitud_dem_m"] / 1000); anota(p["nombre"], ["c_" + p["id"]], "candidato", lon=lo, lat=la, z=p["altitud_dem_m"])
op = pd.DataFrame(op).sort_values("voi_pct", ascending=False); op.to_csv(LOC / "valor_por_opcion.csv", index=False)      # local: lleva nombres y coordenadas de anfitriones
print(op.head(30).to_string())

# secuencia voraz: 1.º, 2.º, 3.º… pluviómetro nuevo
sec = []
for rn in ("hoy segura", "hoy + Los Guayabillos", "hoy + Guayabillos + en instalación"):
    ex = []; v00 = np.diag(C0.red(REDES[rn]).Sb) @ W0; vb0 = [np.diag(k.red(REDES[rn]).Sb) @ W0 for k in CB[:80]]
    for paso in range(5):
        v = C0.red(REDES[rn], ex).voi(W0); i = int(v.argmax()); ex.append(i); ac = 100 * (1 - np.diag(C0.red(REDES[rn], ex).Sb) @ W0 / v00); b = [100 * (1 - np.diag(k.red(REDES[rn], ex).Sb) @ W0 / u) for k, u in zip(CB[:80], vb0)]
        sec.append(dict(red_base=rn, orden=paso + 1, lon=round(GLO[i], 4), lat=round(GLA[i], 4), z_m=round(1000 * GZ[i]), reduccion_acumulada_pct=round(ac, 1), ic90_lo=round(np.percentile(b, 5), 1), ic90_hi=round(np.percentile(b, 95), 1)))
sec = pd.DataFrame(sec); sec.to_csv(P.DATOS / "secuencia_nuevos.csv", index=False); print(sec.to_string())

# ---------------------------------------------------------------- salidas de la malla
G = pd.DataFrame(dict(lon=GLO.round(5), lat=GLA.round(5), z_m=(1000 * GZ).round()))
for n, v in capas.items(): G[n] = np.round(v, 4)
G.to_csv(P.DATOS / "valor_informacion_malla_500m.csv", index=False)
fe = []
for (x, y), fila in zip(GX * 1000, G.to_dict("records")):
    g = stransform(lambda a, b: tuple(np.round(v, 5) for v in Ti(a, b)), box(x - 250, y - 250, x + 250, y + 250)); fe.append(dict(type="Feature", geometry=mapping(g), properties={k: fila[k] for k in ("z_m", "voi_pct", "voi_p05", "voi_p95", "frecuencia_top10", "var_kriging", "voi_con_guayabillos", "voi_con_guayabillos_y_en_instalacion")}))
(P.DATOS / "valor_informacion_malla_500m.geojson").write_text(json.dumps(dict(type="FeatureCollection", name="valor_informacion", nota="Índice relativo, no probabilidad: % de la varianza de la lluvia (3 h, episodios fuertes) media de las cuencas de interés que quitaría un pluviómetro en la celda con la red de hoy. Modelo propio de SOS Galápagos, no dato oficial.", features=fe), ensure_ascii=False))
(P.DATOS / "cuencas_interes.geojson").write_text(json.dumps(dict(type="FeatureCollection", features=[dict(type="Feature", geometry=mapping(stransform(lambda a, b: tuple(np.round(v, 5) for v in Ti(a, b)), CU[k][0].simplify(15))), properties=dict(cuenca=k, area_km2=round(CU[k][0].area / 1e6, 2), peso=round(W0[i], 3))) for i, k in enumerate(NC)]), ensure_ascii=False))
for n in ("voi_pct", "frecuencia_top10", "var_kriging"):
    a = np.full((ny, nx), np.nan, "float32"); a[r, c] = capas[n]
    with rasterio.open(P.DATOS / f"{n}_500m.tif", "w", driver="GTiff", height=ny, width=nx, count=1, dtype="float32", crs=f"EPSG:{P.EPSG}", transform=tr, nodata=np.nan, compress="deflate") as o: o.write(a, 1)
P.escribir_json("valor_informacion.json", sal)
