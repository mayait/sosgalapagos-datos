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
Regla: cada zona usa SU lista de estaciones y pesos (clima/recolector/umbrales_inundacion.json). La vigente de La Cascada incluye INAMHI M0191; la estación
WeatherLink también figura, pero está caída, y Los Guayabillos, pero está marcada como dañada: ninguna de las dos cuenta aquí. El umbral de 72 h de la parte alta
(200 mm) no se simula. Un equipo nuevo entra con peso 1 SOLO en las zonas con alguna cuenca a menos de 3,5 km (corte elegido conociendo ya los sitios).
Tres estados de la red: i = hoy (7 estaciones); g = i + Los Guayabillos; ii = g + la estación en instalación. La optimización parte de la regla ya ampliada con
Miconia (0,75) y EPMAPASC (1), porque eso no cuesta un equipo; la regla vigente se compara aparte.

NIVEL DE CERTEZA. Eficiencia = valor del conjunto ÷ valor del mejor conjunto posible del mismo tamaño y lista en ese supuesto.
Los cortes de 90 % se fijaron antes de ver resultados; los 45 supuestos (3 pesos × 3 redes × 5 estructuras: alcance central, mitad y doble, y peso de la altura
nulo y máximo), la regla por zona y la lista de sitios con servicios se ajustaron tras la revisión independiente del 23-dic-2026.
    robusto = eficiencia ≥ 90 % en al menos el 90 % de los supuestos de los dos criterios;
    depende = lo cumple en al menos la mitad de los supuestos de los dos criterios (se dice de qué depende);
    indicio = el resto.
Intervalos: 60 remuestreos de episodios enteros; cada sorteo es el MISMO en las cuatro duraciones, en la correlación y en las intensidades, y para todos los
sitios, así que dos sitios se comparan por pares (en qué parte de los sorteos gana uno).
Salidas: estudios/pluviometros/local/ (con anfitriones, fuera de git) y datos/optimizacion_resumen.json (sin anfitriones).
Las combinaciones que cita el informe se leen de local/entrada/ajustes_recomendacion.json («opciones»).
Uso: .venv/bin/python -I scripts/49_pluviometros_optimizacion.py [--rapido] [--sin-m0191] [--salida nombre.json]
    --rapido: 3 remuestreos, solo para probar el código; --sin-m0191: la red de la primera versión (6 estaciones). Con cualquiera de los dos no toca datos/.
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
from shapely.geometry import Point, shape
from shapely.ops import transform as stransform, unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

warnings.filterwarnings("ignore")
RAP, SIN = "--rapido" in sys.argv, "--sin-m0191" in sys.argv; PRUEBA = RAP or SIN; SALIDA = sys.argv[sys.argv.index("--salida") + 1] if "--salida" in sys.argv else ("prueba.json" if PRUEBA else "optimizacion.json")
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

# ------------------------------------------------------------------ puntos: estaciones, la que se instala y candidatos
E = P.estaciones(); NOM, X, Z = [], [], []
for e in E.index: NOM.append(e); X.append([E.x[e] / 1000, E.y[e] / 1000]); Z.append((E.z[e] if np.isfinite(E.z[e]) else 5) / 1000)
pk = next(f for f in json.loads((LOC / "entrada/estaciones_actuales.geojson").read_text())["features"] if f["properties"]["id"] == "en_instalacion")      # ubicación local: sin punto exacto confirmado
NOM.append("en_instalacion"); X.append(np.array(T(*pk["geometry"]["coordinates"])) / 1000); Z.append(pk["properties"]["altitud_dem_m"] / 1000)
C = pd.DataFrame([f["properties"] | dict(lon=f["geometry"]["coordinates"][0], lat=f["geometry"]["coordinates"][1]) for f in json.loads((LOC / "capas/candidatos_clasificados.geojson").read_text())["features"]])
for q in C.itertuples(): NOM.append("c:" + q.id); X.append(np.array(T(q.lon, q.lat)) / 1000); Z.append(q.cota_m / 1000)
X, Z = np.array(X, float), np.array(Z, float); IX = {n: i for i, n in enumerate(NOM)}; ns = len(NOM)
SEG = ["evolucion", "casa_marina", "epmapasc_espol", "miconia", "n_glps09", "n_glps06"] + ([] if SIN else ["M0191"]); EI = "en_instalacion"
RED = {"i": SEG, "g": SEG + ["n_glps05"], "ii": SEG + ["n_glps05", EI]}; REDTXT = {"i": "hoy", "g": "con Los Guayabillos", "ii": "con Los Guayabillos y la estación en instalación"}
zona_b = ["AL" if c in ALTA else "LC" for c in NC]; CERCA_KM = 3.5
_dz = {z: np.array([min(CU[NC[b]].distance(Point(*(x * 1000))) for b in range(nb) if zona_b[b] == z) / 1000 for x in X]) for z in ("LC", "AL")}; ENZ = {z: d < CERCA_KM for z, d in _dz.items()}
VIG = {"LC": {"evolucion": 1, "casa_marina": 1, "n_glps09": .75} | ({} if SIN else {"M0191": 1}), "AL": {"n_glps09": 1, "miconia": 1}}
AMP = {"LC": VIG["LC"] | {"epmapasc_espol": 1, "miconia": .75}, "AL": dict(VIG["AL"])}
def mas(R, *es, w=1, forzar=()):             # añade equipos a la regla, cada uno solo en las zonas que tiene cerca (salvo los de `forzar`)
    return {z: v | {e: (.75 if (z == "LC" and e == "n_glps01") else w) for e in es if ENZ[z][IX[e]] or e in forzar} for z, v in R.items()}
