# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (3/5): qué se midió, qué faltó y cuánta anticipación dio cada estación el 30-oct y el 21-nov-2026.

- Anticipación = hora de referencia del impacto − primera hora en que la estación SOLA pasa el umbral (R1h/R3h). No es el tiempo
  de concentración de la cuenca (1,4–6,2 h, central 3,5 h), que se da aparte.
- El 21-nov las horas de referencia salen de los reportes de campo (sin verificar); el 30-oct no hay hora observada: solo el informe
  y los modelos. Por eso cada anticipación se da frente a varias referencias.
- Cabecera frente a costa: en todos los episodios fuertes, quién pasa antes R1h ≥ 15 mm.
- Con las 500 tormentas sintéticas (scripts 32): cuánto avisaría un pluviómetro solo en cada punto de una malla. Los radios de esas
  tormentas son supuestos: se contrastan aquí con la correlación medida.
Uso: .venv/bin/python -I scripts/44_pluviometros_eventos.py
"""
import importlib.util
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

E = P.estaciones(); LL, COB = P.leer_series()
G = lambda s: pd.Timestamp(s, tz="Etc/GMT+6").tz_convert("UTC")        # hora de Galápagos → UTC
loc = lambda t: (t - pd.Timedelta(hours=6)).strftime("%d-%b %H:%M")
EV = {
    "30-oct": dict(v=(G("2026-10-30 06:00"), G("2026-10-31 06:00")), ref={
        "vaso de La Cascada lleno (modelo, 16:26–17:32)": G("2026-10-30 17:00"), "agua en el centro del barrio (modelo 2D, 20:37–20:55)": G("2026-10-30 20:45"),
        "desbordamiento (informe, 21:20)": G("2026-10-30 21:20")}),
    "21-nov": dict(v=(G("2026-11-20 12:00"), G("2026-11-21 09:00")), ref={
        "encañada de El Bosque crecida (un reporte, 01:00)": G("2026-11-21 01:00"), "agua subiendo en la escuela Loma Linda (03:00)": G("2026-11-21 03:00"),
        "encañada de El Bosque llena (03:28)": G("2026-11-21 03:28"), "desborde en Bellavista (04:19)": G("2026-11-21 04:19"), "La Cascada se desborda (04:21)": G("2026-11-21 04:21")})}
UMB = {"medio": (15, 30), "alto": (30, 60), "muy alto": (45, 90)}
HUM = {"30-oct": 1.0, "21-nov": 0.8}      # la regla en vivo rebaja los umbrales un 20 % con suelo húmedo (P5d > 53 mm): 21-nov
sal, filas = {}, []
R1, R3 = P.ventanas(LL, COB, 1, paso=5), P.ventanas(LL, COB, 3, paso=5)
R24, R72 = P.ventanas(LL, COB, 24, paso=5, minimo=.6), P.ventanas(LL, COB, 72, paso=5, minimo=.6)
for ev, d in EV.items():
    a, b = d["v"]; cob = COB[a:b].mean()
    for e in LL:
        if cob[e] < .3: 
            filas.append(dict(evento=ev, estacion=P.CORTO[e], grupo=P.GRUPO[e], cobertura_pct=round(100 * cob[e]))); continue
        f = dict(evento=ev, estacion=P.CORTO[e], grupo=P.GRUPO[e], cobertura_pct=round(100 * cob[e]), max_R1h=round(R1[e][a:b].max(), 1), hora_max_R1h=loc(R1[e][a:b].idxmax()),
                 max_R3h=round(R3[e][a:b].max(), 1), hora_max_R3h=loc(R3[e][a:b].idxmax()))
        for n, (u1, u3) in UMB.items():
            u1, u3 = u1 * HUM[ev], u3 * HUM[ev]; m = (R1[e][a:b] >= u1) | (R3[e][a:b] >= u3); t = m.idxmax() if m.any() else None
            f[f"hora_{n}"] = loc(t) if t is not None else ""
            for r, tr in d["ref"].items(): f[f"{n}: h antes de {r}"] = round((tr - t).total_seconds() / 3600, 1) if t is not None else None
        filas.append(f)
T = pd.DataFrame(filas); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40)
largo = T.melt(id_vars=["evento", "estacion", "grupo"], value_vars=[c for c in T if ": h antes" in c], value_name="horas_antes").dropna()
largo[["nivel", "referencia"]] = largo.variable.str.split(": h antes de ", expand=True); largo.drop(columns="variable").to_csv(P.DATOS / "anticipacion_eventos.csv", index=False)
T[[c for c in T if ": h antes" not in c]].to_csv(P.DATOS / "eventos_estaciones.csv", index=False)
for ev in EV: print(T[T.evento == ev][[c for c in T if ": h antes" not in c]].drop(columns="evento").to_string(), "\n")
print(largo.pivot_table(index=["evento", "nivel", "estacion"], columns="referencia", values="horas_antes").to_string())

# ---- quién ve antes la lluvia fuerte: alta (Miconia o Santa Rosa) o costa sur
lab, tab = P.episodios_fuertes(LL["2026-08-21":], COB["2026-08-21":]); dif = []
ALTA, COSTA = ["miconia", "n_glps09"], ["evolucion", "casa_marina", "epmapasc_espol", "M0191", "pa_weatherlink"]
for _, q in tab.iterrows():
    s = slice(q.inicio_utc, q.fin_utc); t = {}
    for g, es in (("alta", ALTA), ("costa", COSTA)):
        m = (R1[es][s] >= 15).any(axis=1); t[g] = m.idxmax() if m.any() else None
    dif.append(dict(inicio_utc=q.inicio_utc, alta=t["alta"], costa=t["costa"], h_costa_menos_alta=(t["costa"] - t["alta"]).total_seconds() / 3600 if t["alta"] is not None and t["costa"] is not None else np.nan))
dif = pd.DataFrame(dif); dif.loc[dif.h_costa_menos_alta.abs() > 6, "h_costa_menos_alta"] = np.nan   # a más de 6 h no es el mismo aguacero
print(dif)
des = []                                # desfase que maximiza la correlación entre Miconia y Evolución (lluvia en 30 min), por episodio
for _, q in tab.iterrows():
    w = LL[["miconia", "evolucion"]][q.inicio_utc - pd.Timedelta(hours=2):q.fin_utc + pd.Timedelta(hours=2)].fillna(0).rolling(6).sum().dropna()
    if (w.sum() / 6).min() < 10: continue
    c = {k: w.miconia.corr(w.evolucion.shift(-k)) for k in range(-48, 49, 2)}; k = max(c, key=c.get); des.append((round(k * 5 / 60, 2), round(c[k], 2)))
sal["desfase_miconia_evolucion_h_y_r"] = des; print("desfase (h; + = la costa después), r:", des)
x = dif.h_costa_menos_alta.dropna().to_numpy(); rng = np.random.default_rng(1); bo = np.median(rng.choice(x, (4000, len(x))), 1)
sal["alta_vs_costa"] = dict(episodios=len(dif), ambas=len(x), solo_alta=int((dif.alta.notna() & dif.costa.isna()).sum()), solo_costa=int((dif.alta.isna() & dif.costa.notna()).sum()), ninguna=int((dif.alta.isna() & dif.costa.isna()).sum()),
                             alta_antes=int((x > 0).sum()), costa_antes=int((x < 0).sum()), mediana_h=float(np.median(x)), mediana_ic90=np.percentile(bo, [5, 95]).tolist(), detalle_h=np.round(x, 1).tolist())
print(sal["alta_vs_costa"])

# ---- tormentas sintéticas: aviso de UN pluviómetro en cada punto de una malla de 1 km
spec = importlib.util.spec_from_file_location("m32", P.GEO / "scripts/32_tormentas_sinteticas.py"); m32 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m32)
SD = P.GEO / "estudios/tormentas/datos/santa-cruz"; cat = pd.read_csv(SD / "catalogo_tormentas.csv"); res = pd.read_csv(SD / "resultados_tormentas.csv").set_index("id")
import rasterio
from pyproj import Transformer
gx, gy = np.meshgrid(np.arange(786000, 806001, 1000.), np.arange(9916000, 9932001, 1000.)); gx, gy = gx.ravel(), gy.ravel()
lo, la = Transformer.from_crs(P.EPSG, 4326, always_xy=True).transform(gx, gy)
with rasterio.open(P.DEM) as r: gz = np.array([v[0] for v in r.sample(list(zip(lo, la)))], float)
k = gz > 0; gx, gy, gz, lo, la = gx[k], gy[k], gz[k], lo[k], la[k]
est = E[E.z.notna()]; X = np.r_[gx, est.x]; Y = np.r_[gy, est.y]; Z = np.r_[gz, est.z]; ng = len(gx)
zonas = ["La Cascada", "Tomás de Berlanga", "Bellavista"]; t_alto = np.full((len(cat), len(X)), np.inf); r3 = np.zeros((len(cat), len(X)))
for i, p in enumerate(cat.to_dict("records")):
    p = {a: b for a, b in p.items() if b == b}; nb = int(round(p["dur_h"] * 12)) + 36
    L = m32.lluvia_puntos(p, X, Y, Z, nb); c = np.vstack([np.zeros(len(X)), L.cumsum(0)])
    f = lambda n: c[1:] - c[np.maximum(np.arange(1, nb + 1) - n, 0)]
    a1, a3 = f(12), f(36); r3[i] = a3.max(0); m = (a1 >= 30) | (a3 >= 60)
    t_alto[i] = np.where(m.any(0), (m.argmax(0) + 1) * 5, np.inf)
out = []; sin_ = {}
for zn in zonas:
    ti = res.loc[cat.id, f"{zn}|t_llegada_min"].to_numpy(float); hm = res.loc[cat.id, f"{zn}|hmax"].to_numpy(float); inu = (hm >= .3) & np.isfinite(ti)
    av = ti[inu, None] - t_alto[inu]; pod = (av >= 15).mean(0); med = np.nanmedian(np.where(av > -1e6, av, np.nan), 0); pofd = np.isfinite(t_alto[~inu]).mean(0)
    out.append(pd.DataFrame(dict(zona=zn, lon=np.r_[lo, est.lon].round(4), lat=np.r_[la, est.lat].round(4), z_m=Z.round(), estacion=[""] * ng + est.corto.tolist(), detecta_a_tiempo=pod.round(3), falsa=pofd.round(3), aviso_mediano_min=med.round())))
    q = out[-1]; s = q.assign(j=q.detecta_a_tiempo - q.falsa); b = s[s.estacion == ""].sort_values("j").iloc[-1]
    sin_[zn] = dict(tormentas_que_inundan=int(inu.sum()), mejor_celda=dict(lon=b.lon, lat=b.lat, z=b.z_m, detecta=b.detecta_a_tiempo, falsa=b.falsa, aviso_min=b.aviso_mediano_min))
    print(zn, sin_[zn]); print(s[s.estacion != ""][["estacion", "detecta_a_tiempo", "falsa", "aviso_mediano_min"]].to_string())
pd.concat(out).to_csv(P.DATOS / "tormentas_aviso_por_sitio.csv", index=False)
# ¿las tormentas sintéticas tienen la extensión espacial de las medidas? correlación de √R3h entre estaciones, en las que marcan ≥ 30 mm en alguna
q = np.sqrt(r3[r3[:, ng:].max(1) >= 30][:, ng:]); c = np.corrcoef(q.T); n = list(est.index); par = []
for a, b in (("miconia", "n_glps09"), ("miconia", "n_glps05"), ("n_glps05", "evolucion"), ("miconia", "evolucion"), ("n_glps09", "evolucion")): par.append((P.CORTO[a], P.CORTO[b], round(float(c[n.index(a), n.index(b)]), 2)))
sal["tormentas_sinteticas"] = dict(zonas=sin_, correlacion_R3h=par); print(par)
labT, tabT = P.episodios_fuertes(LL["2026-05-01":], COB["2026-05-01":]); mx = pd.DataFrame([R3[q.inicio_utc:q.fin_utc].max() for _, q in tabT.iterrows()]); obs = []
for a, b, *_ in [("miconia", "n_glps09"), ("miconia", "evolucion"), ("n_glps09", "evolucion")]:
    v = np.sqrt(mx[[a, b]].dropna()); obs.append((P.CORTO[a], P.CORTO[b], len(v), round(float(v.corr().iloc[0, 1]), 2)))
sal["tormentas_sinteticas"]["correlacion_medida_max_R3h_por_episodio"] = obs; print("medida, máx. R3h por episodio:", obs)
P.escribir_json("eventos.json", sal)
