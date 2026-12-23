# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Piezas comunes del estudio de pluviómetros (scripts 42–46): rutas, estaciones, periodos válidos, ventanas y episodios.

Horas: TODO en UTC (así viene el ZIP del clima: IERSE UTC−6, INAMHI y GSC UTC−5 ya convertidos). Galápagos = UTC−6.
Cotas de las estaciones: las de estaciones.csv solo se usan para el nombre; para el análisis se leen todas de un mismo
relieve (datos/dem_recortes/santa_cruz_dem.tif), para no mezclar SGIAR con Copernicus.
"""
import json
import pathlib

import numpy as np
import pandas as pd

GEO = pathlib.Path(__file__).resolve().parents[1]
EST = GEO / "estudios/pluviometros"
DATOS, FIG, CACHE = EST / "datos", EST / "figuras", EST / "cache"
ZIP = CACHE / "clima_galapagos_todo.zip"
SERIE = CACHE / "series_5min.pkl"
DEM = GEO / "datos/dem_recortes/santa_cruz_dem.tif"
EPSG = 32715
GRUPO = {"evolucion": "costa sur", "casa_marina": "costa sur", "epmapasc_espol": "costa sur", "pa_weatherlink": "costa sur",
         "M0191": "costa sur", "punta_estrada": "costa sur", "n_glps05": "media sur", "manzanillo_espol": "media sur",
         "miconia": "alta sur", "n_glps09": "alta sur", "n_glps01": "cumbre", "n_glps06": "costa norte"}
CORTO = {"evolucion": "Evolución", "casa_marina": "Casa Marina", "epmapasc_espol": "EPMAPASC", "pa_weatherlink": "Erna",
         "M0191": "INAMHI M0191", "punta_estrada": "Punta Estrada", "n_glps05": "Los Guayabillos", "manzanillo_espol": "El Manzanillo",
         "miconia": "Miconia", "n_glps09": "Santa Rosa", "n_glps01": "Cerro Crocker", "n_glps06": "Militar"}
# Las que calculan la lluvia por diferencia de un acumulado: tras un corte devuelven de golpe todo lo que cayó durante el corte.
ACUMULADAS = {"evolucion", "epmapasc_espol", "manzanillo_espol", "miconia", "pa_weatherlink", "casa_marina"}
# Tramos que NO se usan (UTC, [desde, hasta)). «oficial» = ya está en regla/estaciones_danadas.csv; el resto sale de este estudio.
INVALIDOS = [
    ("n_glps01", "2026-08-08T06:00", None, "deja de registrar: 9-ago a 19-oct suma <10 % de Santa Rosa (hasta el 7-ago medía lo mismo); 3–6-dic vuelve a ratos", False),
    ("n_glps05", "2026-10-11T06:00", "2026-10-29T06:00", "0–1 mm del 11 al 28-oct con Miconia y Santa Rosa en 60–100 mm/día (0 el 23-oct); vuelve a medir el 29-oct", False),
    ("n_glps05", "2026-10-31T06:00", "2026-12-14T06:00", "0 mm y luego lluvias imposibles (hasta 1 985 mm/día)", True),
    ("n_glps06", "2026-04-24T00:00", "2026-05-08T06:00", "pruebas de instalación (12 mm en un registro el 7-may)", False),
    ("M0191", "2026-11-20T00:00", "2026-12-14T06:00", "0 mm el 21-nov con 170–236 mm en las vecinas a <2 km; sin datos hasta el 3-dic y a ratos hasta el 14", False),
    ("pa_weatherlink", "2026-11-22T06:00", "2026-12-01T06:00", "0–8 mm/día del 23 al 26-nov con 42–100 mm en las vecinas a <1 km", False),
    ("punta_estrada", "2026-10-28T00:00", None, "sensor háptico: mide 0,3 veces lo de sus vecinas a <600 m; sirve para ver si llueve, no cuánto", False),
]


def episodios(maximo_1h, seco_h=6, umbral=1.0):
    """Etiqueta de episodio por hora: tramos con lluvia en la red separados por ≥ seco_h horas sin pasar de umbral mm/h."""
    v = maximo_1h.fillna(0).to_numpy() >= umbral
    idx = np.flatnonzero(v)
    lab = np.full(len(v), -1)
    if len(idx) == 0:
        return pd.Series(lab, index=maximo_1h.index)
    corte = np.r_[True, np.diff(idx) > seco_h]
    ini, fin = idx[corte], idx[np.r_[corte[1:], True]]
    for k, (a, b) in enumerate(zip(ini, fin)):
        lab[a:b + 1] = k
    return pd.Series(lab, index=maximo_1h.index)


def estaciones():
    """Estaciones de Santa Cruz con coordenadas UTM y cota del relieve común."""
    import io
    import zipfile
    import rasterio
    from pyproj import Transformer
    e = pd.read_csv(io.BytesIO(zipfile.ZipFile(ZIP).read("estaciones.csv")))
    e = e[(e.isla == "Santa Cruz") & e.estacion.isin(GRUPO)].set_index("estacion")
    x, y = Transformer.from_crs(4326, EPSG, always_xy=True).transform(e.lon.values, e.lat.values)
    e["x"], e["y"] = x, y
    with rasterio.open(DEM) as d:
        z = np.array([v[0] for v in d.sample(list(zip(e.lon, e.lat)))], float)
    e["z"] = np.where(z < -100, np.nan, z)
    e["grupo"], e["corto"] = e.index.map(GRUPO), e.index.map(CORTO)
    return e


def leer_series():
    """(lluvia, cobertura) cada 5 min con los tramos inválidos ya quitados (NaN)."""
    return pd.read_pickle(SERIE)


def ventanas(ll, cob, horas, minimo=0.8, paso=None):
    """Lluvia en ventanas de «horas» h. paso=None: bloques sin solape (UTC); si no, móvil cada «paso» min."""
    n = int(horas * 12)
    r = ll.fillna(0).rolling(n, min_periods=n).sum()
    c = cob.fillna(0).rolling(n, min_periods=n).mean()
    r = r.where(c >= minimo)
    if paso is None:
        t = r.index + pd.Timedelta(minutes=5)
        ok = (t.hour * 60 + t.minute) % int(horas * 60) == 0
        return r[ok].set_axis(t[ok])            # etiqueta = fin de la ventana
    return r[:: paso // 5].set_axis(r.index[:: paso // 5] + pd.Timedelta(minutes=5))


def escribir_json(nombre, obj):
    def lim(o):
        if isinstance(o, dict): return {str(k): lim(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)): return [lim(v) for v in o]
        if isinstance(o, (np.floating, float)): return None if not np.isfinite(o) else round(float(o), 4)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.bool_): return bool(o)
        return o
    DATOS.mkdir(parents=True, exist_ok=True)
    (DATOS / nombre).write_text(json.dumps(lim(obj), ensure_ascii=False, indent=1) + "\n")


def episodios_fuertes(LL, COB):
    """Episodios de la red desde may-2026 en que alguna estación válida mide R1h ≥ 15 mm o R3h ≥ 30 mm («medio» de la regla).
    Devuelve (serie horaria con la etiqueta del episodio, −1 fuera; tabla con inicio, fin y máximos)."""
    h = ventanas(LL, COB, 1)
    ep = episodios(h.max(axis=1))
    R1, R3 = ventanas(LL, COB, 1, paso=10), ventanas(LL, COB, 3, paso=10)
    filas, lab = [], pd.Series(-1, index=ep.index)
    for k in range(ep.max() + 1):
        t = ep.index[ep == k]; s = slice(t[0] - pd.Timedelta(hours=1), t[-1])
        m1, m3 = R1[s].max(), R3[s].max()
        if m1.max() >= 15 or m3.max() >= 30:
            lab[t] = len(filas)
            filas.append(dict(episodio=len(filas), inicio_utc=t[0] - pd.Timedelta(hours=1), fin_utc=t[-1], horas=len(t), estaciones=int((h[s].notna().mean() > .7).sum()),
                              max_R1h=round(m1.max(), 1), donde_R1h=CORTO[m1.idxmax()], max_R3h=round(m3.max(), 1), donde_R3h=CORTO[m3.idxmax()]))
    return lab, pd.DataFrame(filas)