sin = lambda R, *es: {z: {k: w for k, w in v.items() if k not in es} for z, v in R.items()}
REGLA = {"i": AMP, "g": mas(AMP, "n_glps05"), "ii": mas(AMP, "n_glps05", EI)}; CONTROL = "c:aeropuerto_baltra"      # un equipo que no dice nada de estas cuencas, metido a la fuerza en la regla
sal["zonas_de_cada_punto"] = {n: dict(km_LC=round(float(_dz["LC"][i]), 2), km_AL=round(float(_dz["AL"][i]), 2), entra=[z for z in ENZ if ENZ[z][i]]) for n, i in IX.items()}

# ------------------------------------------------------------------ (a) varianza
AJ = json.loads((P.DATOS / "estructura.json").read_text())["ajustes"]; PR = pd.read_csv(P.DATOS / "parametros_remuestreo.csv")
cen = {D: tuple(AJ[f"fuerte_{D}h"][k] for k in ("L_km", "s", "nu", "kappa")) for D in DUR}; rem = {D: PR[PR.horas == D][["L_km", "s", "nu", "kappa"]].to_numpy() for D in DUR}
ESTR = {"L ÷ 2": lambda q: (q[0] / 2, *q[1:]), "L central": lambda q: tuple(q), "L × 2": lambda q: (q[0] * 2, *q[1:]), "sin altura": lambda q: (*q[:3], 0.), "altura fuerte": lambda q: (*q[:3], 40.)}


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


def cuantil(D, y, mar=None):
    v, u, b = (mar or MAR)[D]; p = ndtr(y); r = np.interp(p, (np.arange(len(v)) + .5) / len(v), v); return np.where(p > .95, u + b * -np.log(np.maximum((1 - p) / .05, 1e-9)), r).astype("float32")


def simular(q, D, n, semilla=1, mar=None):
    """(lluvia en los puntos y en las cuencas) solo de las ventanas en que alguna cuenca pasa «alto», y las de aviso sin cuenca alta."""
    g = np.random.default_rng(semilla); XX, ZZ = np.r_[X, BX[ks]], np.r_[Z, BZ[ks]]; S = rho(XX, ZZ, XX, ZZ, q); np.fill_diagonal(S, 1.0); w, V = np.linalg.eigh(S); A = (V * np.sqrt(np.clip(w, 0, None))).T.astype("float32")
    s1, c1, f1 = [], [], []
    for _ in range(int(np.ceil(n / 20000))):
        Y = g.standard_normal((20000, len(XX)), "float32") @ A; Y[:, :ns] = np.sqrt(1 - TAU) * Y[:, :ns] + np.sqrt(TAU) * g.standard_normal((20000, ns), "float32")
        R = cuantil(D, Y, mar); B = R[:, ns:] @ PS.T.astype("float32"); m = (B >= ALTO[D]).any(1); s1.append(R[m, :ns]); c1.append(B[m]); k = ~m & (R[:, :ns] >= ALTO[D]).any(1); f1.append((R[k, :ns], B[k]))
    return np.vstack(s1), np.vstack(c1), (np.vstack([a for a, _ in f1]), np.vstack([b for _, b in f1]))


firma = lambda R: tuple(tuple(sorted(R[z].items())) for z in ("LC", "AL"))


