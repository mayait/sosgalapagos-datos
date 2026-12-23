# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (2/5): estructura espacial de la lluvia en Santa Cruz.

1. Correlación entre pares de estaciones a 1, 3, 6 y 24 h, en tres clases: todas las ventanas con lluvia, episodios fuertes y
   garúa (jun–sep, fuera de los episodios fuertes, < 5 mm/h). Intervalos por remuestreo de EPISODIOS enteros, no de horas.
2. Correlograma paramétrico de los episodios fuertes, sobre √lluvia:
     ρ = (1 − ν)·exp(−(h/L)^s),  h = √(d² + (κ·Δz)²)   (d y h en km; κ = km horizontales que «valen» 1 km de altura)
   a) «compuesto» (el que se usa): mínimos cuadrados sobre las correlaciones entre pares, con el mismo peso total para cada
      tramo de distancia. Así las cinco estaciones de Puerto Ayora, a < 2 km entre sí, cuentan como un tramo y no mandan.
      Su distribución por remuestreo de episodios pasa entera al mapa de valor de información (script 45).
   b) máxima verosimilitud con s = 1, como contraste, con «media común» o «media por ventana» (kriging ordinario).
3. Anclas independientes: par diario FCD Bellavista–Puerto Ayora (1987–2019), estaciones diarias y de 5 min de San Cristóbal y
   lluvia diaria del reanálisis GAR (WRF 2 km, solo si está en cache/gar).
