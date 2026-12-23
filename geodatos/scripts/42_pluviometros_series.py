# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (1/5): control de calidad de la lluvia de Santa Cruz y series de 5 min comparables.

- Lee el ZIP público del clima (cache/, --descargar lo baja; no se versiona).
- Reparte cada registro en su intervalo; un hueco de más de 12 min queda SIN COBERTURA, nunca en cero.
- Estaciones de acumulado (Ambient, WeatherLink, Weather Underground): el primer registro tras un corte trae toda la lluvia
  del corte. Si duró ≤ 30 min se reparte en él; si no, se quita (se anota en volcados_tras_corte.csv), porque su hora es falsa.
- Filas :30 del INAMHI: totales de 1 h; se reparten en la hora.
- Quita los tramos inválidos de pluviometros_comun.INVALIDOS.
Salidas versionadas: solo estadísticas (calidad_estaciones.csv, periodos_invalidos.csv, volcados_tras_corte.csv). Las series no se
versionan: las licencias de las fuentes no lo permiten.
Uso (desde geodatos/): .venv/bin/python -I scripts/42_pluviometros_series.py [--descargar]
"""
import io
import pathlib
import sys
import urllib.request
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

URL = "https://sosgalapagos.org/clima/datos/descargas/clima_galapagos_todo.zip"
HUECO = 12          # min

if "--descargar" in sys.argv:
    P.CACHE.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(URL, P.ZIP)
P.DATOS.mkdir(parents=True, exist_ok=True)

z = zipfile.ZipFile(P.ZIP)
partes = []
for n in sorted(z.namelist()):
    if n.startswith("mediciones/"):
        d = pd.read_csv(io.BytesIO(z.read(n)))
        partes.append(d[(d.variable == "lluvia_mm") & d.estacion.isin(P.GRUPO)])
d = pd.concat(partes)
d["horaria"] = d.ts_utc.str.endswith(":30Z") & (d.estacion == "M0191")
d["t"] = pd.to_datetime(d.ts_utc, utc=True)
t0 = d.t.min().floor("D"); t1 = d.t.max().ceil("D")
idx = pd.date_range(t0, t1, freq="5min", inclusive="left")
nmin = len(idx) * 5
LL, COB, volcados, calidad = {}, {}, [], []
for e, g in d.groupby("estacion"):
    r = np.zeros(nmin); c = np.zeros(nmin, bool)
    h = g[g.horaria]; g = g[~g.horaria].sort_values("t").drop_duplicates("t")
    for t, v in zip(h.t, h.valor):
        k = int((t.floor("h") - t0).total_seconds() // 60); r[k:k + 60] += v / 60; c[k:k + 60] = True
    m = ((g.t - t0).dt.total_seconds() / 60).to_numpy(); v = g.valor.to_numpy()
    prev = np.r_[m[0] - 5, m[:-1]] if len(m) else m
    for a, b, x in zip(prev, m, v):
        tras_hueco = b - a > HUECO
        if tras_hueco:
            if e in P.ACUMULADAS and b - a <= 30:
                pass                                   # corte corto: la lluvia se reparte en el corte (error de hora < 30 min)
            elif e in P.ACUMULADAS:
                if x >= 1:
                    volcados.append(dict(estacion=e, fin_utc=t0 + pd.Timedelta(minutes=b), hueco_min=round(b - a), lluvia_mm=round(x, 1)))
                continue
            else:
                a = b - 5
        i, j = max(int(round(a)), 0), max(int(round(b)), 1)
        if j <= i: i = j - 1
        r[i:j] += x / (j - i); c[i:j] = True
    s = pd.Series(r.reshape(-1, 5).sum(1), index=idx); k = pd.Series(c.reshape(-1, 5).mean(1), index=idx)
    crudo = s.sum(); act = slice(int(np.flatnonzero(c)[0] // 5), int(np.flatnonzero(c)[-1] // 5) + 1)
    kk = k.iloc[act]; hl = (kk.index - pd.Timedelta(hours=6)).hour
    noche = kk[(hl >= 0) & (hl < 6)].mean(); dia = kk[(hl >= 6)].mean()
    for est, a, b, _, _ in P.INVALIDOS:
        if est == e:
            w = (idx >= pd.Timestamp(a, tz="UTC")) & (idx < (pd.Timestamp(b, tz="UTC") if b else t1 + pd.Timedelta(days=1)))
            k[w] = 0
    s = s.where(k > 0)
    LL[e], COB[e] = s, k
    calidad.append(dict(estacion=e, nombre=P.CORTO[e], grupo=P.GRUPO[e], desde=str(kk.index[0])[:10], hasta=str(kk.index[-1])[:10],
                        cobertura_pct=round(100 * kk.mean(), 1), cobertura_madrugada_pct=round(100 * noche, 1), cobertura_resto_pct=round(100 * dia, 1),
                        horas_validas=round(k.sum() / 12), lluvia_valida_mm=round(s.sum(), 1), lluvia_descartada_mm=round(crudo - s.sum(), 1)))
LL, COB = pd.DataFrame(LL), pd.DataFrame(COB)
pd.to_pickle((LL, COB), P.SERIE)
pd.DataFrame(calidad).to_csv(P.DATOS / "calidad_estaciones.csv", index=False)
v = pd.DataFrame(volcados); v["fin_utc"] = v.fin_utc.dt.strftime("%Y-%m-%dT%H:%MZ"); v.to_csv(P.DATOS / "volcados_tras_corte.csv", index=False)
pd.DataFrame(P.INVALIDOS, columns=["estacion", "desde_utc", "hasta_utc", "motivo", "en_lista_oficial"]).to_csv(P.DATOS / "periodos_invalidos.csv", index=False)

# razones entre vecinas (horas en que las dos miden), por si aparece otra avería
par = []
R = P.ventanas(LL["2026-04-23":], COB["2026-04-23":], 24)
for a, b in [("n_glps01", "n_glps09"), ("n_glps05", "n_glps09"), ("n_glps09", "miconia"), ("casa_marina", "evolucion"), ("epmapasc_espol", "evolucion"),
             ("M0191", "evolucion"), ("pa_weatherlink", "evolucion")]:
    q = R[[a, b]].dropna(); par.append(dict(estacion=a, vecina=b, dias=len(q), razon_total=round(q[a].sum() / q[b].sum(), 2), r_spearman=round(q.corr("spearman").iloc[0, 1], 2)))
pd.DataFrame(par).to_csv(P.DATOS / "razones_vecinas.csv", index=False)
print(pd.DataFrame(calidad).to_string()); print(pd.DataFrame(par)); print(v.to_string())
print(P.estaciones()[["corto", "lat", "lon", "altitud_m", "z", "x", "y"]])
