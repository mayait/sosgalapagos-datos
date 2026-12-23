# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Umbral de lluvia en 6 horas (R6h) para la regla del nivel: qué dice el modelo 2D.

Pedido del Parque Nacional Galápagos. Parte de las 500 tormentas de cada isla (script 32) y añade:
  1. «correr»: un lote APARTE de 150 tormentas por isla que duran exactamente 6 h, con láminas en el núcleo de 2 a 100 años según la
     curva IDF de 6 h (34_curvas_idf.py), pasadas por el modelo 2D. No entran en el ajuste: sirven para comprobarlo.
  2. «analizar»: con los umbrales VIGENTES de cada zona fijos (1, 3 y 24 h, los de umbrales_inundacion.json de la plataforma):
       - barrido de R6h: detección (POD), falsas alarmas (POFD) y minutos de aviso que añade;
       - R6h elegido: el más bajo que añade ≤ 1 punto de POFD (con remuestreo de tormentas y con costos de 0,5 y 2 puntos);
       - R6h de «igual rareza»: el periodo de retorno de 6 h que corresponde a los umbrales vigentes de 3 y 24 h, por pluviómetro;
       - la misma prueba con la red que hoy transmite (sin Los Guayabillos y con Evolución, Casa Marina y Miconia);
       - ¿serviría rediseñar la regla con 6 h? Validación cruzada de reglas con y sin esa ventana;
       - comprobación en el lote de 6 h.
  3. «figuras».
Con «basta superar uno», R6h solo añade avisos si U3h < U6h < mín(U24h, 2·U3h) (demostración en 32_…: rango_util_6h).
Modelo propio, no dato oficial.