Uso: .venv/bin/python -I scripts/43_pluviometros_estructura.py
"""
import io
import itertools
import pathlib
import sys
import warnings
import zipfile

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

warnings.filterwarnings("ignore", category=RuntimeWarning)
rng = np.random.default_rng(20261121)
E = P.estaciones()
LL, COB = P.leer_series()
LL, COB = LL["2026-05-01":], COB["2026-05-01":]
USAR = [e for e in LL if e != "punta_estrada"]
LL, COB = LL[USAR], COB[USAR]
lab, tab = P.episodios_fuertes(LL, COB)
tab.assign(inicio_utc=tab.inicio_utc.dt.strftime("%Y-%m-%dT%H:%MZ"), fin_utc=tab.fin_utc.dt.strftime("%Y-%m-%dT%H:%MZ")).to_csv(P.DATOS / "episodios_fuertes.csv", index=False)
todos = P.episodios(P.ventanas(LL, COB, 1).max(axis=1))
print(len(tab), "episodios fuertes de", todos.max() + 1)


def boot(f, grupos, n=600):
    u = np.unique(grupos); pos = {k: np.flatnonzero(grupos == k) for k in u}; v = []
    for _ in range(n):
        v.append(f(np.concatenate([pos[k] for k in rng.choice(u, len(u))])))
    v = np.array(v, float); return np.nanpercentile(v, [5, 95]) if np.isfinite(v).sum() > n / 2 else (np.nan, np.nan)


def etiqueta(serie, t, horas):
    """Episodio de la ventana que termina en t: el de cualquier hora de dentro (el máximo índice)."""
    return serie.rolling(int(horas), min_periods=1).max().reindex(t).fillna(-1).astype(int).to_numpy()


# ---------------------------------------------------------------- 1. pares
filas = []
for D in (1, 3, 6, 24):
    R = P.ventanas(LL, COB, D)
    ef, et = etiqueta(lab, R.index, D), etiqueta(todos, R.index, D)
    mx = R.max(axis=1).to_numpy(); mes = (R.index - pd.Timedelta(hours=6)).month.to_numpy()
    clases = {"todas": mx >= 1, "fuerte": (ef >= 0) & (mx >= 1), "garua": (ef < 0) & np.isin(mes, [6, 7, 8, 9]) & (mx >= .4) & (mx < 5 * D ** .6)}
    for cl, m in clases.items():
        for a, b in itertools.combinations(USAR, 2):
            q = m & R[a].notna().to_numpy() & R[b].notna().to_numpy()
            g = np.where(ef[q] >= 0, 10000 + ef[q], et[q]); x, y = np.sqrt(R[a].to_numpy()[q]), np.sqrt(R[b].to_numpy()[q])
            if q.sum() < 12 or len(np.unique(g)) < 5: continue
            f = lambda i: np.corrcoef(x[i], y[i])[0, 1]
            lo, hi = boot(f, g)
            d = np.hypot(E.x[a] - E.x[b], E.y[a] - E.y[b]) / 1000
            filas.append(dict(horas=D, clase=cl, a=E.corto[a], b=E.corto[b], dist_km=round(d, 2), dz_m=round(abs(E.z[a] - E.z[b])),
                              grupos=" / ".join(sorted([E.grupo[a], E.grupo[b]])), ventanas=int(q.sum()), episodios=len(np.unique(g)),
                              r_raiz=round(f(np.arange(q.sum())), 3), r_lo90=round(lo, 3), r_hi90=round(hi, 3), r_spearman=round(spearmanr(x, y)[0], 3)))
pares = pd.DataFrame(filas); pares.to_csv(P.DATOS / "correlacion_pares.csv", index=False)
print(pares[(pares.clase == "fuerte") & (pares.horas == 3)].to_string())
sal = {"n_episodios_fuertes": len(tab), "n_episodios": int(todos.max() + 1)}
bins = [0, 2, 5, 8, 12, 16, 40]
res = pares[~pares.a.eq("Militar") & ~pares.b.eq("Militar")].assign(tramo=lambda t: pd.cut(t.dist_km, bins)).groupby(["clase", "horas", "tramo"], observed=True).apply(
    lambda g: pd.Series(dict(r=np.average(g.r_raiz, weights=g.ventanas), pares=len(g)))).unstack("tramo").r.round(2)
res.columns = [str(c) for c in res.columns]; print(res); res.to_csv(P.DATOS / "correlacion_por_distancia.csv")

# ---------------------------------------------------------------- 2. correlograma por máxima verosimilitud
Ls = np.geomspace(1.5, 60, 24); NU = np.array([0.01, .03, .06, .1, .15, .22, .3, .4]); KA = np.array([0, 4, 8, 12, 18, 26, 40.])
rejilla = [(L, nu, ka) for L in Ls for nu in NU for ka in KA]
SUR = [e for e in USAR if e != "n_glps06"]
xy = E.loc[SUR, ["x", "y"]].to_numpy() / 1000; zz = E.loc[SUR, "z"].to_numpy() / 1000
D2 = ((xy[:, None] - xy[None]) ** 2).sum(-1); Z2 = (zz[:, None] - zz[None]) ** 2


def rho(h, L, nu, forma="exp"):
    c = {"exp": np.exp(-h / L), "gauss": np.exp(-(h / L) ** 2), "esf": np.where(h < 2.5 * L, 1 - 1.5 * h / (2.5 * L) + .5 * (h / (2.5 * L)) ** 3, 0)}[forma]
    return (1 - nu) * c


def ajustar(D, trans="raiz", forma="exp", excluir=(), nb=400, clase="fuerte"):
    """Verosimilitud en rejilla; sumas por episodio → remuestreo de episodios casi gratis."""
    R = P.ventanas(LL[SUR], COB[SUR], D)
    ef = etiqueta(lab, R.index, D); mx = R.max(axis=1).to_numpy()
    if clase == "fuerte": m = (ef >= 0) & (mx >= 1); g = ef
    else:
        mes = (R.index - pd.Timedelta(hours=6)).month.to_numpy(); m = (ef < 0) & np.isin(mes, [6, 7, 8, 9]) & (mx >= .4) & (mx < 5 * D ** .6); g = etiqueta(todos, R.index, D)
    V = R.to_numpy()[m]; g = g[m]
    for e in excluir: V[:, SUR.index(e)] = np.nan
    Y = {"raiz": np.sqrt, "log": lambda v: np.log1p(v), "cbrt": np.cbrt}[trans](V)
    ok = np.isfinite(Y); cab = ok.sum(1) >= 2; Y, ok, g = Y[cab], ok[cab], g[cab]
    pat, inv = np.unique(ok, axis=0, return_inverse=True); inv = inv.ravel()
    eps = np.unique(g); ie = np.searchsorted(eps, g); nE = len(eps)
    G = len(rejilla); A = np.zeros((2, G, nE)); XX = np.zeros((2, G, nE, 2, 2)); XY = np.zeros((2, G, nE, 2)); LD = np.zeros((2, G, nE)); N = np.zeros((2, nE))
    for p, o in enumerate(pat):
        j = np.flatnonzero(o); w = np.flatnonzero(inv == p); y = Y[w][:, j]; X = np.c_[np.ones(len(j)), zz[j]]
        N[0] += np.bincount(ie[w], minlength=nE) * len(j); N[1] += np.bincount(ie[w], minlength=nE) * (len(j) - 1)
        nw = np.bincount(ie[w], minlength=nE); S = np.zeros((nE, len(j))); np.add.at(S, ie[w], y)
        for k, (L, nu, ka) in enumerate(rejilla):
            h = np.sqrt(D2[np.ix_(j, j)] + ka ** 2 * Z2[np.ix_(j, j)]); C = rho(h, L, nu, forma); np.fill_diagonal(C, 1)
            Q = np.linalg.inv(C); ld = np.linalg.slogdet(C)[1]; q1 = Q.sum(1)
            for v, M, l in ((0, Q, ld), (1, Q - np.outer(q1, q1) / q1.sum(), ld + np.log(q1.sum()))):
                A[v, k] += np.bincount(ie[w], np.einsum("ij,jk,ik->i", y, M, y), minlength=nE)
                XX[v, k] += nw[:, None, None] * (X.T @ M @ X); XY[v, k] += S @ M @ X; LD[v, k] += nw * l
    par = np.array(rejilla); out = {}
    pesos = np.vstack([np.ones(nE), np.array([np.bincount(rng.integers(0, nE, nE), minlength=nE) for _ in range(nb)])])
    for v, nom in ((0, "media_comun"), (1, "media_por_ventana")):
        ll = np.empty((len(pesos), G))
        for b, w in enumerate(pesos):
            a, l, n = A[v] @ w, LD[v] @ w, N[v] @ w
            xx, xy_ = np.tensordot(XX[v], w, (1, 0)), np.tensordot(XY[v], w, (1, 0))
            if v == 0: be = np.linalg.solve(xx, xy_[..., None])[..., 0]; rs = a - (be * xy_).sum(-1)
            else: rs = a - xy_[:, 1] ** 2 / xx[:, 1, 1]
            ll[b] = -n / 2 * np.log(rs / n) - l / 2
            if b == 0: s2 = rs / n; be0 = be if v == 0 else None
        k = ll.argmax(1); B = par[k[1:]]; k0 = k[0]
        d5 = np.array([np.exp(-5 / L) * (1 - nu) for L, nu, ka in B])
        out[nom] = dict(L_km=par[k0, 0], nu=par[k0, 1], kappa=par[k0, 2], sigma2=float(s2[k0]), loglik=float(ll[0, k0]),
                        beta=be0[k0].tolist() if v == 0 else None, L_ic90=np.percentile(B[:, 0], [5, 95]).tolist(), nu_ic90=np.percentile(B[:, 1], [5, 95]).tolist(),
                        kappa_ic90=np.percentile(B[:, 2], [5, 95]).tolist(), r5km=float((1 - par[k0, 1]) * np.exp(-5 / par[k0, 0])), r5km_ic90=np.percentile(d5, [5, 95]).tolist(),
                        ventanas=int(len(g)), episodios=int(nE), en_borde_L=float(np.mean((B[:, 0] <= Ls[0]) | (B[:, 0] >= Ls[-1]))))
        out[nom + "_boot"] = B
        # perfil en κ: ¿se distingue el efecto de la altura del de la distancia?
        out[nom]["dloglik_sin_altura"] = float(ll[0].max() - ll[0][par[:, 2] == 0].max())
    return out


aj, muestras = {}, []
TRAMOS = [0, 2, 4, 6, 8, 12, 16]
Lc = np.geomspace(1, 60, 60); SC = np.array([.5, .75, 1, 1.25, 1.5]); NC = np.array([0, .02, .05, .1, .15]); KC = np.array([0, 4, 8, 12, 18, 26, 40.])
gc = np.array([(L, s, nu, ka) for L in Lc for s in SC for nu in NC for ka in KC])


def curva(h, L, s, nu):
    return (1 - nu) * np.exp(-(h / L) ** s)


def compuesto(D, clase="fuerte", nb=1000, trans=np.sqrt, excluir=(), sin_altura=False):
    est = [e for e in SUR if e not in excluir]; R = P.ventanas(LL[est], COB[est], D); ef = etiqueta(lab, R.index, D); mx = R.max(axis=1).to_numpy()
    if clase == "fuerte": m = (ef >= 0) & (mx >= 1); g = ef
    else:
        mes = (R.index - pd.Timedelta(hours=6)).month.to_numpy(); m = (ef < 0) & np.isin(mes, [6, 7, 8, 9]) & (mx >= .4) & (mx < 5 * D ** .6); g = etiqueta(todos, R.index, D)
    Y = trans(R.to_numpy()[m]); eps, ie = np.unique(g[m], return_inverse=True); nE = len(eps); S, d, dz = [], [], []
    for i, j in itertools.combinations(range(len(est)), 2):
        q = np.isfinite(Y[:, i]) & np.isfinite(Y[:, j])
        if q.sum() < 12 or len(np.unique(ie[q])) < 5: continue
        x, y = Y[q, i], Y[q, j]; S.append([np.bincount(ie[q], w, nE) for w in (np.ones(q.sum()), x, y, x * x, y * y, x * y)])
        d.append(np.hypot(E.x[est[i]] - E.x[est[j]], E.y[est[i]] - E.y[est[j]]) / 1000); dz.append((E.z[est[i]] - E.z[est[j]]) / 1000)
    S = np.array(S); d, dz = np.array(d), np.array(dz); tr_ = np.digitize(d, TRAMOS)
    gg = gc[gc[:, 3] == 0] if sin_altura else gc
    M = curva(np.sqrt(d[None] ** 2 + (gg[:, 3:4] * dz[None]) ** 2), gg[:, 0:1], gg[:, 1:2], gg[:, 2:3])
    res = []
    for b in range(nb + 1):
        w = np.ones(nE) if b == 0 else np.bincount(rng.integers(0, nE, nE), minlength=nE).astype(float)
        n, sx, sy, xx, yy, xy_ = (S @ w).T
        with np.errstate(all="ignore"): r = (xy_ - sx * sy / n) / np.sqrt((xx - sx ** 2 / n) * (yy - sy ** 2 / n))
        ok = np.isfinite(r) & (n >= 8); p = np.where(ok, n, 0.)
        for t in np.unique(tr_): p[tr_ == t] /= max(p[tr_ == t].sum(), 1e-9)
        k = (((M[:, ok] - r[ok]) ** 2) @ p[ok]).argmin(); res.append(gg[k])
        if b == 0: rms = np.sqrt((((M[k, ok] - r[ok]) ** 2) @ p[ok]) / p[ok].sum()); r0, m0 = r, M[k]
    res = np.array(res); hh = np.linspace(.05, 60, 1200)
    dist = lambda q, c: float(np.interp(-c, -curva(hh, *q[:3]), hh))           # distancia (misma altura) a la que r = c
    e = np.array([[dist(q, .5), dist(q, 1 / np.e)] + [curva(x, *q[:3]) for x in (2, 5, 10)] for q in res]); ic = np.percentile(e[1:], [5, 95], axis=0).T
    o = dict(zip(("L_km", "s", "nu", "kappa"), res[0].tolist())); o |= dict(rms=float(rms), ventanas=int(m.sum()), episodios=nE, pares=len(d), dist_por_tramo=np.bincount(tr_, minlength=7)[1:].tolist())
    for i, nm in enumerate(("km_r05", "km_r1e", "r_2km", "r_5km", "r_10km")): o[nm] = float(e[0, i]); o[nm + "_ic90"] = ic[i].tolist()
    o["kappa_ic90"] = np.percentile(res[1:, 3], [5, 95]).tolist(); o["prob_kappa_0"] = float(np.mean(res[1:, 3] == 0))
    return o, res[1:], (d, dz, r0, m0)


import pickle
puntos = {}
for cl, Ds in (("fuerte", (1, 3, 6, 24)), ("garua", (1, 3, 24))):
    for D in Ds:
        o, B, pt = compuesto(D, cl); aj[f"{cl}_{D}h"] = o; puntos[(cl, D)] = (o, B, pt)
        if cl == "fuerte": muestras += [dict(horas=D, L_km=round(q[0], 3), s=q[1], nu=q[2], kappa=q[3]) for q in B]
        print(f"{cl} {D} h: r=0,5 a {o['km_r05']:.1f} km {np.round(o['km_r05_ic90'],1)}; 1/e a {o['km_r1e']:.1f} {np.round(o['km_r1e_ic90'],1)}; r(5 km)={o['r_5km']:.2f} {np.round(o['r_5km_ic90'],2)} L={o['L_km']:.1f} s={o['s']} nu={o['nu']} kappa={o['kappa']} {o['kappa_ic90']} rms={o['rms']:.3f} n={o['ventanas']}/{o['episodios']}")
pickle.dump(puntos, open(P.CACHE / "correlograma.pkl", "wb"))
pd.DataFrame(muestras).to_csv(P.DATOS / "parametros_remuestreo.csv", index=False)
sens = {}
for nom, kw in {"log(1+x)": dict(trans=np.log1p), "sin transformar": dict(trans=lambda v: v), "sin altura (κ=0)": dict(sin_altura=True), "sin Los Guayabillos": dict(excluir=["n_glps05"]),
                "sin Santa Rosa": dict(excluir=["n_glps09"]), "sin Miconia": dict(excluir=["miconia"]), "sin Cerro Crocker": dict(excluir=["n_glps01"]), "sin El Manzanillo": dict(excluir=["manzanillo_espol"])}.items():
    for D in (1, 3):
        o = compuesto(D, nb=200, **kw)[0]; sens[f"{nom}, {D} h"] = o; print("sens", nom, D, "h: r=0,5 a", round(o["km_r05"], 1), np.round(o["km_r05_ic90"], 1), "kappa", o["kappa"], "rms", round(o["rms"], 3))
mv = {}
for nom, ex_ in (("todas", []), ("una sola de Puerto Ayora", ["casa_marina", "epmapasc_espol", "pa_weatherlink", "M0191"])):
    r = ajustar(3, nb=100, excluir=ex_)
    for v in ("media_comun", "media_por_ventana"): mv[f"{nom}, {v}"] = r[v]; print("MV 3 h", nom, v, round(r[v]["L_km"], 1), np.round(r[v]["L_ic90"], 1), r[v]["kappa"])
sal["ajustes"], sal["sensibilidad"], sal["maxima_verosimilitud_3h"] = aj, sens, mv

# ---------------------------------------------------------------- 3a. FCD diario
z = zipfile.ZipFile(P.ZIP)
H = pd.read_csv(io.BytesIO(z.read("historico_lluvia_diaria.csv")), parse_dates=["fecha_local"])
F = H[H.fuente == "fcd"].pivot_table(index="fecha_local", columns="estacion", values="lluvia_mm").asfreq("D")
a, b = F["bellavista"], F["puerto-ayora"]; fcd = {"desfase_dias": {k: round(float(a.corr(b.shift(k), method="spearman")), 3) for k in (-1, 0, 1)}}
J = F[["bellavista", "puerto-ayora"]].dropna(); J.columns = ["b", "p"]; ye = J.index.year.to_numpy()
fila = lambda q: dict(n=int(len(q)), r_raiz=round(float(np.sqrt(q).corr().iloc[0, 1]), 3), r_spearman=round(float(q.corr("spearman").iloc[0, 1]), 3))
for nom, m in {"todos": np.ones(len(J), bool), "cálida ene–may": np.isin(J.index.month, [1, 2, 3, 4, 5]), "garúa jun–dic": J.index.month >= 6,
               "alguna ≥ 1 mm": J.max(axis=1).to_numpy() >= 1, "alguna ≥ 20 mm": J.max(axis=1).to_numpy() >= 20, "Niño 1997-98 y 1991-92": np.isin(ye, [1992, 1997, 1998])}.items():
    q = J[m]; fcd[nom] = fila(q); g = ye[m]; x, y = np.sqrt(q.b.to_numpy()), np.sqrt(q.p.to_numpy()); fcd[nom]["r_ic90"] = boot(lambda i: np.corrcoef(x[i], y[i])[0, 1], g, 400).tolist()
for u in (20, 40, 60):
    sb, sp = J.b >= u, J.p >= u; f1 = lambda i: (sb.to_numpy()[i] & sp.to_numpy()[i]).sum() / sb.to_numpy()[i].sum()
    f2 = lambda i: (sb.to_numpy()[i] & sp.to_numpy()[i]).sum() / sp.to_numpy()[i].sum()
    fcd[f"≥{u} mm"] = dict(dias_bellavista=int(sb.sum()), dias_ayora=int(sp.sum()), dias_ambas=int((sb & sp).sum()), P_ayora_si_bellavista=round(f1(np.arange(len(J))), 2),
                           P_ayora_si_bellavista_ic90=boot(f1, ye, 400).tolist(), P_bellavista_si_ayora=round(f2(np.arange(len(J))), 2), P_bellavista_si_ayora_ic90=boot(f2, ye, 400).tolist())
from pyproj import Transformer
ex = pd.read_csv(io.BytesIO(z.read("estaciones.csv"))).set_index("estacion"); T = Transformer.from_crs(4326, 32715, always_xy=True).transform
dkm = lambda a, b: float(np.hypot(*(np.array(T(ex.lon[a], ex.lat[a])) - np.array(T(ex.lon[b], ex.lat[b])))) / 1000)
fcd["dist_km"] = dkm("bellavista", "puerto-ayora"); sal["fcd_diario"] = fcd; print(fcd)

# ---------------------------------------------------------------- 3b. San Cristóbal
gs = H[H.fuente == "gsc"].pivot_table(index="fecha_local", columns="estacion", values="lluvia_mm").drop(columns="gsc", errors="ignore"); sc = []
for a, b in itertools.combinations([c for c in gs if gs[c].notna().sum() > 300], 2):
    q = gs[[a, b]].dropna(); q = q[(q.max(axis=1) >= 1) & (q.max(axis=1) < 400)]; f = q[q.max(axis=1) >= 20]
    sc.append(dict(horas=24, a=a, b=b, dist_km=round(dkm(a, b), 1), dz_m=abs(ex.altitud_m[a] - ex.altitud_m[b]), n=len(q), r_raiz=round(np.sqrt(q).corr().iloc[0, 1], 2), n_ge20=len(f), r_ge20=round(np.sqrt(f).corr().iloc[0, 1], 2)))
d5 = pd.concat([pd.read_csv(io.BytesIO(z.read(n))) for n in z.namelist() if n.startswith("mediciones/") and n[-11:-4] >= "2026-11"])
d5 = d5[(d5.variable == "lluvia_mm") & (d5.fuente.eq("gsc") | d5.estacion.eq("M0221"))]; d5["t"] = pd.to_datetime(d5.ts_utc, utc=True)
for D in (1, 3, 6):
    p = {e: g.set_index("t").valor.resample(f"{D}h").agg(["sum", "size"]).pipe(lambda q: q["sum"].where(q["size"] >= 9 * D)) for e, g in d5.groupby("estacion")}
    p = pd.DataFrame(p); p = p[p.max(axis=1) >= 5]
    for a, b in itertools.combinations(p, 2):
        q = p[[a, b]].dropna()
        if len(q) >= 15: sc.append(dict(horas=D, a=a, b=b, dist_km=round(dkm(a, b), 1), dz_m=abs(ex.altitud_m[a] - ex.altitud_m[b]), n=len(q), r_raiz=round(np.sqrt(q).corr().iloc[0, 1], 2)))
sc = pd.DataFrame(sc); sc.to_csv(P.DATOS / "san_cristobal_pares.csv", index=False); print(sc.to_string())
P.escribir_json("estructura.json", sal)
