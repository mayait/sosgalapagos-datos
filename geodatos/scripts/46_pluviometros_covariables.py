# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (5/5): qué aportan el satélite y el pronóstico, y contraste independiente con el reanálisis GAR.

1. GOES-19, fuera de muestra: la regla v1 (topes < 221 K en ≥ 10 % de la zona, persistencia de 3 h), congelada el 4-nov, frente a los
   episodios fuertes de nov–dic-2026. Sin RRQPE, que no llega desde el 2-nov. El archivo solo trae agregados por zona: no hay
   campo espacial, así que NO se puede usar como covariable de un kriging.
2. Pronóstico: consenso y probabilidad publicada frente a la lluvia medida, y si los modelos distinguen arriba de abajo.
3. GAR (WRF 2 km, lluvia diaria, 5 años; lluvia MODELADA): estructura espacial en días fuertes y mapa de valor de información con
   su covarianza empírica, sin correlograma. Sirve para ver si las zonas elegidas dependen de nuestro modelo.
Uso (después del 45): .venv/bin/python -I scripts/46_pluviometros_covariables.py
"""
import io
import json
import pathlib
import sys
import warnings
import zipfile

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from shapely.geometry import Point, shape

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

warnings.filterwarnings("ignore")
rng = np.random.default_rng(46); sal = {}
E = P.estaciones(); LL, COB = P.leer_series(); LL, COB = LL["2026-05-01":], COB["2026-05-01":]; z = zipfile.ZipFile(P.ZIP); leer = lambda n: pd.read_csv(io.BytesIO(z.read(n)))
ALTA, COSTA = ["miconia", "n_glps09"], ["evolucion", "casa_marina", "epmapasc_espol", "M0191", "pa_weatherlink"]
R1, R3 = P.ventanas(LL, COB, 1, paso=5), P.ventanas(LL, COB, 3, paso=5)


def auc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, bool)
    if y.sum() == 0 or (~y).sum() == 0: return np.nan
    r = pd.Series(s).rank().to_numpy(); return (r[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())


def ic(f, n, k=1000):
    v = [f(rng.integers(0, n, n)) for _ in range(k)]; return np.nanpercentile(v, [5, 95]).tolist()


# ---------------------------------------------------------------- 1. satélite
g = leer("estimaciones/satelite_goes.csv"); g["t"] = pd.to_datetime(g.ts_utc, utc=True).dt.floor("10min"); sat = {}
for zona, est in (("la-cascada", COSTA + ["n_glps05"]), ("santa-cruz-alta", ALTA + ["n_glps05"])):
    s = g[(g.zona == zona) & (g.variable == "frio_pct")].groupby("t").valor.max().asfreq("10min"); vig = (s >= 10).rolling(19, min_periods=1).max().astype(bool); a, b = s.index[0], s.index[-1]
    f = ((R1[est].max(axis=1) >= 15) | (R3[est].max(axis=1) >= 30))[a:b]; ll = P.episodios(f.astype(float).resample("10min").max(), seco_h=36, umbral=.5); ev = []
    for k in range(ll.max() + 1):
        t0, t1 = ll.index[ll == k][[0, -1]]; w = vig[t0 - pd.Timedelta(hours=6):t0]; act = vig.asof(t0); ini = None
        if act:
            q = vig[:t0][::-1]; ini = q.index[np.argmin(q.to_numpy())] if (~q).any() else q.index[-1]
        ev.append(dict(inicio=t0.strftime("%Y-%m-%dT%H:%MZ"), R3h=round(float(R3[est][t0:t1 + pd.Timedelta(hours=3)].max().max()), 1), activa_al_empezar=bool(act), adelanto_h=round((t0 - ini).total_seconds() / 3600, 1) if act else None, activa_durante=bool(vig[t0:t1].any())))
    ev = pd.DataFrame(ev); lab = P.episodios(vig.astype(float), seco_h=1, umbral=.5); fal = sum(not f[lab.index[lab == k][0]:lab.index[lab == k][-1] + pd.Timedelta(hours=6)].any() for k in range(lab.max() + 1))
    sat[zona] = dict(desde=str(a), hasta=str(b), episodios_fuertes=len(ev), activa_al_empezar=int(ev.activa_al_empezar.sum()), activa_en_algun_momento=int((ev.activa_durante | ev.activa_al_empezar).sum()), adelanto_mediano_h=ev.adelanto_h.median(), pct_tiempo_en_vigilancia=round(100 * vig.mean(), 1), vigilancias=int(lab.max() + 1), vigilancias_sin_lluvia_fuerte=int(fal), detalle=ev.to_dict("records"))
    print(zona, {k: v for k, v in sat[zona].items() if k != "detalle"}); print(ev.to_string())
# correlación del satélite con la lluvia de cada estación, por hora: dónde falla más
fr = g[g.variable == "frio_pct"].pivot_table(index="t", columns="zona", values="valor", aggfunc="max").resample("3h").max(); H3 = P.ventanas(LL, COB, 3); H3.index = H3.index - pd.Timedelta(hours=3); por = []
for e in ALTA + COSTA + ["n_glps05"]:
    zn = "la-cascada" if e not in ALTA else "santa-cruz-alta"; q = pd.concat([fr[zn], H3[e]], axis=1, sort=True).dropna(); q.columns = ["s", "r"]; m = q.r >= 10
    if m.sum() >= 5: por.append(dict(estacion=P.CORTO[e], n=len(q), ventanas_ge10mm_3h=int(m.sum()), con_topes_frios=int((q.s[m] >= 10).sum()), auc=round(auc(q.s, m), 2), auc_ic90=[round(v, 2) for v in ic(lambda i: auc(q.s.to_numpy()[i], m.to_numpy()[i]), len(q), 400)]))
sat["por_estacion_3h"] = por; print(pd.DataFrame(por).to_string()); sal["satelite"] = sat

# ---------------------------------------------------------------- 2. pronóstico
dia = lambda s, c: (s.fillna(0).groupby((s.index - pd.Timedelta(hours=6)).date).sum()).where(c.fillna(0).groupby((c.index - pd.Timedelta(hours=6)).date).mean() >= .8)
Dm = pd.DataFrame({e: dia(LL[e], COB[e]) for e in ALTA + COSTA}); Dm.index = pd.to_datetime(Dm.index); Dm["alta"], Dm["costa"] = Dm[ALTA].max(axis=1), Dm[COSTA].median(axis=1); Dm["alta_media"] = Dm[ALTA].mean(axis=1)
p = leer("estimaciones/pronostico_publicado.csv"); p["f"] = pd.to_datetime(p.fecha); p["e"] = pd.to_datetime(p.emitido_utc); pro = {}
for pt, ob in (("santa-rosa", "alta"), ("cascada-alta", "alta"), ("puerto-ayora", "costa")):
    for k in (0, 1, 3):
        q = p[(p.punto == pt) & (p.anticipacion_dias == k)].sort_values("e").groupby("f").first().join(Dm[ob], how="inner").dropna(subset=["prob20", ob]); y = (q[ob] >= 20).to_numpy(); s = q.prob20.to_numpy()   # primera emisión del día
        if len(q) > 10: pro[f"{pt}, día +{k}"] = dict(dias=len(q), dias_ge20=int(y.sum()), prob_media=round(float(s.mean()), 2), frecuencia=round(float(y.mean()), 2), auc=round(float(auc(s, y)), 2), auc_ic90=ic(lambda i: auc(s[i], y[i]), len(q)), brier=round(float(((s - y) ** 2).mean()), 3), brier_clima=round(float(y.mean() * (1 - y.mean())), 3))
print(pd.DataFrame(pro).T.to_string())
m = leer("estimaciones/pronostico_modelos.csv"); m = m[~m.modelo.str.startswith("conjunto")]; m["f"] = pd.to_datetime(m.fecha); esp = []
for k in (0, 1):
    q = m[m.anticipacion_dias == k].sort_values("obtenido_utc").groupby(["modelo", "f", "punto"]).mm.first().unstack("punto")
    for mo, w in q.groupby("modelo"):
        w = w.droplevel(0).join(Dm[["alta_media", "costa"]], how="inner").dropna(subset=["cascada-alta", "puerto-ayora", "santa-rosa", "alta_media", "costa"]); w = w[w[["alta_media", "costa"]].max(axis=1) >= 5]
        if len(w) >= 12: esp.append(dict(modelo=mo, anticipacion=k, dias=len(w), r_alta=round(spearmanr(w["santa-rosa"], w.alta_media)[0], 2), r_costa=round(spearmanr(w["puerto-ayora"], w.costa)[0], 2), r_diferencia_alta_costa=round(spearmanr(w["santa-rosa"] - w["puerto-ayora"], w.alta_media - w.costa)[0], 2), mm_modelo_sobre_medido=round(float(w["santa-rosa"].sum() / w.alta_media.sum()), 2), r_entre_puntos_modelo=round(spearmanr(w["santa-rosa"], w["puerto-ayora"])[0], 2), r_entre_puntos_medida=round(spearmanr(w.alta_media, w.costa)[0], 2)))
esp = pd.DataFrame(esp); print(esp.to_string()); esp.to_csv(P.DATOS / "pronostico_espacial.csv", index=False); sal["pronostico"] = dict(publicado=pro, espacial_mediana=esp.groupby("anticipacion")[["r_alta", "r_costa", "r_diferencia_alta_costa", "mm_modelo_sobre_medido", "r_entre_puntos_modelo", "r_entre_puntos_medida"]].median().to_dict("index"))
print(sal["pronostico"]["espacial_mediana"])

# ---------------------------------------------------------------- 3. GAR
GAR = P.CACHE / "gar"; fs = sorted(GAR.glob("*_d_2d_prcp_*.nc"))
if fs:
    import xarray as xr
    from pyproj import Transformer
    T = Transformer.from_crs(4326, P.EPSG, always_xy=True).transform
    hg = xr.open_dataset(GAR / "GAR_d02km_static_hgt.nc"); lm = xr.open_dataset(GAR / "GAR_d02km_static_landmask.nc"); la, lo, hz = hg.lat.values, hg.lon.values, hg.hgt.values[0]
    m = (lm.landmask.values[0] > .5) & (lo > -90.56) & (lo < -90.18) & (la > -.79) & (la < -.47); Y = np.concatenate([np.stack([d[m] for d in xr.open_dataset(f).prcp.values * 24.]) for f in fs]); X = np.c_[T(lo[m], la[m])] / 1000; Zk = hz[m] / 1000; lo, la = lo[m], la[m]
    sur = (la < -.63); q = np.nanmax(Y[:, sur], axis=1) >= 20; V = np.sqrt(np.clip(Y[q], 0, None)); print("GAR", [f.name[-7:-3] for f in fs], len(la), "celdas,", q.sum(), "días ≥ 20 mm")
    C = np.corrcoef(V.T); i, j = np.triu_indices(len(la), 1); k = sur[i] & sur[j]; i, j = i[k], j[k]; dx, dy = X[i, 0] - X[j, 0], X[i, 1] - X[j, 1]; d = np.hypot(dx, dy); dz = abs(Zk[i] - Zk[j]); cc = C[i, j]
    tb = {f"{a}-{b} km": dict(r=round(float(cc[(d >= a) & (d < b)].mean()), 2), r_misma_altura=round(float(cc[(d >= a) & (d < b) & (dz < .1)].mean()), 2), r_desnivel_mayor_300m=round(float(cc[(d >= a) & (d < b) & (dz > .3)].mean()), 2) if ((d >= a) & (d < b) & (dz > .3)).any() else None, r_este_oeste=round(float(cc[(d >= a) & (d < b) & (abs(dx) > 2 * abs(dy))].mean()), 2), r_norte_sur=round(float(cc[(d >= a) & (d < b) & (abs(dy) > 2 * abs(dx))].mean()), 2)) for a, b in ((1, 3), (3, 6), (6, 9), (9, 13), (13, 18))}
    print(pd.DataFrame(tb).T.to_string())
    # valor de información con la covarianza empírica de GAR (días fuertes), misma red y mismos pesos que el script 45
    cu = json.loads((P.DATOS / "cuencas_interes.geojson").read_text())["features"]; W = np.array([f["properties"]["peso"] for f in cu]); PB = []
    for f in cu:
        s = shape(f["geometry"]); w = np.array([s.distance(Point(a, b)) < .009 for a, b in zip(lo, la)], float)
        if w.sum() == 0: w[np.argmin([s.distance(Point(a, b)) for a, b in zip(lo, la)])] = 1
        PB.append(w / w.sum())
    PB = np.array(PB); HOY = ["evolucion", "miconia", "n_glps09", "n_glps06"]; cel = [int(np.argmin(np.hypot(X[:, 0] - E.x[e] / 1000, X[:, 1] - E.y[e] / 1000))) for e in HOY]

    def voi(V, cel=cel):
        S = np.cov(V.T); t = .05 * np.trace(S) / len(S); S = .97 * S + .03 * np.diag(np.diag(S)); K = np.linalg.inv(S[np.ix_(cel, cel)] + t * np.eye(len(cel))); A = S - S[:, cel] @ K @ S[cel]; g = A @ PB.T
        return 100 * (g ** 2 / (np.diag(A)[:, None] + t)) @ W / (np.einsum("ij,jk,ik->i", PB, A, PB) @ W)
    v = voi(V); bt = np.array([voi(V[rng.integers(0, len(V), len(V))]) for _ in range(200)]); f10 = np.mean([b >= np.quantile(b, .9) for b in bt], axis=0)
    M = pd.read_csv(P.DATOS / "valor_informacion_malla_500m.csv"); mx, my = T(M.lon.values, M.lat.values); nx = [int(np.argmin(np.hypot(mx / 1000 - a, my / 1000 - b))) for a, b in X]; vp = M.voi_pct.to_numpy()[nx]
    cg = cel + [int(np.argmin(np.hypot(X[:, 0] - E.x['n_glps05'] / 1000, X[:, 1] - E.y['n_glps05'] / 1000)))]; vg = voi(V, cg)
    t = pd.DataFrame(dict(lon=lo, lat=la, z_gar_m=1000 * Zk, voi_gar_pct=v, frecuencia_top10=f10, voi_parametrico_pct=vp, voi_gar_con_guayabillos=vg)).round(3); t.to_csv(P.DATOS / "valor_informacion_gar_2km.csv", index=False); print(t.sort_values("voi_gar_pct", ascending=False).head(12).to_string())
    sal["gar"] = dict(anios=[f.name[-7:-3] for f in fs], dias_fuertes=int(q.sum()), correlacion=tb, spearman_con_parametrico=float(spearmanr(v, vp)[0]), top10_comun=float(((v >= np.quantile(v, .9)) & (vp >= np.quantile(vp, .9))).sum() / (v >= np.quantile(v, .9)).sum()), mejor=t.loc[t.voi_gar_pct.idxmax()].to_dict()); print({k: x for k, x in sal["gar"].items() if k != "correlacion"})
P.escribir_json("covariables.json", sal)
