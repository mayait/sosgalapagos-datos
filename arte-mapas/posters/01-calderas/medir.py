# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Traza el borde de cada caldera o cráter sobre el Copernicus GLO-30 y lo mide.

Desde un centro aproximado se lanzan 360 rayos. El borde es el camino cerrado que
maximiza la altura y penaliza los saltos de radio (programación dinámica). Después se
recentra en el centroide del borde y se repite. Sale `medidas.json` y una hoja de control.

  diámetros    lado mayor y menor del rectángulo mínimo que encierra el borde
  profundidad  mediana de la altura del borde menos el percentil 2 del interior
  cumbre       máximo del modelo en la zona del edificio (ver `cumbre` en SITIOS)
"""
import os
import glob
import json
import math
import sys
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image, ImageDraw
from rasterio.merge import merge
from scipy.ndimage import gaussian_filter, map_coordinates
from skimage.draw import polygon as relleno

AQUI = Path(__file__).parent
DEM = os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/dem/*.tif"
MY, MX = 110574 / 3600, 111320 / 3600      # metros por segundo de arco cerca del ecuador

# nombre: lat, lon aproximadas; radio mínimo y máximo del borde (m); tipo; sector abierto (azimut); radio de cumbre (km)
SITIOS = {
    "Sierra Negra": dict(c=(-.818, -91.130), r=(2600, 5400), tipo="caldera", cumbre=8),
    "Fernandina": dict(c=(-.370, -91.541), r=(1700, 4000), tipo="caldera", cumbre=8),
    "Alcedo": dict(c=(-.426, -91.122), r=(2600, 5000), tipo="caldera", cumbre=8),
    "Darwin": dict(c=(-.192, -91.291), r=(2000, 3500), tipo="caldera", cumbre=8),
    "Wolf": dict(c=(.0175, -91.341), r=(2000, 3800), tipo="caldera", cumbre=8),
    "Cerro Azul": dict(c=(-.9255, -91.390), r=(1100, 2600), filo=.5, tipo="caldera", cumbre=6),
    "Ecuador": dict(c=(-.025, -91.566), r=(1200, 3400), tipo="caldera", abierto=(185, 290), cumbre=6),
    "Marchena": dict(c=(.3249, -90.4729), r=(.86, 1.13), semiejes=(4330, 3200), giro=12, filo=.3, tipo="caldera", cumbre=9),
    "Santiago": dict(c=(-.2778, -90.8406), r=(250, 620), tipo="cráter", cumbre=14),
    "Pinta": dict(c=(.5869, -90.7517), r=(90, 330), filo=.15, tipo="cráter", cumbre=9),
    "Genovesa": dict(c=(.3277, -89.958), r=(200, 390), filo=.3, tipo="cráter", cumbre=5),
    "Santa Cruz": dict(c=(-.6367, -90.2936), r=(150, 330), filo=.2, tipo="cráter", cumbre=16),
    "San Cristóbal": dict(c=(-.8953, -89.4800), r=(110, 300), tipo="cráter", cumbre=12),
    "Pinzón": dict(c=(-.6045, -90.6745), r=(350, 1300), tipo="caldera", cumbre=5),
    "Rábida": dict(c=(-.4125, -90.706), tipo="cumbre", cumbre=3),
    "Floreana": dict(c=(-1.2955, -90.456), r=(80, 500), tipo="cráter", cumbre=12),
    "Cerro Crocker": dict(c=(-.6426, -90.3256), tipo="cumbre", cumbre=2),
}


def mosaico():
    f = AQUI / "datos/dem.npy"
    if not f.exists():
        m, _ = merge([rasterio.open(p) for p in sorted(glob.glob(DEM))])
        f.parent.mkdir(exist_ok=True)
        np.save(f, m[0].astype("f4"))
    return np.load(f, mmap_mode="r")


def recorte(m, lat, lon, lado, n, orden=3, margen=0.0):
    """Cuadro de `lado` metros centrado en lat/lon, remuestreado a n × n px (bicúbico)."""
    medio = lado / 2 * (1 + 2 * margen)
    t = (np.arange(n) + .5) / n * 2 * medio - medio
    # centro de píxel: la tesela empieza media celda antes del grado entero
    r0, c0 = (1 - lat) * 3600, (lon + 92) * 3600
    R, C = r0 + t / MY, c0 + t / MX
    a, b = int(R[0]) - 8, int(R[-1]) + 9
    c, d = int(C[0]) - 8, int(C[-1]) + 9
    z = np.array(m[max(a, 0):b, max(c, 0):d], dtype="f4")
    gr, gc = np.meshgrid(R - max(a, 0), C - max(c, 0), indexing="ij")
    return map_coordinates(z, [gr, gc], order=orden, mode="nearest").astype("f4")


def borde(z, px, rmin, rmax, abierto=None, semiejes=None, giro=0, filo=0, na=360, nr=220, rig=.35):
    n = z.shape[0]
    th = np.radians(np.arange(na) * 360 / na)
    rr = np.linspace(rmin, rmax, nr)[None] * np.ones((na, 1))
    if semiejes:                           # búsqueda alrededor de una elipse (este-oeste, norte-sur)
        a, b = semiejes; g = math.radians(giro)
        rr = rr * (a * b / np.hypot(b * np.sin(th - g), a * np.cos(th - g)))[:, None]
    y = n / 2 - rr * np.cos(th)[:, None] / px
    x = n / 2 + rr * np.sin(th)[:, None] / px
    v = map_coordinates(z, [y - .5, x - .5], order=1, mode="nearest")
    # altura y, donde hay una loma detrás del escarpe (`filo`), más lo escarpado que cae hacia dentro justo en ese punto: el borde es el filo del
    # escarpe, no la loma más alta que pueda quedar detrás
    dentro = np.gradient(v, axis=1) / np.gradient(rr, axis=1)
    v = (v - v.min()) / (np.percentile(v, 99) - v.min() + 1e-6) + filo * np.clip(dentro, 0, .7)
    if abierto:
        g = np.degrees(th)
        v[(g > abierto[0]) & (g < abierto[1])] = 0
    k = 8
    doble = np.concatenate([v, v, v])          # tres vueltas: la del medio ya es cíclica
    A = np.zeros_like(doble); P = np.zeros(doble.shape, int)
    A[0] = doble[0]
    for i in range(1, len(doble)):
        op = np.full((2 * k + 1, nr), -1e9)
        for j, s in enumerate(range(-k, k + 1)):
            a, b = max(0, s), min(nr, nr + s)
            op[j, a:b] = A[i - 1, a - s:b - s] - rig * (s / k) ** 2
        q = op.argmax(0)
        A[i] = op[q, np.arange(nr)] + doble[i]
        P[i] = np.arange(nr) - (q - k)
    j = int(A[-1].argmax()); cam = []
    for i in range(len(doble) - 1, -1, -1):
        cam.append(j); j = P[i, j]
    cam = np.array(cam[::-1])[na:2 * na]
    r = rr[np.arange(na), cam]
    return np.c_[r * np.sin(th), r * np.cos(th)], th       # metros al este y al norte


def feret(p):
    g = np.radians(np.arange(0, 180, 1))
    w = np.array([np.ptp(p @ [math.cos(a), math.sin(a)]) for a in g])
    i = int(np.argmin([w[k] * w[(k + 90) % 180] for k in range(180)]))
    a, b = w[i], w[(i + 90) % 180]
    return max(a, b), min(a, b)


def medir():
    m = mosaico()
    res, hojas = {}, []
    for nom, s in SITIOS.items():
        lat, lon = s["c"]
        km = s["cumbre"] * 1000
        a, b = int(km / MY), int(km / MX)
        i, j = round((1 - lat) * 3600), round((lon + 92) * 3600)
        cumbre = float(m[max(i - a, 0):i + a, max(j - b, 0):j + b].max())     # sin interpolar
        if s["tipo"] == "cumbre":          # cono sin cráter visible a 30 m: solo la altura
            res[nom] = dict(lat=lat, lon=lon, tipo="cumbre", cumbre=cumbre)
            print(nom, round(cumbre)); continue
        lado = s["r"][1] * max(s.get("semiejes", (1,))) * 2.6
        n = 700; px = lado / n
        for _ in range(4):
            z = recorte(m, lat, lon, lado, n)
            zs = gaussian_filter(z, 22 / px)
            p, th = borde(zs, px, *s["r"], **{k: s[k] for k in ("abierto", "semiejes", "giro", "filo") if k in s})
            if s.get("abierto") or s.get("semiejes"):
                break
            cx, cy = (p.max(0) + p.min(0)) / 2
            lat += cy / MY / 3600; lon += cx / MX / 3600
        z = recorte(m, lat, lon, lado, n); zs = gaussian_filter(z, 22 / px)
        p, th = borde(zs, px, *s["r"], **{k: s[k] for k in ("abierto", "semiejes", "giro", "filo") if k in s})
        X, Y = n / 2 + p[:, 0] / px, n / 2 - p[:, 1] / px
        zb = map_coordinates(zs, [Y - .5, X - .5], order=1)
        g = np.degrees(th); ok = np.ones(len(g), bool)
        if s.get("abierto"):
            ok = ~((g > s["abierto"][0]) & (g < s["abierto"][1]))
        rr, cc = relleno(Y, X, z.shape)
        dentro = z[rr, cc]; dentro = dentro[dentro > 1]
        fondo = float(np.percentile(dentro, 2))
        ma, me = feret(p[ok])
        res[nom] = dict(lat=lat, lon=lon, tipo=s["tipo"], cumbre=cumbre, mayor=ma, menor=me,
                        borde=float(np.median(zb[ok])), borde_max=float(zb[ok].max()), borde_min=float(zb[ok].min()),
                        fondo=fondo, profundidad=float(np.median(zb[ok])) - fondo,
                        abierto=s.get("abierto"), poligono=p.round(1).tolist())
        q = res[nom]
        print(f"{nom:14s} {lat:.4f} {lon:.4f} cumbre {q['cumbre']:.0f}  {ma/1000:.2f}×{me/1000:.2f} km  borde {q['borde_min']:.0f}/{q['borde']:.0f}/{q['borde_max']:.0f} fondo {fondo:.0f} prof {q['profundidad']:.0f}")
        gy, gx = np.gradient(zs * 1.5 / px)
        h = np.clip((1 + .8 * (gx - -0) * 1 + .8 * gy) / np.sqrt(1 + gx**2 + gy**2) / 2, 0, 1)
        im = Image.fromarray((h * 255).astype("u1")).convert("RGB").resize((480, 480)); d = ImageDraw.Draw(im)
        e = 480 / n
        d.line([(x * e, y * e) for x, y in zip(X, Y)] + [(X[0] * e, Y[0] * e)], fill="red", width=2)
        d.text((6, 6), f"{nom} {ma/1000:.2f}x{me/1000:.2f} {q['profundidad']:.0f} m", fill="yellow")
        hojas.append(im)
    H = Image.new("RGB", (5 * 490, 4 * 490), "white")
    for i, im in enumerate(hojas):
        H.paste(im, (i % 5 * 490, i // 5 * 490))
    (AQUI / "salida").mkdir(exist_ok=True); H.save(AQUI / "salida/control-bordes.png")
    (AQUI / "medidas.json").write_text(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    medir()
