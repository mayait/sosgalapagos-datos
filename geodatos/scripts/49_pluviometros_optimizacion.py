# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (7): elección de sitios con DOS criterios que nunca se funden, y comparación con las acciones sin equipo nuevo.

(a) VARIANZA: % de la varianza de la lluvia media de cada cuenca en 3 h que quita la red (mismo modelo que el script 45).
(b) DETECCIÓN Y ANTICIPACIÓN, con tres miradas que se dan por separado:
    b1. Avisos perdidos: campos de lluvia simulados con la correlación y las intensidades MEDIDAS (cópula gaussiana). De las ventanas en que la
        media de la cuenca pasa el umbral «alto» (30/60/100 mm en 1/3/24 h; en 6 h, 80 mm SUPUESTO: la regla vigente no tiene 6 h), qué parte no
        la ve ningún pluviómetro de la regla. Es un índice del modelo, no una probabilidad de inundación.
        Se dan con el umbral vigente y también subiéndolo hasta no dar más falsas alarmas que la regla de partida.
    b2. Minutos de aviso: las 500 tormentas ya pasadas por el modelo 2D (script 32; aquí no se corre el 2D). Perdido = nunca avisa antes del agua;
        tardío = menos de 15 min. Un aviso perdido cuenta 0 min y ninguno cuenta más de 180. Como más equipos con «basta que uno pase» también dan
        más falsas alarmas, se compara a IGUAL tasa de falsas alarmas (un factor común sobre los umbrales).
    b3. Eventos reales: qué habría avisado cada red con lo medido; para los sitios nuevos, solo una simulación condicionada a lo medido.
Regla: cada zona usa SU lista de estaciones y pesos (clima/recolector/umbrales_inundacion.json). Un equipo nuevo entra en las dos listas con peso 1.
Red de partida: (i) segura = 6 estaciones operativas; (ii) + Los Guayabillos + Pikaia. La optimización parte de la regla ya ampliada con
Miconia (0,75) y EPMAPASC (1), porque eso no cuesta un equipo; la regla vigente se compara aparte.

NIVEL DE CERTEZA, fijado antes de ver resultados. Eficiencia = valor del conjunto ÷ valor del mejor conjunto posible del mismo tamaño y lista en ese
supuesto. Supuestos: 3 pesos × 2 redes × 3 longitudes de correlación, en (a) y en (b1).
    robusto = eficiencia ≥ 90 % en al menos el 90 % de los supuestos de los dos criterios;
    depende = lo cumple en al menos la mitad de los supuestos de los dos criterios (se dice de qué depende);
    indicio = el resto.