class Aviso:
    """Avisos perdidos por duración y cuenca, para un juego de parámetros."""
    def __init__(s, qs, n=160000, tope=500, fals=False, mar=None):
        s.r = {}; s.f = {}; s.n = {}; s.c = {}
        for D in DUR:
            S, B, F = simular(qs[D], D, n // (8 if RAP else 1), 100 + D, mar)
            for b in range(nb):
                k = np.flatnonzero(B[:, b] >= ALTO[D])[:tope]; s.r[D, b] = S[k]; s.n[D, b] = len(k)
            if fals: s.f[D] = (np.vstack([S, F[0]]), np.vstack([B, F[1]]))
    def _ve(s, D, b, regla):
        j = [IX[e] for e in regla[zona_b[b]]]; w = np.array(list(regla[zona_b[b]].values())); return (s.r[D, b][:, j] * w >= ALTO[D]).any(1)
    def perdidos(s, regla):                  # (duración, cuenca)
        k = firma(regla)
        if k not in s.c: s.c[k] = np.array([[1 - s._ve(D, b, regla).mean() for b in range(nb)] for D in DUR])
        return s.c[k]
    def combos(s, regla, cand, K):
        out = np.zeros((len(K), len(DUR), nb), "float32")
        for a, D in enumerate(DUR):
            for b in range(nb):
                q = (s.r[D, b][~s._ve(D, b, regla)][:, cand] < ALTO[D]) | ~ENZ[zona_b[b]][cand]; nn = max(s.n[D, b], 1)
                for i in range(0, len(K), 4000):
                    k = K[i:i + 4000]; m = q[:, k[:, 0]].copy()
                    for c_ in range(1, K.shape[1]): m &= q[:, k[:, c_]]
                    out[i:i + 4000, a, b] = m.sum(0) / nn
        return out
    def _m(s, S, D, b, regla):               # cuántas veces el umbral alcanza el pluviómetro que más marca
        j = [IX[e] for e in regla[zona_b[b]]]; return (S[:, j] * np.array(list(regla[zona_b[b]].values()), "float32")).max(1) / ALTO[D]
    def perdidos_igual(s, regla, ref):
        k = (firma(regla), firma(ref))
        if k not in s.c: s.c[k] = s._igual(regla, ref)
        return s.c[k]
    def _igual(s, regla, ref):               # como `perdidos`, pero con el umbral subido hasta no dar más falsas alarmas que la regla `ref`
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
rep = {}; OPC = json.loads((LOC / "entrada/ajustes_recomendacion.json").read_text())["opciones"]
nuevo = C[(C.clase != "no cumple") & (C.id != "crocker") & (C.dist_estacion_operativa_km > .3)]      # Crocker no es un sitio nuevo: allí ya hay una estación por reparar
orden = {"cumple con evidencia": 0, "probable": 1, "preguntar al Parque": 2, "sin verificar": 2}
for lista, q in {"con servicios": nuevo[nuevo.clase.isin(["cumple con evidencia", "probable"])], "todos": nuevo}.items():
    s = []
    for _, g in q.groupby("grupo"):
        g = g[g.clase.map(orden) == g.clase.map(orden).min()]; x = np.array([X[IX["c:" + i]] for i in g.id]); s.append(g.id.iloc[int(((x[:, None] - x[None]) ** 2).sum(-1).sum(1).argmin())])
    rep[lista] = s
V = {k: Var(f(cen[3])) for k, f in ESTR.items()}; AV = {k: Aviso({D: f(cen[D]) for D in DUR}, fals=k == "L central") for k, f in ESTR.items()}
sal["ventanas_simuladas"] = {f"{D} h": {NC[b]: AV["L central"].n[D, b] for b in range(nb)} for D in DUR}


def valores(k, red, regla, cand, K):
    """(a) y (b1) de cada combinación, por peso: % que quita de lo que falta en la red de partida."""
    j = [IX["c:" + i] for i in cand]; falta = V[k].queda(red) * V[k].v0; r = V[k].combos(red, j, K); p0 = AV[k].perdidos(regla); p = AV[k].combos(regla, j, K)
    return {w: (100 * (r / V[k].v0) @ W / ((falta / V[k].v0) @ W), 100 * (1 - (p.mean(1) @ W) / (p0.mean(0) @ W))) for w, W in PESOS.items()}


SUP = [(L_, r) for L_ in ESTR for r in RED]
# poda documentada: se quita el sitio que solo no llega al 5 % del mejor en ningún supuesto ni criterio
uno = {l: {(L_, r): valores(L_, RED[r], REGLA[r], s, np.arange(len(s))[:, None]) for L_, r in SUP} for l, s in rep.items()}
for l, s in list(rep.items()):
    ok = np.zeros(len(s), bool)
    for d in uno[l].values():
        for a, b in d.values(): ok |= (a >= .05 * a.max()) | (b >= .05 * max(b.max(), 1e-9))
    rep[l] = [i for i, k in zip(s, ok) if k]
sal["candidatos_en_la_busqueda"] = {k: len(v) for k, v in rep.items()}; print(sal["candidatos_en_la_busqueda"], sal["marginales"], sal["cuencas_anidadas_pct"])

# ------------------------------------------------------------------ búsqueda exhaustiva (1–8 con servicios; 1–3 con todos)
inf = C.set_index("id"); filas, frente, OPT, TODO, KM = [], [], {}, {}, {"con servicios": range(1, 9), "todos": range(1, 4)}
for l, s in rep.items():
    for k in KM[l]:
        K = np.array(list(itertools.combinations(range(len(s)), k)))
        for L_, r in SUP:
            for w, (a, b) in valores(L_, RED[r], REGLA[r], s, K).items():
                OPT[l, k, L_, r, w] = (a.max(), b.max())
                if k == 1: TODO[l, k, L_, r, w] = (a, b)
                for cr, v in (("varianza", a), ("avisos perdidos", b)):
                    i = int(v.argmax()); filas.append(dict(lista=l, equipos=k, estructura=L_, red=r, peso=w, criterio=cr, sitios=" + ".join(s[j] for j in K[i]), zonas=" + ".join(inf.zona[s[j]] for j in K[i]), reduce_varianza_pct=round(a[i], 1), reduce_perdidos_pct=round(b[i], 1)))
                if L_ == "L central" and k <= 3:          # frente de compromiso (no dominadas)
                    o = np.lexsort((-b, -a)); mx = -1
                    for i in o:
                        if b[i] > mx + 1e-9: mx = b[i]; frente.append(dict(lista=l, equipos=k, red=r, peso=w, sitios=" + ".join(s[j] for j in K[i]), reduce_varianza_pct=round(a[i], 2), reduce_perdidos_pct=round(b[i], 2)))
    print("búsqueda", l, flush=True)
if not PRUEBA: pd.DataFrame(filas).to_csv(LOC / "optimos_por_supuesto.csv", index=False); pd.DataFrame(frente).to_csv(LOC / "frente_compromiso.csv", index=False)
sal["mejor_primer_equipo"] = {cr: pd.Series([q["sitios"] for q in filas if q["lista"] == "con servicios" and q["equipos"] == 1 and q["criterio"] == cr]).value_counts().to_dict() for cr in ("varianza", "avisos perdidos")}; print(sal["mejor_primer_equipo"])


def eficiencias(l, S):
    k = len(S); s = rep[l]; K = np.array([sorted(s.index(i) for i in S)]); f = []
    for L_, r in SUP:
        for w, (a, b) in valores(L_, RED[r], REGLA[r], s, K).items():
            o = OPT[l, k, L_, r, w]; f.append(dict(longitud=L_, red=r, peso=w, a=float(a[0]), b=float(b[0]), ef_a=float(a[0] / o[0]), ef_b=float(b[0] / o[1]) if o[1] > 0 else 1.))
    return pd.DataFrame(f)


# escalera: en cada tamaño, el conjunto que contiene al anterior y tiene la mayor eficiencia media en el criterio donde le va peor
def nivel(e):
    n = min((e.ef_a >= .9).mean(), (e.ef_b >= .9).mean()); return "robusto" if n >= .9 else ("depende" if n >= .5 else "indicio")


ESC = {}
for l, s in rep.items():
    S = []; ESC[l] = {}
    for k in KM[l]:
        def nota(i, S=S):
            e = eficiencias(l, S + [i]); return min(e.ef_a.mean(), e.ef_b.mean())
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

# ------------------------------------------------------------------ intervalos por remuestreo de episodios, el mismo sorteo para todo
SUR = [e for e in LL if e not in ("punta_estrada", "n_glps06")]; TR = [0, 2, 4, 6, 8, 12, 16]; NE = int(lab.max()) + 1; PRE = {}      # mismo ajuste del script 43
GC = np.array([(L, s, nu, ka) for L in np.geomspace(1, 60, 60) for s in (.5, .75, 1, 1.25, 1.5) for nu in (0, .02, .05, .1, .15) for ka in (0, 4, 8, 12, 18, 26, 40.)])
for D in DUR:
    R = P.ventanas(LL[SUR], COB[SUR], D); ef = lab.rolling(D, min_periods=1).max().reindex(R.index).fillna(-1).astype(int).to_numpy(); m = (ef >= 0) & (R.max(axis=1).to_numpy() >= 1); Y = np.sqrt(R.to_numpy()[m]); g = ef[m]; S, d, dz = [], [], []
    for i, j in itertools.combinations(range(len(SUR)), 2):
        q = np.isfinite(Y[:, i]) & np.isfinite(Y[:, j])
        if q.sum() < 12 or len(np.unique(g[q])) < 5: continue
        x, y = Y[q, i], Y[q, j]; S.append([np.bincount(g[q], w_, NE) for w_ in (np.ones(q.sum()), x, y, x * x, y * y, x * y)]); d.append(np.hypot(E.x[SUR[i]] - E.x[SUR[j]], E.y[SUR[i]] - E.y[SUR[j]]) / 1000); dz.append((E.z[SUR[i]] - E.z[SUR[j]]) / 1000)
    d, dz = np.array(d), np.array(dz); Rv = P.ventanas(LL[EV], COB[EV], D); ep = lab.rolling(D, min_periods=1).max().reindex(Rv.index).fillna(-1).astype(int); k = ((ep >= 0) & (Rv.max(axis=1) >= 1)).to_numpy()
    PRE[D] = (np.array(S), np.digitize(d, TR), (1 - GC[:, 2:3]) * np.exp(-(np.sqrt(d[None] ** 2 + (GC[:, 3:4] * dz[None]) ** 2) / GC[:, 0:1]) ** GC[:, 1:2]), Rv.to_numpy()[k], ep.to_numpy()[k])


def ajusta(D, w):                            # correlograma con los episodios repetidos w veces
    S, tr_, M = PRE[D][:3]; n, sx, sy, xx, yy, xy = (S @ w).T
    with np.errstate(all="ignore"): r = (xy - sx * sy / n) / np.sqrt((xx - sx ** 2 / n) * (yy - sy ** 2 / n))
    ok = np.isfinite(r) & (n >= 8); p = np.where(ok, n, 0.)
    for t in np.unique(tr_): p[tr_ == t] /= max(p[tr_ == t].sum(), 1e-9)
    return tuple(GC[(((M[:, ok] - r[ok]) ** 2) @ p[ok]).argmin()])


def marginal(D, w): v, e = PRE[D][3:]; v = np.repeat(v, w[e].astype(int), 0).ravel(); v = np.sort(v[np.isfinite(v)]); u = np.quantile(v, .95); return (v, u, (v[v > u] - u).mean())


for D in DUR: assert np.allclose(ajusta(D, np.ones(NE)), cen[D], rtol=.02), (D, ajusta(D, np.ones(NE)), cen[D])      # sin remuestrear, sale el ajuste central
NB = 3 if RAP else 60; g = np.random.default_rng(77); VB, AB, kap = [], [], []
for _ in range(NB):
    w = np.bincount(g.integers(0, NE, NE), minlength=NE).astype(float); q = {D: ajusta(D, w) for D in DUR}; kap.append(q[3][3]); VB.append(Var(q[3])); AB.append(Aviso(q, n=60000, tope=250, fals=True, mar={D: marginal(D, w) for D in DUR}))
print("remuestreo listo", flush=True); MU_ = {}; pct = lambda v: np.percentile(v, [5, 95]).tolist()
sal["remuestreo"] = dict(n=NB, kappa_3h=dict(pd.Series(kap).value_counts()))


def opcion(red0, reg0, red1, reg1, w="A", tor=False, clave=None):
    """% que quita de lo que falta, en los dos criterios, con intervalo del 90 %; con `tor`, también los minutos de las tormentas de celda."""
    W = PESOS[w]; c = V["L central"]; ac = AV["L central"]; o = {}
    fa = lambda v: 100 * (1 - (v.queda(red1) @ W) / (v.queda(red0) @ W)); fb = lambda v: 100 * (1 - (v.perdidos(reg1).mean(0) @ W) / (v.perdidos(reg0).mean(0) @ W)); fi = lambda v: 100 * (1 - (v.perdidos_igual(reg1, reg0).mean(0) @ W) / (v.perdidos(reg0).mean(0) @ W))
    A_, B_, G_ = [fa(v) for v in VB], [fb(v) for v in AB], [fi(v) for v in AB]
    if clave: MU_[clave] = (np.array(A_), np.array(B_), np.array(G_))
    p0, p1 = ac.perdidos(reg0), ac.perdidos(reg1); f0, f1 = c.queda(red0) @ W, c.queda(red1) @ W
    o["varianza_pct"], o["perdidos_reduce_pct"], o["perdidos_igual_reduce_pct"] = [fa(c), *pct(A_)], [fb(ac), *pct(B_)], [fi(ac), *pct(G_)]
    o["varianza_total_falta_pct"], o["varianza_total_quita_puntos"] = [100 * f0, 100 * f1], 100 * (f0 - f1)
    o["perdidos_antes_pct"], o["perdidos_despues_pct"] = 100 * p0.mean(0) @ W, 100 * p1.mean(0) @ W; o["perdidos_igual_falsas_pct"] = [100 * p0.mean(0) @ W, 100 * ac.perdidos_igual(reg1, reg0).mean(0) @ W]
    o["perdidos_despues_ic90"], o["perdidos_igual_ic90"] = pct([100 * v.perdidos(reg1).mean(0) @ W for v in AB]), pct([100 * v.perdidos_igual(reg1, reg0).mean(0) @ W for v in AB])
    o["perdidos_por_ventana_pct"] = {f"{D} h": [100 * p0[a] @ W, 100 * p1[a] @ W] for a, D in enumerate(DUR)}; o["perdidos_por_cuenca_pct"] = {NC[b]: [100 * p0[:, b].mean(), 100 * p1[:, b].mean()] for b in range(nb)}
    f0, f1 = ac.falsos(reg0), ac.falsos(reg1); o["avisos_sin_lluvia_en_la_cuenca_pct"] = [100 * np.nanmean(f0, 0) @ W, 100 * np.nanmean(f1, 0) @ W]
    if tor:
        a, b = tormentas(reg0, reg0, CEL), tormentas(reg1, reg0, CEL); g = np.random.default_rng(5); dif = {z: [] for z in ZT}; dv = {z: [] for z in ZT}
        for _ in range(30 if RAP else 300):
            i = g.integers(0, len(cat), len(cat))
            for z in ZT:
                t0, t1 = TQ(reg0, z), TQ(reg1, z); inn, out = IN[z][i] & CEL[i], ~IN[z][i] & CEL[i]
                f0_ = np.isfinite(t0[UNO, i][out]).mean(); fm = np.isfinite(t1[:, i][:, out]).mean(1); m_ = int(np.argmax(fm <= f0_ + 1e-9)) if (fm <= f0_ + 1e-9).any() else len(MU) - 1
                q = lambda t: np.clip(TL[z][i][inn] - t[i][inn], 0, 180).mean(); dif[z].append(q(t1[m_]) - q(t0[UNO])); dv[z].append(q(t1[UNO]) - q(t0[UNO]))
        o["tormentas_celdas"] = {z: dict(n=a[z]["n"], antes=a[z]["vigente"], despues=b[z]["vigente"], igual_falsas=b[z]["igual_falsas"], minutos_ganados=b[z]["vigente"]["minutos"] - a[z]["vigente"]["minutos"], minutos_ganados_ic90=pct(dv[z]),
                                         minutos_ganados_igual_falsas=b[z]["igual_falsas"]["minutos"] - a[z]["vigente"]["minutos"], minutos_ganados_igual_falsas_ic90=pct(dif[z])) for z in ZT}
    return o


_tq = {}
def TQ(regla, z):
    k = (z, tuple(sorted(regla[ZT[z]].items())))
    if k not in _tq: _tq[k] = t_red(regla, z)
    return _tq[k]


# ------------------------------------------------------------------ acciones sin equipo nuevo, frente a la regla vigente
def reg_acc(*es, base=VIG): return mas(base, *es, forzar=("manzanillo_espol",))      # El Manzanillo queda lejos de las dos zonas: se mete a la fuerza para ver qué pasaría
ACC = {"Añadir Miconia y EPMAPASC a la regla de La Cascada": (SEG, AMP), "Añadir solo Miconia": (SEG, {"LC": VIG["LC"] | {"miconia": .75}, "AL": VIG["AL"]}), "Añadir solo EPMAPASC": (SEG, {"LC": VIG["LC"] | {"epmapasc_espol": 1}, "AL": VIG["AL"]})}
ACC |= {n: (SEG + [e], reg_acc(e)) for n, e in {"Devolver Los Guayabillos a la regla": "n_glps05", "Reparar Cerro Crocker": "n_glps01", "Estabilizar El Manzanillo": "manzanillo_espol", "Terminar la estación en instalación": EI}.items()}
tod = ["n_glps05", "n_glps01", EI]; ACC["Todas las anteriores"] = (SEG + tod + ["manzanillo_espol"], reg_acc(*tod, base=AMP))      # El Manzanillo solo estima, no entra en la regla
if not SIN: ACC["Si falla la estación del INAMHI (M0191)"] = ([e for e in SEG if e != "M0191"], sin(VIG, "M0191"))
sal["acciones"] = {n: opcion(SEG, VIG, *q, tor=True) for n, q in ACC.items()}
def imprime(n, o): print(f"{n[:52]:52s} var {o['varianza_pct'][0]:5.1f} [{o['varianza_pct'][1]:.0f}–{o['varianza_pct'][2]:.0f}] {o['varianza_total_quita_puntos']:4.1f} pts | perd {o['perdidos_antes_pct']:.1f}→{o['perdidos_despues_pct']:.1f} quita {o['perdidos_reduce_pct'][0]:5.1f} [{o['perdidos_reduce_pct'][1]:.0f}–{o['perdidos_reduce_pct'][2]:.0f}] | a igual falsas quita {o['perdidos_igual_reduce_pct'][0]:5.1f} [{o['perdidos_igual_reduce_pct'][1]:.0f}–{o['perdidos_igual_reduce_pct'][2]:.0f}]", flush=True)
for n, o in sal["acciones"].items(): imprime(n, o)

# el nivel de partida, con su intervalo: sirve para comparar sitios, no para contar avisos
W = PESOS["A"]; sal["base"] = {n: dict(perdidos_pct=100 * AV["L central"].perdidos(q).mean(0) @ W, ic90=pct([100 * v.perdidos(q).mean(0) @ W for v in AB]), varianza_sin_explicar_pct=100 * V["L central"].queda(e) @ W, varianza_ic90=pct([100 * v.queda(e) @ W for v in VB])) for n, (e, q) in ({"vigente": (SEG, VIG)} | {r: (RED[r], REGLA[r]) for r in RED}).items()}; print({n: {a: np.round(b, 1).tolist() for a, b in q.items()} for n, q in sal["base"].items()})

# un solo equipo nuevo en cada sitio, y las combinaciones que cita el informe, en los tres estados de la red
ind, opc = {}, {}
for i in sorted(set(rep["todos"]) | set(rep["con servicios"])):
    e = "c:" + i; fz_ = (CONTROL,); ind[i] = {r: opcion(RED[r], REGLA[r], RED[r] + [e], mas(REGLA[r], e, forzar=fz_), clave=(i, r)) for r in RED}
for n, S in OPC.items():
    es = ["c:" + i for i in S]; opc[n] = dict(sitios=S) | {r: opcion(RED[r], REGLA[r], RED[r] + es, mas(REGLA[r], *es), tor=r == "i" and n in ("T", "CAM", "F274", "T_JP_CAM"), clave=(n, r)) for r in RED}
    if len(S) == 1 or n == "T_JP_CAM": opc[n]["vigente"] = opcion(SEG, VIG, SEG + es, mas(VIG, *es), tor=n in ("T", "CAM", "F274"))
    for w in "BC": opc[n][f"i.{w}"] = opcion(SEG, AMP, SEG + es, mas(AMP, *es), w)
    for r in RED: imprime(f"{n} [{r}]", opc[n][r])
opc["CONTROL"] = dict(sitios=["aeropuerto_baltra"]) | {"vigente": opcion(SEG, VIG, SEG + [CONTROL], mas(VIG, CONTROL, forzar=(CONTROL,)))} | {r: opcion(RED[r], REGLA[r], RED[r] + [CONTROL], mas(REGLA[r], CONTROL, forzar=(CONTROL,))) for r in RED}; imprime("control [i]", opc["CONTROL"]["i"])
fr_ = tuple("c:" + i for i in OPC["RP"]); opc["RP_en_las_dos_zonas"] = {n: {r: opcion(RED[r], REGLA[r], RED[r] + ["c:" + i for i in OPC[n]], mas(REGLA[r], *["c:" + i for i in OPC[n]], forzar=fr_)) for r in RED} for n in ("RP", "T_JP_RP", "S5")}      # sensibilidad al corte de 3,5 km
s5_ = ["c:" + i for i in OPC["S8"]]; opc["S8_forzado"] = {f"{k}": opcion(SEG, AMP, SEG + s5_[:k], mas(AMP, *s5_[:k], forzar=s5_)) for k in (4, 5, 8)}      # qué pasa si los extras entran en todas las reglas

# comparación por pares: en qué parte de los mismos sorteos gana una opción a otra
CR = ("varianza", "avisos", "avisos_igual_falsas"); par = {}
for a, b in [(n, "T") for n in OPC if n != "T" and len(OPC[n]) == 1] + [("ML", "F274"), ("ML", "CAM"), ("F274", "CAM"), ("T_JP_ML", "T_JP_SAL"), ("T_JP_CAM", "T_JP_SAL"), ("CAM_JP_SAL", "T_JP_SAL"), ("T_JP", "T_SAL"), ("T_JP_SAL", "T_JP"), ("T_ML", "T_JP"), ("CAM_JP", "T_JP"), ("T_CAM", "T_JP"), ("T_CAM", "T_SAL"), ("EST", "F274"), ("EST", "CAM"), ("EST", "ML"), ("T_JP_CAM", "T_CAM"), ("T_CAM_EST", "T_JP_CAM"), ("T_JP_ML", "T_JP_CAM")]:
    par[f"{a}|{b}"] = {r: {c: dict(gana_pct=round(100 * float((MU_[a, r][k] > MU_[b, r][k]).mean())), diferencia_ic90=pct(MU_[a, r][k] - MU_[b, r][k])) for k, c in enumerate(CR)} for r in RED}
sal["pares"] = par; print({a: {r: [q[r][c]["gana_pct"] for c in CR] for r in RED} for a, q in par.items()})
sal["mejor_en_remuestreo"] = {l: {r: {c: (pd.Series([max(s, key=lambda i: MU_[i, r][k][b]) for b in range(NB)]).value_counts(normalize=True) * 100).round(0).to_dict() for k, c in enumerate(CR)} for r in RED} for l, s in rep.items()}; print(json.dumps(sal["mejor_en_remuestreo"], ensure_ascii=False))

# contraste: la mejor combinación si los avisos perdidos se cuentan a igual tasa de falsas alarmas (no entra en la regla de certeza)
ig = []; MIRA = {1: ("T", "CAM", "SAL"), 2: ("T_JP", "T_SAL", "T_CAM", "CAM_JP", "CAM_SAL"), 3: ("T_JP_SAL", "T_JP_RP", "CAM_JP_SAL", "T_JP_CAM", "T_CAM_SAL")}
for k in (1, 2, 3):
    for r in RED:
        v = AV["L central"]; p0 = v.perdidos(REGLA[r]).mean(0); s = rep["con servicios"]; q = {S: v.perdidos_igual(mas(REGLA[r], *["c:" + i for i in S]), REGLA[r]).mean(0) for S in itertools.combinations(sorted(s), k)}
        for w, W in PESOS.items():
            f = {S: 100 * (1 - (x @ W) / (p0 @ W)) for S, x in q.items()}; m = max(f, key=f.get); ig.append(dict(equipos=k, red=r, peso=w, mejor=" + ".join(m), mejor_reduce_pct=round(f[m], 1), combinaciones=len(f), puestos={n: [1 + sum(x > f[tuple(sorted(OPC[n]))] + 1e-9 for x in f.values()), round(f[tuple(sorted(OPC[n]))], 1)] for n in MIRA[k] if set(OPC[n]) <= set(s)}))
sal["contraste_igual_falsas"] = ig; print(pd.DataFrame(ig).to_string())
sal["certeza_opciones"] = {n: dict(nivel=nivel(e), ef_a_min=e.ef_a.min(), ef_b_min=e.ef_b.min(), pct_supuestos_a=100 * (e.ef_a >= .9).mean(), pct_supuestos_b=100 * (e.ef_b >= .9).mean(), por_red={r: [100 * (g.ef_a >= .9).mean(), 100 * (g.ef_b >= .9).mean()] for r, g in e.groupby("red")}) for n in [n for q in MIRA.values() for n in q] if set(OPC[n]) <= set(rep["con servicios"]) for e in [eficiencias("con servicios", OPC[n])]}; print(sal["certeza_opciones"])

# otras dos comprobaciones con el ajuste central: cuencas sin solape y un solo factor de umbral por zona
W = PESOS["A"]; tres = lambda v, a, n, r, ig_=None: [100 * (1 - (v.queda(RED[r] + ["c:" + i for i in OPC[n]]) @ W) / (v.queda(RED[r]) @ W)), 100 * (1 - (a.perdidos(mas(REGLA[r], *["c:" + i for i in OPC[n]])).mean(0) @ W) / (a.perdidos(REGLA[r]).mean(0) @ W)), 100 * (1 - (a.perdidos_igual(mas(REGLA[r], *["c:" + i for i in OPC[n]]), REGLA[r]).mean(0) @ W) / (a.perdidos(REGLA[r]).mean(0) @ W))]
REV = ("T", "CAM", "SAL", "JP", "F274", "ML", "EST", "T_CAM", "T_JP", "T_JP_CAM", "T_JP_SAL", "T_JP_ML"); PB0, PS0 = PB, PS


def sin_solape(M, xy):                       # a cada cuenca se le quita lo que ya cuenta otra menor que está dentro
    M = M.copy()
    for i, c in enumerate(NC):
        for c2 in NC:
            if c2 != c and CU[c2].area < CU[c].area and CU[c].intersection(CU[c2]).area / CU[c2].area > .5: M[i, [CU[c2].contains(Point(*(p * 1000))) for p in xy]] = 0
        M[i] /= M[i].sum()
    return M


PB, PS = sin_solape(PB0, BX), sin_solape(PS0, BX[ks]); v_, a_ = Var(cen[3]), Aviso(cen, fals=True); sal["cuencas_sin_solape"] = {n: {r: tres(v_, a_, n, r) for r in RED} for n in REV}; PB, PS = PB0, PS0; print("sin solape", {n: {r: np.round(q, 0).tolist() for r, q in o.items()} for n, o in sal["cuencas_sin_solape"].items()})


def igual_por_zona(a, r1, r0):               # un único factor por zona, con la suma de falsas alarmas de las cuatro duraciones
    o = np.zeros((len(DUR), nb)); mz = lambda D, R, z: (a.f[D][0][:, [IX[e] for e in R[z]]] * np.array(list(R[z].values()), "float32")).max(1) / ALTO[D]
    for z in ("LC", "AL"):
        bz = [b for b in range(nb) if zona_b[b] == z]; no = {D: (a.f[D][1][:, bz] < ALTO[D]).all(1) for D in DUR}; k = sum(int((mz(D, r0, z)[no[D]] >= 1).sum()) for D in DUR); m = np.sort(np.concatenate([mz(D, r1, z)[no[D]] for D in DUR]))[::-1]; fz_ = max(1., float(m[k]) * (1 + 1e-6)) if k < len(m) else 1.
        for i, D in enumerate(DUR):
            for b in bz: o[i, b] = (a._m(a.r[D, b], D, b, r1) < fz_).mean()
    return o


sal["factor_por_zona"] = {n: {r: 100 * (1 - (igual_por_zona(AV["L central"], mas(REGLA[r], *["c:" + i for i in OPC[n]]), REGLA[r]).mean(0) @ W) / (AV["L central"].perdidos(REGLA[r]).mean(0) @ W)) for r in RED} for n in REV}; print("factor por zona", {n: {r: round(x) for r, x in o.items()} for n, o in sal["factor_por_zona"].items()})
j = [IX["miconia"], IX["n_glps09"]]; r3 = []
for p in cat.to_dict("records"): p = {a: b for a, b in p.items() if b == b}; n = int(round(p["dur_h"] * 12)) + 36; c = np.vstack([np.zeros(2), m32.lluvia_puntos(p, X[j, 0] * 1000, X[j, 1] * 1000, Z[j] * 1000, n).cumsum(0)]); r3.append((c[36:] - c[:-36]).max(0))
r3 = np.array(r3); q = CEL & (r3.max(1) >= 30); sal["correlacion_tormentas_miconia_santa_rosa_3h"] = dict(celdas=float(np.corrcoef(np.sqrt(r3[q]).T)[0, 1]), n=int(q.sum())); print(sal["correlacion_tormentas_miconia_santa_rosa_3h"])

# ------------------------------------------------------------------ fallos: N−1 y el apagón rural del 30-oct
def estado(red, regla, w="A"): return dict(varianza_sin_explicar_pct=100 * V["L central"].queda(red) @ PESOS[w], perdidos_pct=100 * AV["L central"].perdidos(regla).mean(0) @ PESOS[w])
fal = {}; REDTXT_EI = "la estación en instalación"; RUR = ["n_glps09", "n_glps05", "manzanillo_espol"]
def fallos(red, regla): return {"sin fallo": estado(red, regla)} | {f"sin {P.CORTO.get(e, REDTXT_EI if e == EI else e)}": estado([x for x in red if x != e], sin(regla, e)) for e in red} | {"apagón rural del 30-oct": estado([x for x in red if x not in RUR], sin(regla, *RUR))}
fal["vigente"] = fallos(SEG, VIG)
for r in RED: fal[r] = fallos(RED[r], REGLA[r])
for n in ("T", "CAM", "T_CAM", "T_JP_CAM", "T_JP_SAL"):
    es = ["c:" + i for i in OPC[n]]
    for r in RED: f = fallos(RED[r] + es, mas(REGLA[r], *es)); f["apagón rural y los nuevos sin batería"] = estado([x for x in RED[r] if x not in RUR], sin(REGLA[r], *RUR)); fal[f"{n}|{r}"] = f
sal["fallos"] = fal
for k in ("vigente", "i", "g", "ii"): print(k, {a: (round(b["varianza_sin_explicar_pct"]), round(b["perdidos_pct"])) for a, b in fal[k].items()})

# latencia: lo que se pierde si el dato llega tarde (celdas, regla ampliada)
sal["celdas_total"] = int(CEL.sum()); sal["latencia"] = {str(m): {z: float(np.clip(TL[z][IN[z] & CEL] - TQ(AMP, z)[UNO][IN[z] & CEL] - m, 0, 180).mean()) for z in ZT} for m in (0, 5, 10, 15, 30, 60)}

# ------------------------------------------------------------------ (b3) eventos reales
G = lambda s: pd.Timestamp(s, tz="Etc/GMT+6").tz_convert("UTC"); hl = lambda t: (t - pd.Timedelta(hours=6)).strftime("%d-%b %H:%M"); Q = {D: P.ventanas(LL, COB, D, paso=10) for D in (1, 3, 24, 72)}
def primera(regla, z, a, b, f, u=1.):
    m = pd.Series(False, index=Q[1][a:b].index)
    for e, w in regla[z].items():
        if e in LL:
            for D, t in ((1, 30.), (3, 60.), (24, 100.)): m |= (Q[D][e][a:b] * w >= t * f * u)
    return m.idxmax() if m.any() else None
RR = {"regla vigente": VIG, "vigente y WeatherLink": {"LC": VIG["LC"] | {"pa_weatherlink": 1}, "AL": VIG["AL"]}, "+ Miconia y EPMAPASC": AMP, "+ Los Guayabillos": mas(VIG, "n_glps05"), "+ Miconia, EPMAPASC y Los Guayabillos": mas(AMP, "n_glps05")} | {f"ampliada sin {P.CORTO[e]}": sin(AMP, e) for e in ("n_glps09", "miconia", "evolucion", "casa_marina", "epmapasc_espol")}
real = {}
for ev, (a, b, ref, f) in {"30-oct": (G("2026-10-30 06:00"), G("2026-10-31 06:00"), G("2026-10-30 21:20"), 1.), "21-nov": (G("2026-11-20 12:00"), G("2026-11-21 09:00"), G("2026-11-21 04:21"), .8)}.items():
    real[ev] = {n: (lambda t: dict(hora=hl(t) if t is not None else None, horas_antes=round((ref - t).total_seconds() / 3600, 2) if t is not None else None))(primera(r, "LC", a, b, f)) for n, r in RR.items()}
a, b = G("2026-11-12 00:00"), G("2026-11-16 00:00"); sal["evento_14_15_nov"] = dict(maximos_mm={P.CORTO[e]: {f"{D} h": round(float(Q[D][e][a:b].max()), 1) for D in Q} for e in VIG["AL"]}, primera_alto_24h_o_menos=(lambda t: hl(t) if t is not None else None)(primera(VIG, "AL", a, b, 1.)),
    primera_72h_200mm={P.CORTO[e]: (hl((Q[72][e][a:b] >= 200).idxmax()) if (Q[72][e][a:b] >= 200).any() else None) for e in VIG["AL"]}); print(sal["evento_14_15_nov"])
sal["eventos_reales"] = real; print(json.dumps(real, ensure_ascii=False, indent=0))
ce = []                                          # en los episodios fuertes con la red actual: ¿qué red llega a «alto»?
for q in tabep.itertuples():
    if q.inicio_utc < pd.Timestamp("2026-09-16", tz="UTC"): continue
    t = {n: primera(r, "LC", q.inicio_utc, q.fin_utc, 1.) for n, r in RR.items()}; ce.append(dict(inicio=hl(q.inicio_utc)) | {n: (hl(v) if v is not None else "") for n, v in t.items()})
ce = pd.DataFrame(ce); PRUEBA or ce.to_csv(P.DATOS / "episodios_por_regla.csv", index=False); print(ce.to_string())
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
    con[ev] = dict(estaciones=[P.CORTO[e] for e in ok], aviso_regla_ampliada=hl(t1) if t1 is not None else None, sitios={i: dict(antes_que_la_red_pct=round(100 * float((prim[:, IX["c:" + i]] < m1).mean())), llega_a_alto_pct=round(100 * float(np.isfinite(prim[:, IX["c:" + i]]).mean()))) for i in sorted(set(rep["todos"]) | set(rep["con servicios"]) | {i for S in OPC.values() for i in S})})
sal["condicionada"] = con; print({e: (v["aviso_regla_ampliada"], v["sitios"]) for e, v in con.items()})

# ------------------------------------------------------------------ salidas (se guarda antes de comprobar y otra vez al final)
def lim(o):
    if isinstance(o, dict): return {str(k): lim(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)): return [lim(v) for v in o]
    if isinstance(o, (float, np.floating)): return round(float(o), 3) if np.isfinite(o) else None
    if isinstance(o, np.integer): return int(o)
    return o


def guardar(): (LOC / SALIDA).write_text(json.dumps(lim(sal | {"individuales": ind, "opciones": opc, "listas": rep}), ensure_ascii=False, indent=1))


guardar()

# ------------------------------------------------------------------ comprobaciones
comp = {}
hoy45 = SEG if not SIN else SEG + ["M0191"]; t45 = pd.read_csv(LOC / "valor_por_opcion.csv").set_index("opcion").voi_pct; dd = [(i, round(float(100 * (1 - (V["L central"].queda(hoy45 + ["c:" + i]) * V["L central"].v0) @ PESOS["A"] / ((V["L central"].queda(hoy45) * V["L central"].v0) @ PESOS["A"]))), 1), float(t45[inf.nombre[i]])) for i in rep["todos"] if inf.nombre[i] in t45.index]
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
pub = {k: sal[k] for k in ("umbrales_alto_mm", "umbral_6h", "pesos", "cuencas_anidadas_pct", "marginales", "ventanas_simuladas", "candidatos_en_la_busqueda", "zonas_primer_equipo", "remuestreo", "base", "acciones", "latencia", "evento_14_15_nov", "eventos_reales", "episodios_reales", "comprobaciones")} | {"fallos": {k: fal[k] for k in ("vigente", "i", "g", "ii")}}
if not PRUEBA: P.escribir_json("optimizacion_resumen.json", pub)      # sin anfitriones: se versiona
