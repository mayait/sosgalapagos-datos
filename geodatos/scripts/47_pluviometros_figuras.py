# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Figuras del estudio de pluviómetros a partir de las salidas de los scripts 43–46 (no calcula nada nuevo).

Salidas (locales): estudios/pluviometros/figuras/{correlacion_distancia,valor_informacion,error_por_cuenca,eventos,contraste_gar}.png
"""
import json
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pluviometros_comun import DATOS, FIG, estaciones

FIG.mkdir(parents=True, exist_ok=True)
TINTA, GRIS, REJA, AZUL = "#0b0b0b", "#52514e", "#e1e0d9", "#2a78d6"
AZULES = LinearSegmentedColormap.from_list("azules", ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#c3c2b7", "axes.labelcolor": GRIS, "xtick.color": GRIS, "ytick.color": GRIS, "text.color": TINTA,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 11, "axes.titlelocation": "left", "savefig.dpi": 160,
                     "savefig.bbox": "tight"})
HOY = ["evolucion", "casa_marina", "epmapasc_espol", "M0191", "miconia", "n_glps09", "n_glps06"]
E = estaciones()
EI = next(f["geometry"]["coordinates"] for f in json.loads((DATOS.parent / "local/entrada/estaciones_actuales.geojson").read_text())["features"] if f["properties"]["id"] == "en_instalacion")
cuencas = json.load(open(DATOS / "cuencas_interes.geojson"))["features"]


def anillos(g):
    for p in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
        yield np.array(p[0])[:, :2]


# ---- 1. correlación y distancia
pares = pd.read_csv(DATOS / "correlacion_pares.csv")
aj = json.load(open(DATOS / "estructura.json"))["ajustes"]
fig, axs = plt.subplots(1, 3, figsize=(12, 3.9), sharey=True)
d = np.linspace(.05, 20, 200)
for ax, h in zip(axs, (1, 3, 24)):
    a = aj[f"fuerte_{h}h"]
    q = pares[(pares.clase == "fuerte") & (pares.horas == h)]
    ax.axhline(0, color="#c3c2b7", lw=.8); ax.axhline(.5, color=REJA, lw=1)
    ax.vlines(q.dist_km, q.r_lo90, q.r_hi90, color="#86b6ef", lw=1)
    ax.plot(q.dist_km, q.r_raiz, "o", ms=6, color=AZUL, mec="white", mew=1)
    ax.plot(d, (1 - a["nu"]) * np.exp(-(d / a["L_km"]) ** a["s"]), color=TINTA, lw=2)
    lo, hi = a["km_r05_ic90"]
    ax.set_title(f"{h} h: r = 0,5 a {a['km_r05']:.1f} km (IC90 {lo:.1f}–{hi:.1f})".replace(".", ","))
    ax.set(xlabel="Distancia entre estaciones (km)", xlim=(0, 20), ylim=(-.6, 1.02))
axs[0].set_ylabel("Correlación (√ lluvia)")
fig.suptitle("Episodios fuertes: cuánto se parece la lluvia de dos estaciones (línea: ajuste a igual altura; barras: IC90)", x=.01, ha="left", y=1.02)
fig.tight_layout(); fig.savefig(FIG / "correlacion_distancia.png"); plt.close(fig)

# ---- 2. mapa del índice de valor
m = pd.read_csv(DATOS / "valor_informacion_malla_500m.csv")
fig, axs = plt.subplots(1, 2, figsize=(12.5, 7), sharey=True)
for ax, (col, tit) in zip(axs, (("voi_pct", "Red que hoy mide con seguridad"),
                                ("voi_con_guayabillos_y_en_instalacion", "Si además funcionan Los Guayabillos y la estación en instalación"))):
    im = ax.scatter(m.lon, m.lat, c=m[col], s=21, marker="s", cmap=AZULES, vmin=0, vmax=45, linewidths=0)
    top = m[m[col] >= m[col].quantile(.95)]
    for f in cuencas:
        for r in anillos(f["geometry"]):
            ax.plot(r[:, 0], r[:, 1], color=GRIS, lw=.7)
    red = HOY + (["n_glps05"] if "guayab" in col else [])
    ax.plot(E.lon[red], E.lat[red], "o", ms=8, color="#eb6834", mec="white", mew=1.5, label="Pluviómetro que se supone funcionando")
    if "en_instalacion" in col:
        ax.plot(*EI, "o", ms=8, color="#eb6834", mec="white", mew=1.5)
    b = m.loc[m[col].idxmax()]
    ax.plot(b.lon, b.lat, "*", ms=17, color=TINTA, mec="white", mew=1.2, label="Mejor celda (la franja importa más que la celda)")
    ax.set(xlim=(-90.42, -90.23), ylim=(-.77, -.60), xlabel="Longitud", title=tit); ax.set_aspect(1)
    ax.set_xticks([-90.40, -90.35, -90.30, -90.25])
axs[0].set_ylabel("Latitud")
fig.legend(*axs[0].get_legend_handles_labels(), loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(.42, .06))
fig.colorbar(im, ax=axs, shrink=.6, label="Reducción de la varianza de la lluvia media\nde las cuencas, 3 h (%). Índice, no probabilidad")
fig.savefig(FIG / "valor_informacion.png"); plt.close(fig)

# ---- 3. error por cuenca
e = pd.read_csv(DATOS / "error_por_cuenca.csv")
e = e[e.horas == 3]
o = e[e.red == "hoy segura"].sort_values("varianza_sin_explicar_pct").cuenca.tolist()
fig, ax = plt.subplots(figsize=(8.5, 4.6))
for k, (red, col, et) in enumerate((("hoy segura", "#0d366b", "Red de hoy"), ("hoy + Los Guayabillos", "#3987e5", "+ Los Guayabillos"),
                                    ("hoy + Guayabillos + en instalación", "#86b6ef", "+ Los Guayabillos y la que se instala"))):
    q = e[e.red == red].set_index("cuenca").loc[o]
    y = np.arange(len(o)) + (1 - k) * .24
    ax.hlines(y, q.ic90_lo, q.ic90_hi, color=col, lw=2)
    ax.plot(q.varianza_sin_explicar_pct, y, "o^s"[k], ms=8, color=col, mec="white", mew=1.2, label=et)
ax.set_yticks(range(len(o)), o); ax.set_xlim(0, 85); ax.grid(axis="x", color=REJA); ax.set_axisbelow(True)
ax.set(xlabel="Varianza de la lluvia media de la cuenca en 3 h que la red no explica (%), con IC90", title="Lo que hoy no se sabe de la lluvia de cada cuenca")
ax.legend(frameon=False, loc="lower right"); fig.savefig(FIG / "error_por_cuenca.png"); plt.close(fig)

# ---- 4. eventos: hora a la que cada estación cruza cada nivel
v = pd.read_csv(DATOS / "eventos_estaciones.csv")
REF = {"30-oct": [("2026-10-30 21:20", "informe de\ninundación 21:20")], "21-nov": [("2026-11-21 03:00", "agua en Loma\nLinda 03:00"), ("2026-11-21 04:21", "desborde\n04:21")]}
LIM = {"30-oct": ("2026-10-30 13:00", "2026-10-31 03:00"), "21-nov": ("2026-11-21 00:30", "2026-11-21 06:00")}
fig, axs = plt.subplots(1, 2, figsize=(13, 4.8))
for ax, ev in zip(axs, ("30-oct", "21-nov")):
    q = v[(v.evento == ev)].copy()
    q["z"] = q.estacion.map(E.set_index("corto").z); q = q.sort_values("z").reset_index(drop=True)
    for k, (c, col, mk) in enumerate((("hora_medio", "#86b6ef", "o"), ("hora_alto", "#2a78d6", "s"), ("hora_muy alto", "#0d366b", "D"))):
        t = pd.to_datetime("2026-" + q[c].astype(str).str.replace("Nov", "11").str.replace("Oct", "10"), format="%Y-%d-%m %H:%M", errors="coerce")
        ax.plot(t, q.index, mk, ms=8, color=col, mec="white", mew=1.2, label=["Medio", "Alto", "Muy alto"][k], zorder=3)
    for i, r in q.iterrows():
        if pd.isna(r.max_R3h):
            ax.text(.02, i, "sin medida válida", transform=ax.get_yaxis_transform(), va="center", color=GRIS, fontsize=8.5)
    for t, n in REF[ev]:
        ax.axvline(pd.Timestamp(t), color="#c23b22", lw=1.5); ax.text(pd.Timestamp(t), len(q) - .4, n, fontsize=8.5, ha="center", va="bottom")
    ax.set_yticks(q.index, [r.estacion + ("" if pd.isna(r.z) else f" ({r.z:.0f} m)") for r in q.itertuples()]); ax.set_ylim(-.6, len(q) - .4)
    ax.set_xlim(*map(pd.Timestamp, LIM[ev])); ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%H:%M")); ax.grid(axis="y", color=REJA); ax.set_axisbelow(True)
    ax.set_xlabel(f"{ev}, hora de Galápagos")
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(.5, -.13), title="Nivel de lluvia que habría dado cada pluviómetro por sí solo")
fig.tight_layout(); fig.savefig(FIG / "eventos.png"); plt.close(fig)

# ---- 5. contraste con la lluvia simulada (GAR, 2 km)
if (DATOS / "valor_informacion_gar_2km.csv").exists():
    g = pd.read_csv(DATOS / "valor_informacion_gar_2km.csv")
    fig, axs = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, c, t in zip(axs, ("voi_parametrico_pct", "voi_gar_pct"), ("Covarianza medida (pluviómetros, 2026)", "Covarianza simulada (GAR, 5 años, diaria)")):
        im = ax.scatter(g.lon, g.lat, c=g[c].rank(pct=True) * 100, s=150, marker="s", cmap=AZULES, vmin=0, vmax=100, linewidths=0)
        for f in cuencas:
            for r in anillos(f["geometry"]):
                ax.plot(r[:, 0], r[:, 1], color=GRIS, lw=.7)
        b = g.loc[g[c].idxmax()]; ax.plot(b.lon, b.lat, "*", ms=16, color=TINTA, mec="white")
        ax.set(xlim=(-90.46, -90.20), ylim=(-.77, -.56), title=t, xlabel="Longitud"); ax.set_aspect(1)
    axs[0].set_ylabel("Latitud"); fig.colorbar(im, ax=axs, shrink=.7, label="Percentil del índice de valor")
    fig.savefig(FIG / "contraste_gar.png"); plt.close(fig)
print("figuras en", FIG.relative_to(DATOS.parents[2]))