Salidas: estudios/pluviometros/local/ (con anfitriones, fuera de git) y datos/optimizacion_resumen.json (sin anfitriones).
Uso: .venv/bin/python -I scripts/49_pluviometros_optimizacion.py
"""
import importlib.util
import itertools
import json
import os
import pathlib
import sys
import warnings

os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.warp import Resampling, reproject
from scipy.special import ndtr, ndtri
from shapely.geometry import shape
from shapely.ops import transform as stransform, unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

warnings.filterwarnings("ignore")
rng = np.random.default_rng(49); TAU = .05; LOC = P.EST / "local"; DUR = (1, 3, 6, 24); ALTO = {1: 30., 3: 60., 6: 80., 24: 100.}
T = Transformer.from_crs(4326, P.EPSG, always_xy=True).transform; Ti = Transformer.from_crs(P.EPSG, 4326, always_xy=True).transform
leer = lambda f: json.loads((P.GEO / f).read_text())["features"]; sal = {"umbrales_alto_mm": ALTO, "umbral_6h": "supuesto: la regla vigente no usa 6 h"}

# ------------------------------------------------------------------ cuencas (idénticas a las del script 45)
CU = {f["properties"]["cuenca"]: stransform(T, shape(f["geometry"]).buffer(0)) for f in json.loads((P.DATOS / "cuencas_interes.geojson").read_text())["features"]}
NC = list(CU); nb = len(NC); ALTA = {"Bellavista", "Santa Rosa", "El Cascajo"}
imp = dict(zip(NC, [3, 2, 2, 2, 1, 1, 1, 1])); norm = lambda v: np.array(v, float) / np.sum(v)
PESOS = {"A": norm([imp[c] for c in NC]), "B": norm([c == "La Cascada" for c in NC]), "C": norm(np.ones(nb))}
PESOS_TXT = {"A": "según el impacto documentado el 30-oct y el 21-nov", "B": "solo La Cascada", "C": "todas las cuencas igual"}
sal["pesos"] = {k: dict(texto=PESOS_TXT[k], cuencas=dict(zip(NC, v.round(3).tolist()))) for k, v in PESOS.items()}
sal["cuencas_anidadas_pct"] = {f"{a} dentro de {b}": round(100 * CU[a].intersection(CU[b]).area / CU[a].area) for a in NC for b in NC if a != b and CU[a].intersection(CU[b]).area / CU[a].area > .05}
with rasterio.open(P.DEM) as d:
    x0, y0, x1, y1 = 780000, 9912000, 815000, 9950000; tr = rasterio.Affine(300, 0, x0, 0, -300, y1); z3 = np.full((int((y1 - y0) / 300) , int((x1 - x0) / 300)), np.nan, "float32")
    reproject(rasterio.band(d, 1), z3, dst_transform=tr, dst_crs=f"EPSG:{P.EPSG}", resampling=Resampling.average, dst_nodata=np.nan)
BX, BZ, BM = [], [], []
for i, k in enumerate(NC):
    m = rasterize([(CU[k], 1)], out_shape=z3.shape, transform=tr, all_touched=CU[k].area < 2e6).astype(bool) & np.isfinite(z3); r, c = np.where(m)
    BX.append(np.c_[x0 + 300 * (c + .5), y1 - 300 * (r + .5)] / 1000); BZ.append(z3[r, c] / 1000); BM += [i] * len(r)
BX, BZ, BM = np.vstack(BX), np.concatenate(BZ), np.array(BM); PB = np.stack([(BM == i) / (BM == i).sum() for i in range(nb)])
ks = np.concatenate([(lambda j: j if len(j) <= 45 else rng.choice(j, 45, replace=False))(np.flatnonzero(BM == i)) for i in range(nb)])      # muestra de cada cuenca para simular
PS = np.stack([(BM[ks] == i) / (BM[ks] == i).sum() for i in range(nb)])

# ------------------------------------------------------------------ puntos: estaciones, Pikaia y candidatos
E = P.estaciones(); NOM, X, Z = [], [], []
for e in E.index: NOM.append(e); X.append([E.x[e] / 1000, E.y[e] / 1000]); Z.append((E.z[e] if np.isfinite(E.z[e]) else 5) / 1000)
pk = next(f for f in json.loads((LOC / "entrada/estaciones_actuales.geojson").read_text())["features"] if f["properties"]["id"] == "pikaia")      # ubicación local: sin punto exacto confirmado
NOM.append("pikaia"); X.append(np.array(T(*pk["geometry"]["coordinates"])) / 1000); Z.append(pk["properties"]["altitud_dem_m"] / 1000)
C = pd.DataFrame([f["properties"] | dict(lon=f["geometry"]["coordinates"][0], lat=f["geometry"]["coordinates"][1]) for f in json.loads((LOC / "capas/candidatos_clasificados.geojson").read_text())["features"]])
for q in C.itertuples(): NOM.append("c:" + q.id); X.append(np.array(T(q.lon, q.lat)) / 1000); Z.append(q.cota_m / 1000)
X, Z = np.array(X, float), np.array(Z, float); IX = {n: i for i, n in enumerate(NOM)}; ns = len(NOM)
SEG = ["evolucion", "casa_marina", "epmapasc_espol", "miconia", "n_glps09", "n_glps06"]; RED = {"i": SEG, "ii": SEG + ["n_glps05", "pikaia"]}
VIG = {"LC": {"evolucion": 1, "casa_marina": 1, "n_glps09": .75}, "AL": {"n_glps09": 1, "miconia": 1}}
AMP = {"LC": VIG["LC"] | {"epmapasc_espol": 1, "miconia": .75}, "AL": dict(VIG["AL"])}
mas = lambda R, *es, w=1: {z: v | {e: (.75 if (z == "LC" and e == "n_glps01") else w) for e in es} for z, v in R.items()}
sin = lambda R, *es: {z: {k: w for k, w in v.items() if k not in es} for z, v in R.items()}
REGLA = {"i": AMP, "ii": mas(AMP, "n_glps05", "pikaia")}; zona_b = ["AL" if c in ALTA else "LC" for c in NC]

# ------------------------------------------------------------------ (a) varianza
AJ = json.loads((P.DATOS / "estructura.json").read_text())["ajustes"]; PR = pd.read_csv(P.DATOS / "parametros_remuestreo.csv")
cen = {D: tuple(AJ[f"fuerte_{D}h"][k] for k in ("L_km", "s", "nu", "kappa")) for D in DUR}; rem = {D: PR[PR.horas == D][["L_km", "s", "nu", "kappa"]].to_numpy() for D in DUR}
esc = lambda q, f: (q[0] * f, *q[1:]); LARGO = {"L ÷ 2": .5, "L central": 1., "L × 2": 2.}


def rho(Xa, Za, Xb, Zb, q):
    L, s, nu, ka = q; h = np.sqrt(((Xa[:, None] - Xb[None]) ** 2).sum(-1) + (ka * (Za[:, None] - Zb[None])) ** 2); return (1 - nu) * np.exp(-(h / L) ** s)


class Var:
    def __init__(s, q): s.ss = rho(X, Z, X, Z, q); np.fill_diagonal(s.ss, 1 + TAU); s.sb = rho(X, Z, BX, BZ, q) @ PB.T; s.v0 = np.diag(PB @ rho(BX, BZ, BX, BZ, q) @ PB.T)
    def queda(s, red):                      # varianza de cada cuenca que la red no explica (fracción)
        j = [IX[e] for e in red]; return 1 - np.einsum("ib,ib->b", s.sb[j], np.linalg.solve(s.ss[np.ix_(j, j)], s.sb[j])) / s.v0
    def combos(s, red, cand, K):            # reducción por cuenca (fracción de lo que falta) de cada combinación
        j = [IX[e] for e in red]; W = np.linalg.solve(s.ss[np.ix_(j, j)], np.c_[s.ss[np.ix_(j, cand)], s.sb[j]]); n = len(cand)
        S = s.ss[np.ix_(cand, cand)] - s.ss[np.ix_(cand, j)] @ W[:, :n]; B = s.sb[cand] - s.ss[np.ix_(cand, j)] @ W[:, n:]
        q = np.linalg.solve(S[K[:, :, None], K[:, None, :]], B[K]); return np.einsum("ckb,ckb->cb", B[K], q)      # varianza absoluta que quita


# ------------------------------------------------------------------ (b1) campos simulados con la estructura medida
LL, COB = P.leer_series(); LL, COB = LL["2026-05-01":], COB["2026-05-01":]; lab, tabep = P.episodios_fuertes(LL, COB)
EV = ["evolucion", "casa_marina", "epmapasc_espol", "pa_weatherlink", "M0191", "miconia", "n_glps09", "n_glps05", "manzanillo_espol"]; MAR = {}
for D in DUR:
    R = P.ventanas(LL[EV], COB[EV], D); ep = lab.rolling(D, min_periods=1).max().reindex(R.index).fillna(-1); v = R[(ep >= 0) & (R.max(axis=1) >= 1)].to_numpy().ravel(); v = np.sort(v[np.isfinite(v)])
    u = np.quantile(v, .95); MAR[D] = (v, u, (v[v > u] - u).mean())
sal["marginales"] = {D: dict(n=len(MAR[D][0]), p95_mm=round(MAR[D][1], 1), exceso_medio_mm=round(MAR[D][2], 1), pct_sobre_alto=round(100 * (MAR[D][0] >= ALTO[D]).mean(), 2)) for D in DUR}


def cuantil(D, y):
    v, u, b = MAR[D]; p = ndtr(y); r = np.interp(p, (np.arange(len(v)) + .5) / len(v), v); return np.where(p > .95, u + b * -np.log(np.maximum((1 - p) / .05, 1e-9)), r).astype("float32")


def simular(q, D, n, semilla=1, tope=700):
    """(lluvia en los puntos y en las cuencas) solo de las ventanas en que alguna cuenca pasa «alto», y las de aviso sin cuenca alta."""
    g = np.random.default_rng(semilla); XX, ZZ = np.r_[X, BX[ks]], np.r_[Z, BZ[ks]]; S = rho(XX, ZZ, XX, ZZ, q); np.fill_diagonal(S, 1.0); w, V = np.linalg.eigh(S); A = (V * np.sqrt(np.clip(w, 0, None))).T.astype("float32")
    s1, c1, f1 = [], [], []
    for _ in range(int(np.ceil(n / 20000))):
        Y = g.standard_normal((20000, len(XX)), "float32") @ A; Y[:, :ns] = np.sqrt(1 - TAU) * Y[:, :ns] + np.sqrt(TAU) * g.standard_normal((20000, ns), "float32")
        R = cuantil(D, Y); B = R[:, ns:] @ PS.T.astype("float32"); m = (B >= ALTO[D]).any(1); s1.append(R[m, :ns]); c1.append(B[m]); k = ~m & (R[:, :ns] >= ALTO[D]).any(1); f1.append((R[k, :ns], B[k]))
    return np.vstack(s1), np.vstack(c1), (np.vstack([a for a, _ in f1]), np.vstack([b for _, b in f1]))


class Aviso:
    """Avisos perdidos por duración y cuenca, para un juego de parámetros."""
    def __init__(s, qs, n=160000, tope=500, fals=False):
        s.r = {}; s.f = {}; s.n = {}
        for D in DUR:
            S, B, F = simular(qs[D], D, n, 100 + D)
            for b in range(nb):
                k = np.flatnonzero(B[:, b] >= ALTO[D])[:tope]; s.r[D, b] = S[k]; s.n[D, b] = len(k)
            if fals: s.f[D] = (np.vstack([S, F[0]]), np.vstack([B, F[1]]))
    def _ve(s, D, b, regla):
        j = [IX[e] for e in regla[zona_b[b]]]; w = np.array(list(regla[zona_b[b]].values())); return (s.r[D, b][:, j] * w >= ALTO[D]).any(1)
    def perdidos(s, regla): return np.array([[1 - s._ve(D, b, regla).mean() for b in range(nb)] for D in DUR])            # (duración, cuenca)
    def combos(s, regla, cand, K):
        out = np.zeros((len(K), len(DUR), nb), "float32")
        for a, D in enumerate(DUR):
            for b in range(nb):
                q = s.r[D, b][~s._ve(D, b, regla)][:, cand] < ALTO[D]; nn = max(s.n[D, b], 1)
                for i in range(0, len(K), 4000):
                    k = K[i:i + 4000]; m = q[:, k[:, 0]].copy()
                    for c_ in range(1, K.shape[1]): m &= q[:, k[:, c_]]
                    out[i:i + 4000, a, b] = m.sum(0) / nn
        return out
    def _m(s, S, D, b, regla):               # cuántas veces el umbral alcanza el pluviómetro que más marca
        j = [IX[e] for e in regla[zona_b[b]]]; return (S[:, j] * np.array(list(regla[zona_b[b]].values()), "float32")).max(1) / ALTO[D]
    def perdidos_igual(s, regla, ref):       # como `perdidos`, pero con el umbral subido hasta no dar más falsas alarmas que la regla `ref`
        o = np.zeros((len(DUR), nb))         # falsa alarma: la regla pasa «alto» y la media de la cuenca no
        for a, D in enumerate(DUR):
            S, B = s.f[D]
            for b in range(nb):
                k = B[:, b] < ALTO[D]; n0 = int((s._m(S[k], D, b, ref) >= 1).sum()); m = np.sort(s._m(S[k], D, b, regla))[::-1]; mu = max(1., float(m[n0]) * (1 + 1e-6)) if n0 < len(m) else 1.; o[a, b] = (s._m(s.r[D, b], D, b, regla) < mu).mean()
        return o
    def falsos(s, regla):                    # de los avisos, qué parte tiene la media de la cuenca bajo la mitad del umbral
        o = np.zeros((len(DUR), nb))
        for a, D in enumerate(DUR):
            S, B = s.f[D]
            for b in range(nb):
                j = [IX[e] for e in regla[zona_b[b]]]; w = np.array(list(regla[zona_b[b]].values())); v = (S[:, j] * w >= ALTO[D]).any(1); o[a, b] = (B[v, b] < ALTO[D] / 2).mean() if v.any() else np.nan
        return o


# ------------------------------------------------------------------ (b2) tormentas sintéticas: solo se recalcula la lluvia en puntos
spec = importlib.util.spec_from_file_location("m32", P.GEO / "scripts/32_tormentas_sinteticas.py"); m32 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m32)
SD = P.GEO / "estudios/tormentas/datos/santa-cruz"; cat = pd.read_csv(SD / "catalogo_tormentas.csv"); res = pd.read_csv(SD / "resultados_tormentas.csv").set_index("id").loc[cat.id]
ZT = {"La Cascada": "LC", "Tomás de Berlanga": "LC", "Bellavista": "AL"}; MU = np.round(np.arange(.6, 2.61, .1), 2); PZ = {"A": norm([3, 2, 2]), "B": norm([1, 0, 0]), "C": norm([1, 1, 1])}
TP = {w: np.full((len(MU), len(cat), ns), np.inf, "float32") for w in (1., .75)}
for i, p in enumerate(cat.to_dict("records")):
    f = .8 if p["P5d_mm"] > 53 else 1.; p = {a: b for a, b in p.items() if b == b}; n = int(round(p["dur_h"] * 12)) + 36
    c = np.vstack([np.zeros(ns), m32.lluvia_puntos(p, X[:, 0] * 1000, X[:, 1] * 1000, Z * 1000, n).cumsum(0)]); q = np.zeros((n, ns))
    for h, u in ((12, 30.), (36, 60.), (288, 100.)): q = np.maximum(q, (c[1:] - c[np.maximum(np.arange(1, n + 1) - h, 0)]) / (u * f))
    q = np.maximum.accumulate(q, 0)
    for w in TP:
        for a, mu in enumerate(MU): k = (q * w < mu - 1e-9).sum(0); TP[w][a, i] = np.where(k < n, (k + 1) * 5, np.inf)
CEL = (cat.tipo == "celda").to_numpy(); TL = {z: res[f"{z}|t_llegada_min"].to_numpy(float) for z in ZT}; IN = {z: (res[f"{z}|hmax"].to_numpy(float) >= .3) & np.isfinite(TL[z]) for z in ZT}


def t_red(regla, z):
    t = np.full((len(MU), len(cat)), np.inf, "float32")
    for e, w in regla[ZT[z]].items(): t = np.minimum(t, TP[float(w)][:, :, IX[e]])
    return t


UNO = int(np.flatnonzero(MU == 1.)[0])


def medidas(t, z, sel):                      # t: (factor, tormenta[, combinación]) → perdidos, tardíos, minutos y falsas alarmas por factor
    i, o = IN[z] & sel, ~IN[z] & sel; tl = TL[z][i].reshape((1, -1) + (1,) * (t.ndim - 2)); av = tl - t[:, i]
    return dict(perdidos=(av <= 0).mean(1), tardios=((av > 0) & (av < 15)).mean(1), minutos=np.clip(av, 0, 180).mean(1), falsas=np.isfinite(t[:, o]).mean(1))


def a_igual_falsas(m, ref):                  # primer factor que no pasa la tasa de referencia
    a = np.argmax(m["falsas"] <= ref + 1e-9, axis=0); a = np.where((m["falsas"] <= ref + 1e-9).any(0), a, len(MU) - 1)
    return {k: np.take_along_axis(v, np.atleast_1d(a)[None].reshape((1,) + v.shape[1:]), 0)[0] for k, v in m.items()} | dict(factor=MU[a])


def tormentas(regla, ref_regla=None, sel=None, detalle=False):
    sel = np.ones(len(cat), bool) if sel is None else sel; o = {}
    for z in ZT:
        m = medidas(t_red(regla, z), z, sel); r = medidas(t_red(ref_regla or regla, z), z, sel)["falsas"][UNO]; g = a_igual_falsas(m, r)
        o[z] = dict(n=int((IN[z] & sel).sum()), vigente={k: float(v[UNO]) for k, v in m.items()}, igual_falsas={k: float(v) for k, v in g.items()})
    return o


# ------------------------------------------------------------------ listas de candidatos: uno por grupo
rep = {}
nuevo = C[(C.clase != "no cumple") & (C.id != "crocker") & (C.dist_estacion_operativa_km > .3)]
orden = {"cumple con evidencia": 0, "probable": 1, "sin verificar": 2}
for lista, q in {"con servicios": nuevo[nuevo.clase.isin(["cumple con evidencia", "probable"])], "todos": nuevo}.items():
    s = []
    for _, g in q.groupby("grupo"):
        g = g[g.clase.map(orden) == g.clase.map(orden).min()]; x = np.array([X[IX["c:" + i]] for i in g.id]); s.append(g.id.iloc[int(((x[:, None] - x[None]) ** 2).sum(-1).sum(1).argmin())])
    rep[lista] = s
V = {k: Var(esc(cen[3], f)) for k, f in LARGO.items()}; AV = {k: Aviso({D: esc(cen[D], f) for D in DUR}, fals=k == "L central") for k, f in LARGO.items()}
sal["ventanas_simuladas"] = {f"{D} h": {NC[b]: AV["L central"].n[D, b] for b in range(nb)} for D in DUR}


def valores(k, red, regla, cand, K):
    """(a) y (b1) de cada combinación, por peso: % que quita de lo que falta en la red de partida."""
    j = [IX["c:" + i] for i in cand]; falta = V[k].queda(red) * V[k].v0; r = V[k].combos(red, j, K); p0 = AV[k].perdidos(regla); p = AV[k].combos(regla, j, K)
    return {w: (100 * (r / V[k].v0) @ W / ((falta / V[k].v0) @ W), 100 * (1 - (p.mean(1) @ W) / (p0.mean(0) @ W))) for w, W in PESOS.items()}


SUP = [(L_, r) for L_ in LARGO for r in RED]
# poda documentada: se quita el sitio que solo no llega al 5 % del mejor en ningún supuesto ni criterio
uno = {l: {(L_, r): valores(L_, RED[r], REGLA[r], s, np.arange(len(s))[:, None]) for L_, r in SUP} for l, s in rep.items()}
for l, s in list(rep.items()):
    ok = np.zeros(len(s), bool)
    for d in uno[l].values():
        for a, b in d.values(): ok |= (a >= .05 * a.max()) | (b >= .05 * max(b.max(), 1e-9))
    rep[l] = [i for i, k in zip(s, ok) if k]
sal["candidatos_en_la_busqueda"] = {k: len(v) for k, v in rep.items()}; print(sal["candidatos_en_la_busqueda"], sal["marginales"], sal["cuencas_anidadas_pct"])

# ------------------------------------------------------------------ búsqueda exhaustiva 1–4; voraz con intercambio para más
inf = C.set_index("id"); filas, frente, OPT, TODO = [], [], {}, {}
for l, s in rep.items():
    for k in range(1, 5):
        K = np.array(list(itertools.combinations(range(len(s)), k)));
        for L_, r in SUP:
            for w, (a, b) in valores(L_, RED[r], REGLA[r], s, K).items():
                TODO[l, k, L_, r, w] = (a, b); OPT[l, k, L_, r, w] = (a.max(), b.max())
                for cr, v in (("varianza", a), ("avisos perdidos", b)):
                    i = int(v.argmax()); filas.append(dict(lista=l, equipos=k, longitud=L_, red=r, peso=w, criterio=cr, sitios=" + ".join(s[j] for j in K[i]), zonas=" + ".join(inf.zona[s[j]] for j in K[i]), reduce_varianza_pct=round(a[i], 1), reduce_perdidos_pct=round(b[i], 1)))
                if L_ == "L central":          # frente de compromiso (no dominadas)
                    o = np.lexsort((-b, -a)); mx = -1
                    for i in o:
                        if b[i] > mx + 1e-9: mx = b[i]; frente.append(dict(lista=l, equipos=k, red=r, peso=w, sitios=" + ".join(s[j] for j in K[i]), reduce_varianza_pct=round(a[i], 2), reduce_perdidos_pct=round(b[i], 2)))
pd.DataFrame(filas).to_csv(LOC / "optimos_por_supuesto.csv", index=False); pd.DataFrame(frente).to_csv(LOC / "frente_compromiso.csv", index=False)


def eficiencias(l, S):
    k = len(S); s = rep[l]; K = np.array([sorted(s.index(i) for i in S)]); f = []
    for L_, r in SUP:
        for w, (a, b) in valores(L_, RED[r], REGLA[r], s, K).items():
            o = OPT.get((l, k, L_, r, w)) or OPT_G[l, k, L_, r, w]; f.append(dict(longitud=L_, red=r, peso=w, a=float(a[0]), b=float(b[0]), ef_a=float(a[0] / o[0]), ef_b=float(b[0] / o[1]) if o[1] > 0 else 1.))
    return pd.DataFrame(f)


def voraz(f, n, k, ini=()):
    S = list(ini)
    while len(S) < k: S.append(max((i for i in range(n) if i not in S), key=lambda i: f(S + [i])))
    mejora = True
    while mejora:                               # intercambio uno a uno; lo ya instalado (ini) no se mueve
        mejora = False
        for p in range(len(ini), k):
            for i in range(n):
                if i not in S and f(S[:p] + [i] + S[p + 1:]) > f(S) + 1e-9: S = S[:p] + [i] + S[p + 1:]; mejora = True
    return S


OPT_G = {}
for l, s in rep.items():
    for k in (5, 8):
        if len(s) < k: continue
        for L_, r in SUP:
            memo = {}
            def val(S, w, c, L_=L_, r=r, s=s, memo=memo):
                t = tuple(sorted(S))
                if t not in memo: memo[t] = valores(L_, RED[r], REGLA[r], s, np.array([t]))
                return float(memo[t][w][c][0])
            for w in PESOS: OPT_G[l, k, L_, r, w] = tuple(val(voraz(lambda S: val(S, w, c), len(s), k), w, c) for c in (0, 1))
    print("voraz", l, flush=True)

# escalera: en cada tamaño, el conjunto que contiene al anterior y tiene la mayor eficiencia media en el criterio donde le va peor
def nivel(e):
    n = min((e.ef_a >= .9).mean(), (e.ef_b >= .9).mean()); return "robusto" if n >= .9 else ("depende" if n >= .5 else "indicio")


ESC = {}
for l, s in rep.items():
    S = []; ESC[l] = {}
    for k in (1, 2, 3, 4, 5, 6, 7, 8):
        if k > len(s): break
        if k in (1, 2, 3, 4, 5, 8):
            def nota(i, S=S):
                e = eficiencias(l, S + [i]); return min(e.ef_a.mean(), e.ef_b.mean())
        else:
            def nota(i, S=S):                    # 6 y 7: sin óptimo de referencia, media de los dos criterios
                K = np.array([sorted(s.index(j) for j in S + [i])]); return np.mean([a[0] + b[0] for L_, r in SUP for a, b in valores(L_, RED[r], REGLA[r], s, K).values()])
        S = S + [max((i for i in s if i not in S), key=nota)]
        if k in (1, 2, 3, 5, 8):
            e = eficiencias(l, S); e["equipos"] = k; ESC[l][k] = dict(sitios=list(S), nivel=nivel(e), ef_a_media=e.ef_a.mean(), ef_a_min=e.ef_a.min(), ef_b_media=e.ef_b.mean(), ef_b_min=e.ef_b.min(), pct_supuestos_a=100 * (e.ef_a >= .9).mean(), pct_supuestos_b=100 * (e.ef_b >= .9).mean(),
                por_factor={f: {str(v): [round(g.ef_a.mean(), 3), round(g.ef_b.mean(), 3)] for v, g in e.groupby(f)} for f in ("longitud", "red", "peso")}); print(l, k, S, ESC[l][k]["nivel"], {a: round(b, 2) for a, b in ESC[l][k].items() if a[:3] in ("ef_", "pct")}, flush=True)
sal["escalera"] = ESC

# zonas del primer equipo: ¿el mejor sitio de cada zona llega al 90 % del óptimo?
fz = []
for l, s in rep.items():
    zz = np.array([inf.zona[i] for i in s])
    for z in sorted(set(zz)):
        h = [((a[zz == z].max() / a.max()), (b[zz == z].max() / b.max()), L_, r, w) for (L_, r) in SUP for w, (a, b) in [(w, TODO[l, 1, L_, r, w]) for w in PESOS]]
        fz.append(dict(lista=l, zona=z, pct_supuestos_varianza=round(100 * np.mean([q[0] >= .9 for q in h])), pct_supuestos_avisos=round(100 * np.mean([q[1] >= .9 for q in h])), eficiencia_media_varianza=round(100 * np.mean([q[0] for q in h])), eficiencia_media_avisos=round(100 * np.mean([q[1] for q in h]))))
fz = pd.DataFrame(fz); print(fz.to_string()); sal["zonas_primer_equipo"] = fz.to_dict("records")

# ------------------------------------------------------------------ intervalos por remuestreo de episodios, y tormentas remuestreadas
NB = 60; VB = [Var(tuple(q)) for q in rem[3][:NB]]; AB = [Aviso({D: tuple(rem[D][i]) for D in DUR}, n=60000, tope=250, fals=True) for i in range(NB)]; print("remuestreo listo", flush=True)
ref_i = PESOS["A"]


def opcion(red0, reg0, red1, reg1, w="A"):
    """% que quita de lo que falta, en los dos criterios, con IC90; y tormentas a igual tasa de falsas alarmas que la regla de partida."""
    W = PESOS[w]; fa = lambda v: 100 * (1 - (v.queda(red1) @ W) / (v.queda(red0) @ W)); fb = lambda v: 100 * (1 - (v.perdidos(reg1).mean(0) @ W) / (v.perdidos(reg0).mean(0) @ W)); A_, B_ = [fa(v) for v in VB], [fb(v) for v in AB]; o = {}
    fi = lambda v: (v.perdidos(reg0).mean(0) @ W, v.perdidos_igual(reg1, reg0).mean(0) @ W); pi0, pi1 = fi(AV["L central"]); o["perdidos_igual_falsas_pct"] = [100 * pi0, 100 * pi1]; o["perdidos_igual_reduce_pct"] = [100 * (1 - pi1 / pi0), *np.percentile([100 * (1 - b / a) for a, b in map(fi, AB)], [5, 95])]
    p0, p1 = AV["L central"].perdidos(reg0), AV["L central"].perdidos(reg1)
    o["varianza_pct"] = [fa(V["L central"]), *np.percentile(A_, [5, 95])]; o["perdidos_reduce_pct"] = [fb(AV["L central"]), *np.percentile(B_, [5, 95])]
    o["perdidos_antes_pct"], o["perdidos_despues_pct"] = 100 * p0.mean(0) @ W, 100 * p1.mean(0) @ W; o["perdidos_por_ventana_pct"] = {f"{D} h": [100 * p0[a] @ W, 100 * p1[a] @ W] for a, D in enumerate(DUR)}
    o["perdidos_por_cuenca_pct"] = {NC[b]: [100 * p0[:, b].mean(), 100 * p1[:, b].mean()] for b in range(nb)}; o["varianza_por_cuenca_pct"] = {NC[b]: [100 * V["L central"].queda(red0)[b], 100 * V["L central"].queda(red1)[b]] for b in range(nb)}
    f0, f1 = AV["L central"].falsos(reg0), AV["L central"].falsos(reg1); o["avisos_sin_lluvia_en_la_cuenca_pct"] = [100 * np.nanmean(f0, 0) @ W, 100 * np.nanmean(f1, 0) @ W]
    for et, sel in (("tormentas_todas", None), ("tormentas_celdas", CEL)):
        a, b = tormentas(reg0, reg0, sel), tormentas(reg1, reg0, sel); g = np.random.default_rng(5); dif = {z: [] for z in ZT}; dv = {z: [] for z in ZT}
        for _ in range(300 if et == "tormentas_celdas" else 100):
            i = g.integers(0, len(cat), len(cat))
            for z in ZT:
                s_ = np.ones(len(cat), bool) if sel is None else sel; t0, t1 = TQ(reg0, z), TQ(reg1, z); inn, out = IN[z][i] & s_[i], ~IN[z][i] & s_[i]
                f0_ = np.isfinite(t0[UNO, i][out]).mean(); fm = np.isfinite(t1[:, i][:, out]).mean(1); m_ = int(np.argmax(fm <= f0_ + 1e-9)) if (fm <= f0_ + 1e-9).any() else len(MU) - 1
                q = lambda t: np.clip(TL[z][i][inn] - t[i][inn], 0, 180).mean(); dif[z].append(q(t1[m_]) - q(t0[UNO])); dv[z].append(q(t1[UNO]) - q(t0[UNO]))
        o[et] = {z: dict(n=a[z]["n"], antes=a[z]["vigente"], despues=b[z]["vigente"], igual_falsas=b[z]["igual_falsas"], minutos_ganados=b[z]["vigente"]["minutos"] - a[z]["vigente"]["minutos"], minutos_ganados_ic90=np.percentile(dv[z], [5, 95]).tolist(),
                         minutos_ganados_igual_falsas=b[z]["igual_falsas"]["minutos"] - a[z]["vigente"]["minutos"], minutos_ganados_igual_falsas_ic90=np.percentile(dif[z], [5, 95]).tolist()) for z in ZT}
    return o


_tq = {}
def TQ(regla, z):
    k = (z, tuple(sorted(regla[ZT[z]].items())))
    if k not in _tq: _tq[k] = t_red(regla, z)
    return _tq[k]


# ------------------------------------------------------------------ acciones sin equipo nuevo, frente a la regla vigente
ACC = {"Añadir Miconia y EPMAPASC a la regla de La Cascada": (SEG, AMP), "Añadir solo Miconia": (SEG, {"LC": VIG["LC"] | {"miconia": .75}, "AL": VIG["AL"]}), "Añadir solo EPMAPASC": (SEG, {"LC": VIG["LC"] | {"epmapasc_espol": 1}, "AL": VIG["AL"]}),
       "Devolver Los Guayabillos a la regla": (SEG + ["n_glps05"], mas(VIG, "n_glps05")), "Reparar Cerro Crocker": (SEG + ["n_glps01"], mas(VIG, "n_glps01")), "Estabilizar El Manzanillo": (SEG + ["manzanillo_espol"], mas(VIG, "manzanillo_espol")),
       "Asegurar la estación del INAMHI (M0191)": (SEG + ["M0191"], {"LC": VIG["LC"] | {"M0191": 1}, "AL": VIG["AL"]}), "Terminar Pikaia": (SEG + ["pikaia"], mas(VIG, "pikaia"))}
tod = ["n_glps05", "n_glps01", "manzanillo_espol", "pikaia"]; ACC["Todas las anteriores"] = (SEG + tod + ["M0191"], {z: v | ({"M0191": 1} if z == "LC" else {}) for z, v in mas(AMP, *tod).items()})
sal["acciones"] = {n: opcion(SEG, VIG, *q) for n, q in ACC.items()}
def imprime(n, o): print(f"{n:60s} var {o['varianza_pct'][0]:5.1f} [{o['varianza_pct'][1]:.0f}–{o['varianza_pct'][2]:.0f}] | perd {o['perdidos_antes_pct']:.0f}→{o['perdidos_despues_pct']:.0f} quita {o['perdidos_reduce_pct'][0]:5.1f} [{o['perdidos_reduce_pct'][1]:.0f}–{o['perdidos_reduce_pct'][2]:.0f}] | a igual falsas quita {o['perdidos_igual_reduce_pct'][0]:5.1f} [{o['perdidos_igual_reduce_pct'][1]:.0f}–{o['perdidos_igual_reduce_pct'][2]:.0f}] | celdas min(igual falsas) " + " ".join(f"{z[:4]} {q['minutos_ganados']:+.0f} ({q['minutos_ganados_igual_falsas']:+.0f})" for z, q in o["tormentas_celdas"].items()), flush=True)
for n, o in sal["acciones"].items(): imprime(n, o)

# un solo equipo nuevo en cada sitio, desde la regla VIGENTE (comparable con las acciones) y desde cada red con la regla ampliada
ind = {}
for i in sorted(set(rep["todos"]) | set(rep["con servicios"]) | {"media_luna"}):
    e = "c:" + i; ind[i] = dict(vigente=opcion(SEG, VIG, SEG + [e], mas(VIG, e))) | {r: opcion(RED[r], REGLA[r], RED[r] + [e], mas(REGLA[r], e)) for r in RED}
    imprime(i, ind[i]["i"])
P_ = {}
for l, q in ESC.items():
    for k, v in q.items():
        es = ["c:" + i for i in v["sitios"]]; P_[f"{l}|{k}"] = {r: {w: opcion(RED[r], REGLA[r], RED[r] + es, mas(REGLA[r], *es), w) for w in PESOS} for r in RED}; imprime(f"{l} {k}", P_[f"{l}|{k}"]["i"]["A"])
sal["escalones"] = P_

# contraste: la misma elección si los avisos perdidos se cuentan a igual tasa de falsas alarmas (no entra en la regla de certeza, que se fijó antes)
ig = []
for k in (1, 2, 3):
    for r in RED:
        v = AV["L central"]; p0 = v.perdidos(REGLA[r]).mean(0); s = rep["con servicios"]; q = {S: v.perdidos_igual(mas(REGLA[r], *["c:" + i for i in S]), REGLA[r]).mean(0) for S in itertools.combinations(sorted(s), k)}
        for w, W in PESOS.items():
            f = {S: 100 * (1 - (x @ W) / (p0 @ W)) for S, x in q.items()}; m = max(f, key=f.get); e = tuple(sorted(ESC["con servicios"][k]["sitios"])); ig.append(dict(equipos=k, red=r, peso=w, mejor=" + ".join(m), mejor_reduce_pct=round(f[m], 1), escalera_reduce_pct=round(f[e], 1), puesto_escalera=1 + sum(x > f[e] + 1e-9 for x in f.values()), combinaciones=len(f)))
sal["contraste_igual_falsas"] = ig; print(pd.DataFrame(ig).to_string())
# el trío que más veces gana el contraste sustituye al tercer escalón (decisión POSTERIOR a los resultados: el informe lo dice); los demás escalones no cambian
tr = pd.Series([q["mejor"] for q in ig if q["equipos"] == 3]).value_counts(); TRIO = tr.index[0].split(" + "); base2 = ESC["con servicios"][2]["sitios"]; assert set(base2) < set(TRIO); TRIO = base2 + [i for i in TRIO if i not in base2]
e = eficiencias("con servicios", TRIO); es = ["c:" + i for i in TRIO]
sal["recomendado_3"] = dict(sitios=TRIO, veces_mejor=int(tr.iloc[0]), casos=6, nivel=nivel(e), ef_a_min=e.ef_a.min(), ef_b_min=e.ef_b.min(), pct_supuestos_a=100 * (e.ef_a >= .9).mean(), pct_supuestos_b=100 * (e.ef_b >= .9).mean(), pct_supuestos_por_red={r: [100 * (g.ef_a >= .9).mean(), 100 * (g.ef_b >= .9).mean()] for r, g in e.groupby("red")})
P_["recomendado|3"] = {r: {w: opcion(RED[r], REGLA[r], RED[r] + es, mas(REGLA[r], *es), w) for w in PESOS} for r in RED}; print(sal["recomendado_3"]); imprime("recomendado 3", P_["recomendado|3"]["i"]["A"])

# ------------------------------------------------------------------ fallos: N−1 y el apagón rural del 30-oct
def estado(red, regla, w="A"): return dict(varianza_sin_explicar_pct=100 * V["L central"].queda(red) @ PESOS[w], perdidos_pct=100 * AV["L central"].perdidos(regla).mean(0) @ PESOS[w])
fal = {}; RUR = ["n_glps09", "n_glps05", "manzanillo_espol"]
def fallos(red, regla): return {"sin fallo": estado(red, regla)} | {f"sin {P.CORTO.get(e, e)}": estado([x for x in red if x != e], sin(regla, e)) for e in red} | {"apagón rural del 30-oct": estado([x for x in red if x not in RUR], sin(regla, *RUR))}
fal["vigente"] = fallos(SEG, VIG); fal["i"] = fallos(SEG, AMP); fal["ii"] = fallos(RED["ii"], REGLA["ii"])
for l, q in ESC.items():
    for k in (1, 2, 3, 5):
        if k not in q: continue
        es = ["c:" + i for i in q[k]["sitios"]]
        for r in RED:
            f = fallos(RED[r] + es, mas(REGLA[r], *es)); f["apagón rural y los nuevos sin batería"] = estado([x for x in RED[r] if x not in RUR], sin(REGLA[r], *RUR)); fal[f"{l}|{k}|{r}"] = f
for r in RED:
    es = ["c:" + i for i in TRIO]; f = fallos(RED[r] + es, mas(REGLA[r], *es)); f["apagón rural y los nuevos sin batería"] = estado([x for x in RED[r] if x not in RUR], sin(REGLA[r], *RUR)); fal[f"recomendado|3|{r}"] = f
# optimización N−1: ¿qué primer equipo es mejor si falla la estación que más duele?
n1 = []
for r in RED:
    for i in rep["todos"]:
        e = "c:" + i; f = fallos(RED[r] + [e], mas(REGLA[r], e)); f = {k: v for k, v in f.items() if k not in ("sin fallo", "apagón rural del 30-oct")}; n1.append(dict(red=r, id=i, peor_varianza=max(v["varianza_sin_explicar_pct"] for v in f.values()), peor_perdidos=max(v["perdidos_pct"] for v in f.values()), media_perdidos=np.mean([v["perdidos_pct"] for v in f.values()])))
n1 = pd.DataFrame(n1).round(1); n1.to_csv(LOC / "n_menos_1.csv", index=False); print(n1.sort_values(["red", "peor_perdidos"]).groupby("red").head(6).to_string()); sal["fallos"] = fal
for k in ("vigente", "i", "ii"): print(k, {a: (round(b["varianza_sin_explicar_pct"]), round(b["perdidos_pct"])) for a, b in fal[k].items()})

# latencia: lo que se pierde si el dato llega tarde (celdas, regla ampliada)
sal["celdas_total"] = int(CEL.sum()); sal["latencia"] = {str(m): {z: float(np.clip(TL[z][IN[z] & CEL] - TQ(AMP, z)[UNO][IN[z] & CEL] - m, 0, 180).mean()) for z in ZT} for m in (0, 5, 10, 15, 30, 60)}

# ------------------------------------------------------------------ (b3) eventos reales
G = lambda s: pd.Timestamp(s, tz="Etc/GMT+6").tz_convert("UTC"); hl = lambda t: (t - pd.Timedelta(hours=6)).strftime("%d-%b %H:%M"); Q = {D: P.ventanas(LL, COB, D, paso=10) for D in (1, 3, 24)}
def primera(regla, z, a, b, f, u=1.):
    m = pd.Series(False, index=Q[1][a:b].index)
    for e, w in regla[z].items():
        if e in LL:
            for D, t in ((1, 30.), (3, 60.), (24, 100.)): m |= (Q[D][e][a:b] * w >= t * f * u)
    return m.idxmax() if m.any() else None
RR = {"regla vigente": VIG, "+ Miconia y EPMAPASC": AMP, "+ Los Guayabillos": mas(VIG, "n_glps05"), "+ Miconia, EPMAPASC y Los Guayabillos": mas(AMP, "n_glps05")} | {f"ampliada sin {P.CORTO[e]}": sin(AMP, e) for e in ("n_glps09", "miconia", "evolucion", "casa_marina", "epmapasc_espol")}
real = {}
for ev, (a, b, ref, f) in {"30-oct": (G("2026-10-30 06:00"), G("2026-10-31 06:00"), G("2026-10-30 21:20"), 1.), "21-nov": (G("2026-11-20 12:00"), G("2026-11-21 09:00"), G("2026-11-21 04:21"), .8)}.items():
    real[ev] = {n: (lambda t: dict(hora=hl(t) if t is not None else None, horas_antes=round((ref - t).total_seconds() / 3600, 2) if t is not None else None))(primera(r, "LC", a, b, f)) for n, r in RR.items()}
sal["eventos_reales"] = real; print(json.dumps(real, ensure_ascii=False, indent=0))
ce = []                                          # en los episodios fuertes con la red actual: ¿qué red llega a «alto»?
for q in tabep.itertuples():
    if q.inicio_utc < pd.Timestamp("2026-09-16", tz="UTC"): continue
    t = {n: primera(r, "LC", q.inicio_utc, q.fin_utc, 1.) for n, r in RR.items()}; ce.append(dict(inicio=hl(q.inicio_utc)) | {n: (hl(v) if v is not None else "") for n, v in t.items()})
ce = pd.DataFrame(ce); ce.to_csv(P.DATOS / "episodios_por_regla.csv", index=False); print(ce.to_string())
sal["episodios_reales"] = {n: dict(episodios=len(ce), llegan_a_alto=int((ce[n] != "").sum())) for n in RR}
# simulación condicionada a lo medido: ¿un equipo en el sitio habría pasado «alto» antes que la regla ampliada?
con = {}
for ev, (a, b, f) in {"30-oct": (G("2026-10-30 12:00"), G("2026-10-30 21:20"), 1.), "21-nov": (G("2026-11-21 00:00"), G("2026-11-21 04:21"), .8)}.items():
    t = Q[1][a:b].index; nt = len(t); M = 300; prim = np.full((M, ns), np.inf); mins = np.arange(nt) * 10.
    for D in (1, 3):
        ob = Q[D][EV][a:b]; ok = [e for e in EV if ob[e].notna().mean() > .9]; v, u_, b_ = MAR[D]; o = ob[ok].interpolate(limit_direction="both").to_numpy(); pp = np.clip(np.interp(o, v, (np.arange(len(v)) + .5) / len(v)), .02, .95); pp = np.where(o > u_, 1 - .05 * np.exp(-(o - u_) / b_), pp); yo = ndtri(pp)
        j = [IX[e] for e in ok]; S = rho(X, Z, X, Z, cen[D]); np.fill_diagonal(S, 1.); K = S[np.ix_(j, j)] + TAU * np.eye(len(j)); W = np.linalg.solve(K, S[j]); Ls = np.linalg.cholesky(S + 1e-6 * np.eye(ns)); Lt = np.linalg.cholesky(np.exp(-np.abs(mins[:, None] - mins[None]) / (60. * D)) + 1e-6 * np.eye(nt))
        for m in range(M):
            y = Lt @ rng.standard_normal((nt, ns)) @ Ls.T; yc = yo @ W + y - (y[:, j] + np.sqrt(TAU) * rng.standard_normal((nt, len(j)))) @ W; r = cuantil(D, yc) >= {1: 30., 3: 60.}[D] * f; prim[m] = np.minimum(prim[m], np.where(r.any(0), mins[r.argmax(0)], np.inf))
    t1 = primera(AMP, "LC", a, b, f); m1 = (t1 - t[0]).total_seconds() / 60 if t1 is not None else np.inf
    con[ev] = dict(estaciones=[P.CORTO[e] for e in ok], aviso_regla_ampliada=hl(t1) if t1 is not None else None, sitios={i: dict(antes_que_la_red_pct=round(100 * float((prim[:, IX["c:" + i]] < m1).mean())), llega_a_alto_pct=round(100 * float(np.isfinite(prim[:, IX["c:" + i]]).mean()))) for i in sorted(set(rep["todos"]) | set(rep["con servicios"]))})
sal["condicionada"] = con; print({e: (v["aviso_regla_ampliada"], v["sitios"]) for e, v in con.items()})

# ------------------------------------------------------------------ salidas (se guarda antes de comprobar y otra vez al final)
def lim(o):
    if isinstance(o, dict): return {str(k): lim(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)): return [lim(v) for v in o]
    if isinstance(o, (float, np.floating)): return round(float(o), 3) if np.isfinite(o) else None
    if isinstance(o, np.integer): return int(o)
    return o


def guardar(): (LOC / "optimizacion.json").write_text(json.dumps(lim(sal | {"individuales": ind, "listas": rep}), ensure_ascii=False, indent=1))


guardar()

# ------------------------------------------------------------------ comprobaciones
comp = {}
hoy45 = SEG + ["M0191"]; t45 = pd.read_csv(P.DATOS / "valor_por_opcion.csv").set_index("opcion").voi_pct; dd = [(i, round(float(100 * (1 - (V["L central"].queda(hoy45 + ["c:" + i]) * V["L central"].v0) @ PESOS["A"] / ((V["L central"].queda(hoy45) * V["L central"].v0) @ PESOS["A"]))), 1), float(t45[inf.nombre[i]])) for i in rep["todos"] if inf.nombre[i] in t45.index]
comp["dif_maxima_con_script_45_pp"] = max(abs(a - b) for _, a, b in dd); comp["sitios_comparados"] = len(dd)


def matriz(D):                               # la misma correlación de `simular`: diagonal 1 (la pepita no la reduce)
    S = rho(X, Z, X, Z, cen[D]); np.fill_diagonal(S, 1.); return np.linalg.cholesky(S * (1 - TAU) + (TAU + 1e-6) * np.eye(ns)).T.astype("float32")


Yq = np.sqrt(cuantil(3, np.random.default_rng(3).standard_normal((60000, ns), "float32") @ matriz(3)))
pares = pd.read_csv(P.DATOS / "correlacion_pares.csv"); pares = pares[(pares.clase == "fuerte") & (pares.horas == 3)]; inv = {v: k for k, v in P.CORTO.items()}
r_ = [(q.r_raiz, float(np.corrcoef(Yq[:, IX[inv[q.a]]], Yq[:, IX[inv[q.b]]])[0, 1])) for q in pares.itertuples() if inv.get(q.a) in EV and inv.get(q.b) in EV and np.isfinite(q.r_raiz)]
comp["correlacion_3h_medida_media"], comp["correlacion_3h_simulada_media"] = map(float, np.mean(r_, 0)); comp["pares"] = len(r_)
hr = Q[1].iloc[::6]; hr = hr[hr.index >= pd.Timestamp("2026-08-21", tz="UTC")]
for a, b in (("miconia", "n_glps09"), ("miconia", "evolucion"), ("evolucion", "miconia")):
    q = hr[[a, b]].dropna(); q = q[q[a] >= 30]; comp[f"1 h ≥30 mm en {P.CORTO[a]}: también en {P.CORTO[b]} (medido)"] = [int((q[b] >= 30).sum()), len(q)]
y1 = cuantil(1, np.random.default_rng(4).standard_normal((200000, ns), "float32") @ matriz(1))
for a, b in (("miconia", "n_glps09"), ("miconia", "evolucion")): k = y1[:, IX[a]] >= 30; comp[f"1 h ≥30 mm en {P.CORTO[a]}: también en {P.CORTO[b]} (simulado, %)"] = 100 * float((y1[k, IX[b]] >= 30).mean())
sal["comprobaciones"] = comp; print(json.dumps(comp, ensure_ascii=False, indent=0))
guardar()
pub = {k: sal[k] for k in ("umbrales_alto_mm", "umbral_6h", "pesos", "cuencas_anidadas_pct", "marginales", "ventanas_simuladas", "candidatos_en_la_busqueda", "zonas_primer_equipo", "acciones", "latencia", "eventos_reales", "episodios_reales", "comprobaciones")} | {"fallos": {k: fal[k] for k in ("vigente", "i", "ii")}}
P.escribir_json("optimizacion_resumen.json", pub)      # sin anfitriones: se versiona