Uso (desde geodatos/): .venv/bin/python -I scripts/45_umbral_6h.py correr|analizar|figuras [--procesos 8]
Salidas: estudios/tormentas/datos/<isla>/{catalogo_6h.csv, resultados_6h.csv, umbral_6h.json, barrido_6h.csv} y figuras/ventana_6h_<isla>.png
"""
import csv, importlib.util, json, math, pathlib, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("m32", ROOT / "scripts/32_tormentas_sinteticas.py")
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
IDF = ROOT / "estudios/idf/datos"
ISLAS = ("santa-cruz", "san-cristobal")
N6 = 150; ID0 = 1000; DUR = 6.0
SEMILLA6 = {"santa-cruz": 61030, "san-cristobal": 61031}
T_RANGO = (2.0, 100.0)
NUCLEO = {"santa-cruz": "Los Guayabillos", "san-cristobal": "Cerro Alto"}      # curva IDF de 6 h que da la lámina en el núcleo
# umbrales vigentes (plataforma, clima/datos/umbrales_inundacion.json, 21-nov-2026) y factor con suelo húmedo
SC = {"medio": (15, 30, 50), "alto": (30, 60, 100), "muy alto": (45, 90, 150)}
SCB = {"medio": (20, 35, 80), "alto": (55, 95, 230), "muy alto": (80, 140, 330)}
VIGENTE = {"santa-cruz": (SC, 0.8), "san-cristobal": (SCB, 1.0)}
NIVELES = ("medio", "alto", "muy alto")
# zonas de la regla en vivo → puntos del modelo (se inunda si se inunda cualquiera de sus puntos)
ZONA_VIVA = {"santa-cruz": {"la-cascada": ["La Cascada"], "santa-cruz-alta": ["Bellavista"]},
             "san-cristobal": {"san-cristobal": ["Barrio Frío (desembocadura)", "El Manzanillo", "El Progreso"]}}
# estaciones añadidas a la regla después del script 32 (lat, lon, cota): estaciones.csv del ZIP público del clima
NUEVAS = {"Evolución": (-0.747, -90.315, 10), "Casa Marina": (-0.746458, -90.312935, 3), "Miconia": (-0.6663, -90.3764, 422)}
RED = {"la-cascada": {"red del script 32": [("Los Guayabillos", 1.0), ("Santa Rosa", 0.75), ("INAMHI Puerto Ayora", 1.0), ("Erna (Puerto Ayora)", 1.0)],
                      "red de hoy": [("Santa Rosa", 0.75), ("INAMHI Puerto Ayora", 1.0), ("Erna (Puerto Ayora)", 1.0), ("Evolución", 1.0), ("Casa Marina", 1.0)]},
       "santa-cruz-alta": {"red del script 32": [("Los Guayabillos", 1.0), ("Santa Rosa", 1.0), ("Cerro Crocker", 1.0)],
                           "red de hoy": [("Santa Rosa", 1.0), ("Miconia", 1.0)]},
       "san-cristobal": {"red de hoy": [(s, 1.0) for s in M.ESTACIONES["san-cristobal"]]}}


# ---------------------------------------------------------------- IDF (de los archivos versionados: no hace falta GAR)
def idf():
    raz = {r["punto"]: r for r in csv.DictReader(open(IDF / "razones_puntos.csv"))}
    fcd = json.loads((IDF / "resumen_idf.json").read_text())["fcd"]
    return raz, fcd


def periodo(punto, d_h, mm):
    """Periodo de retorno (años, Gumbel) de mm en d_h horas en un pluviómetro."""
    raz, fcd = idf(); r = raz[punto]; mu, beta = fcd[r["referencia"]]["gumbel"]
    x = mm / float(r[f"razon_{d_h}h"])
    return 1 / -math.expm1(-math.exp(-(x - mu) / beta))


def lamina(punto, d_h, T):
    raz, fcd = idf(); r = raz[punto]; mu, beta = fcd[r["referencia"]]["gumbel"]
    return float(r[f"razon_{d_h}h"]) * (mu - beta * math.log(-math.log(1 - 1 / T)))


# ---------------------------------------------------------------- lote de 6 h
def catalogo6(isla, d):
    """Mismo generador (forma, humedad, pérdidas) con otra semilla; duración fija de 6 h y lámina de 2–100 años."""
    guardada = M.SEMILLA[isla]; M.SEMILLA[isla] = SEMILLA6[isla]
    try: cat = M.generar_catalogo(isla, N6, d)
    finally: M.SEMILLA[isla] = guardada
    y = [-math.log(-math.log(1 - 1 / T)) for T in T_RANGO]             # uniforme en la variable reducida de Gumbel
    orden = np.random.default_rng(SEMILLA6[isla]).permutation(N6)
    for p, k in zip(cat, orden):
        yk = y[0] + (y[1] - y[0]) * (k + 0.5) / N6; T = 1 / (1 - math.exp(-math.exp(-yk)))
        p.update(id=ID0 + p["id"], dur_h=DUR, D_mm=round(lamina(NUCLEO[isla], 6, T), 1), T_anios=round(T, 1))
    return cat


def _ini(isla): M._ini(isla)
def _una(p): return M._una(p)


def correr(procesos):
    from multiprocessing import Pool
    for isla in ISLAS:
        d = M.dominio(isla); cat = catalogo6(isla, d)
        (M.CACHE / isla / "corridas").mkdir(parents=True, exist_ok=True)
        with open(M.EST / "datos" / isla / "catalogo_6h.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["id", "tipo", "centro", "dur_h", "D_mm", "T_anios", "pico", "kappa", "P5d_mm", "F_mmh", "cx", "cy", "sigma_m", "fondo",
                                               "vel_ms", "dir_grados", "razon_costa", "cota_tope_m"]); w.writeheader(); w.writerows(cat)
        t0 = time.time()
        with Pool(procesos, initializer=_ini, initargs=(isla,)) as pool:
            for i, _ in enumerate(pool.imap_unordered(_una, cat), 1):
                if i % 25 == 0: print(f"{isla}: {i}/{N6} ({time.time() - t0:.0f} s)", flush=True)


def leer6(isla):
    out = []
    for r in csv.DictReader(open(M.EST / "datos" / isla / "catalogo_6h.csv")):
        p = {k: (v if k in ("tipo", "centro") else (float(v) if v not in ("", None) else None)) for k, v in r.items()}; p["id"] = int(p["id"]); out.append(p)
    return out


# ---------------------------------------------------------------- análisis
def estaciones(isla, d):
    from pyproj import Transformer
    st = {k: (v[0], v[1], v[2]) for k, v in d["estaciones_xy"].items()}
    if isla == "santa-cruz":
        T = Transformer.from_crs(4326, d["epsg"], always_xy=True).transform
        for k, (la, lo, z) in NUEVAS.items(): st[k] = (*T(lo, la), z)
    return st


def previos(isla, zonas, red, cat, st):
    """Como premax_por_tormenta, para una zona viva: se inunda si cualquiera de sus puntos llega a 0,3 m (la primera llegada)."""
    nm = list(st); xs, ys, cz = (np.array([st[k][i] for k in nm]) for i in range(3))
    est, pes = [s for s, _ in red], [w for _, w in red]; por = []
    for zn in zonas:
        por.append(M.premax_por_tormenta(isla, zn, M.ZONAS[isla][zn], cat, nm, xs, ys, cz, est, pes))
    out = []
    for xs_ in zip(*por):
        inund = [x for x in xs_ if x["imp"]]
        out.append(min(inund, key=lambda x: x["k_arr"]) if inund else xs_[0])
    return out


def arreglos(D_):
    return np.array([x["pm"] for x in D_]), np.array([x["imp"] for x in D_]), np.array([x["P5d"] for x in D_]) > 53


def medir(D_, th, kw):
    pm, imp, wet = arreglos(D_); a, b = M.evaluar(th[None, :], pm, imp, wet, kw)
    return dict(POD=round(float(a[0]), 3), POFD=round(float(b[0]), 3), aviso_min=M.anticipacion(D_, th, kw))


def ganancia(D_, th, kw):
    """Minutos que R6h adelanta el primer aviso en cada tormenta que inunda."""
    base = th.copy(); base[2] = M.INF; g = []
    for x in D_:
        if not x["imp"]: continue
        f = kw if x["P5d"] > 53 else 1.0
        def k_(u):
            cr = np.zeros(len(x["Rz"][1]), bool)
            for v, t_ in zip(M.VENTANAS_H, u): cr |= x["Rz"][v] >= t_ * f
            return int(np.argmax(cr)) if cr.any() else None
        a, b = k_(base), k_(th)
        if b is None or b > x["k_arr"]: g.append(0.0)
        else: g.append(((a if a is not None and a <= x["k_arr"] else x["k_arr"]) - b) * M.DT_B / 60)
    g = np.array(g)
    return dict(tormentas_que_inundan=len(g), con_aviso_adelantado=int((g > 0).sum()), adelanto_mediano_de_esas_min=float(np.median(g[g > 0])) if (g > 0).any() else 0.0)


def validacion_cruzada(D_, kw, rep=20, k=5):
    """PSS (POD − POFD) fuera de muestra de la mejor regla de 1+3+24 h, 1+3+6+24 h y 1+6+24 h."""
    pm, imp, wet = arreglos(D_)
    g1, g3, g6, g24 = np.arange(15, 96, 5.), np.arange(20, 181, 10.), np.arange(30, 241, 10.), np.arange(40, 341, 20.)
    def malla(*g): return np.array(np.meshgrid(*g, indexing="ij")).reshape(4, -1).T
    A = malla(g1, g3, [M.INF], g24); B = malla(g1, g3, g6, g24); B = B[(B[:, 2] > B[:, 1]) & (B[:, 2] < np.minimum(B[:, 3], 2 * B[:, 1]))]
    C = malla(g1, [M.INF], g6, g24)
    esc = np.where(wet, kw, 1.0); trig = {}
    for nombre, T in (("1+3+24 h", A), ("1+3+6+24 h", np.r_[A, B]), ("1+6+24 h", C)):
        t = np.zeros((len(T), len(imp)), bool)
        for v in range(4):
            u, inv = np.unique(T[:, v], return_inverse=True); t |= (pm[None, :, v] >= u[:, None] * esc[None, :])[inv]
        trig[nombre] = t.astype(np.float32)
    rng = np.random.default_rng(6); sal = {n: [] for n in trig}; y = imp.astype(np.float32)
    for _ in range(rep):
        gr = np.empty(len(imp), int)
        for c in (True, False):
            ii = rng.permutation(np.flatnonzero(imp == c)); gr[ii] = np.arange(len(ii)) % k
        for n, t in trig.items():
            ps = []
            for g in range(k):
                e = (gr != g).astype(np.float32); s = 1 - e
                pss = t @ (y * e) / (y @ e) - t @ ((1 - y) * e) / ((1 - y) @ e); i = int(np.argmax(pss))
                ps.append(float(t[i] @ (y * s) / (y @ s) - t[i] @ ((1 - y) * s) / ((1 - y) @ s)))
            sal[n].append(np.mean(ps))
    d = np.array(sal["1+3+6+24 h"]) - np.array(sal["1+3+24 h"])
    return dict(PSS_fuera_de_muestra={n: round(float(np.mean(v)), 3) for n, v in sal.items()},
                diferencia_por_anadir_6h=dict(media=round(float(d.mean()), 4), p10=round(float(np.percentile(d, 10)), 4), p90=round(float(np.percentile(d, 90)), 4)))


def analizar():
    raz, _ = idf()
    for isla in ISLAS:
        d = M.dominio(isla); st = estaciones(isla, d); V, kw = VIGENTE[isla]; cat, cat6 = M.leer_catalogo(isla), leer6(isla)
        # tabla del lote de 6 h
        nm = list(st); X = [np.array([st[k][i] for k in nm]) for i in range(3)]; filas = []
        for p in cat6:
            r = np.load(M.CACHE / isla / "corridas" / f"t{p['id']:04d}.npz", allow_pickle=True); pts = list(r["puntos"]); s = r["serie"]
            R = M.ventanas(M.lluvia_puntos(p, *X, s.shape[0]))
            f = dict(id=p["id"], tipo=p["tipo"], D_mm=p["D_mm"], T_anios=p["T_anios"], P5d_mm=p["P5d_mm"], F_mmh=p["F_mmh"])
            for j, k in enumerate(nm): f |= {f"{k}|R{v}h": round(float(R[v][:, j].max()), 1) for v in M.VENTANAS_H}
            for zn, zc in M.ZONAS[isla].items():
                h = s[:, pts.index(zc["punto"])]
                f |= {f"{zn}|hmax": round(float(h.max()), 3), f"{zn}|t_llegada_min": int((np.argmax(h >= M.H_IMPACTO) + 1) * M.DT_B / 60) if (h >= M.H_IMPACTO).any() else None}
            filas.append(f)
        with open(M.EST / "datos" / isla / "resultados_6h.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)
        res = dict(aviso="Modelo propio (tormentas sintéticas y 2D de 30 m), no dato oficial.", umbrales_vigentes={nv: dict(zip(("R1h", "R3h", "R24h"), u)) for nv, u in V.items()},
                   factor_suelo_humedo=kw, criterio="R6h más bajo (múltiplos de 5 mm) que añade ≤ 1 punto de falsas alarmas a los umbrales vigentes de 1, 3 y 24 h",
                   lote_6h=dict(n=len(cat6), duracion_h=DUR, T_anios=T_RANGO, idf_del_nucleo=NUCLEO[isla]), zonas={})
        barr = []
        for zv, zonas in ZONA_VIVA[isla].items():
            rz = {}
            for red_n, red in RED[zv].items():
                D_, D6 = previos(isla, zonas, red, cat, st), previos(isla, zonas, red, cat6, st)
                pm, imp, wet = arreglos(D_); rr = dict(estaciones=red, n=len(D_), inundan=int(imp.sum()), lote_6h_inundan=int(sum(x["imp"] for x in D6)),
                    auc_por_ventana={k: round(M.auc(pm[:, i], imp), 3) for i, k in enumerate(M.CLAVES_R)}, niveles={})
                piso = 0.0
                for nv in NIVELES:
                    th = M.con6(V[nv]); lo, hi = M.rango_util_6h(th); elegido = max(M.elegir_6h(th, pm, imp, wet, kw), piso); piso = elegido
                    rng = np.random.default_rng(66); b = []
                    for _ in range(500):
                        ii = rng.integers(0, len(imp), len(imp)); b.append(M.elegir_6h(th, pm[ii], imp[ii], wet[ii], kw))
                    t6 = M.con6(V[nv], elegido)
                    rr["niveles"][nv] = dict(rango_util=[lo, hi], R6h=elegido, sin_efecto=bool(elegido >= hi), remuestreo_p10_p90=[float(np.percentile(b, 10)), float(np.percentile(b, 90))],
                        con_costo={f"{c * 100:g} puntos": M.elegir_6h(th, pm, imp, wet, kw, c) for c in (0.005, 0.02)},
                        interpolacion_log=round(V[nv][1] * 2 ** (math.log(V[nv][2] / V[nv][1]) / math.log(8)), 1),
                        base500=dict(sin_R6h=medir(D_, th, kw), con_R6h=medir(D_, t6, kw), **ganancia(D_, t6, kw)),
                        lote_6h=dict(sin_R6h=medir(D6, th, kw), con_R6h=medir(D6, t6, kw), **ganancia(D6, t6, kw)))
                    for u in np.arange(math.floor(lo / 5) * 5 + 5, hi + 0.1, 5.0):
                        t_ = M.con6(V[nv], u); m1, m6 = medir(D_, t_, kw), medir(D6, t_, kw)
                        barr.append(dict(zona=zv, red=red_n, nivel=nv, R6h=u, **{f"base500_{k}": v for k, v in m1.items()}, **{f"lote6h_{k}": v for k, v in m6.items()}))
                rr["validacion_cruzada"] = validacion_cruzada(D_, kw); rz[red_n] = rr
            # igual rareza: periodo de retorno de los umbrales vigentes de 3 y 24 h, y lluvia de 6 h con el periodo intermedio
            iso = {}
            for s, w in RED[zv][list(RED[zv])[0]]:
                iso[s] = {}
                for nv in NIVELES:
                    _, u3, u24 = V[nv]; T3, T24 = periodo(s, 3, u3 / w), periodo(s, 24, u24 / w)
                    iso[s][nv] = dict(T_R3h=round(T3, 1), T_R24h=round(T24, 1), R6h=round(w * lamina(s, 6, max(math.sqrt(T3 * T24), 1.01)), 1))
            rz["igual_rareza_por_pluviometro"] = iso
            res["zonas"][zv] = rz
        (M.EST / "datos" / isla / "umbral_6h.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        with open(M.EST / "datos" / isla / "barrido_6h.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(barr[0])); w.writeheader(); w.writerows(barr)
        print(isla, "analizada", flush=True)


# ---------------------------------------------------------------- figura
def figuras():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    (M.EST / "figuras").mkdir(parents=True, exist_ok=True)
    for isla in ISLAS:
        res = json.loads((M.EST / "datos" / isla / "umbral_6h.json").read_text()); B = list(csv.DictReader(open(M.EST / "datos" / isla / "barrido_6h.csv")))
        zs = list(res["zonas"]); fig, axs = plt.subplots(len(zs), 3, figsize=(12.5, 3.5 * len(zs)), squeeze=False)
        for fila, zv in zip(axs, zs):
            for ax, nv in zip(fila, NIVELES):
                r = res["zonas"][zv]["red de hoy"]["niveles"][nv]; f = [b for b in B if b["zona"] == zv and b["nivel"] == nv and b["red"] == "red de hoy"]
                x = [float(b["R6h"]) for b in f]
                for k, col, lab in (("POD", "#2563eb", "inundaciones avisadas a tiempo"), ("POFD", "#dc2626", "tormentas sin inundación que igual avisan")):
                    ax.plot(x, [float(b[f"base500_{k}"]) * 100 for b in f], color=col, lw=2, marker="o", ms=3, label=lab)
                    ax.axhline(r["base500"]["sin_R6h"][k] * 100, color=col, lw=1, ls=":")
                ax.axvline(r["R6h"], color="#111", lw=0.9, ls="--"); ax.set_ylim(0, 105)
                ax.set_title(f"{zv} · «{nv}»: criterio del 1 % → {r['R6h']:.0f} mm" + (" (sin efecto)" if r["sin_efecto"] else ""), fontsize=9); ax.set_xlabel("umbral de lluvia en 6 h (mm)")
            fila[0].set_ylabel("% de las tormentas")
        axs[0][0].legend(fontsize=7.5, frameon=False, loc="center left", bbox_to_anchor=(0, 0.5))
        fig.suptitle({"santa-cruz": "Santa Cruz", "san-cristobal": "San Cristóbal"}[isla] + ": qué añade un umbral de 6 h a la regla vigente (500 tormentas sintéticas, red de hoy)", fontsize=11.5)
        fig.text(0.01, -0.02, "Simulación propia de SOS Galápagos, no es un dato oficial. Punteado: la regla vigente (1, 3 y 24 h) sin la ventana de 6 h. El conjunto tiene muchas tormentas fuertes a propósito: "
                 "los porcentajes no son frecuencias por año.", fontsize=7, color="#555")
        fig.tight_layout(); fig.savefig(M.EST / "figuras" / f"ventana_6h_{isla}.png", dpi=150, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print(__doc__)
    elif a[0] == "correr": correr(int(a[a.index("--procesos") + 1]) if "--procesos" in a else 8)
    elif a[0] == "analizar": analizar()
    elif a[0] == "figuras": figuras()
