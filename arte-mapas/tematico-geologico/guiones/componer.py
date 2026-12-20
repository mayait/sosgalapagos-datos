# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE del repositorio): puede reutilizarse dando crédito.
"""Compone la lámina: tintas planas de cobertura × pasada de luz de Blender, líneas de contacto,
veriles finos (GMRT), marco graduado, título grabado, leyenda en resalte, volcanes (GVP)
y perfil topográfico real al pie (Copernicus en tierra, GMRT en el mar).

Uso:  python -I guiones/componer.py <encuadre> <paleta> <luz.png> <salida.png> [--exag-perfil 10] [--lado 2000]
"""
import argparse
import json
import math
import pathlib
import sys

import numpy as np
import rasterio
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from rasterio.enums import Resampling
from rasterio.merge import merge
from scipy import ndimage as ndi

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import (CLASES, COPERNICUS, DATOS, ENCUADRES, GMRT, NOMBRES_GVP, PALETAS, PERFIL,  # noqa: E402
                   PERFIL_NOMBRES, SALIDA)

FUENTES = "/System/Library/Fonts/Supplemental/"
UMBRAL_MATORRAL = 300  # m: el matorral se parte en bajo/alto por la cota (interpretación declarada)


def fuente(nombre, tam, i=0):
    return ImageFont.truetype(FUENTES + nombre, int(tam), index=i)


def mezclar(c1, c2, t):
    return tuple(int(round(a * (1 - t) + b * t)) for a, b in zip(c1, c2))


def texto_espaciado(dr, xy, txt, f, fill, track=0.0, anchor="l", stroke=0, stroke_fill=None):
    """Texto con espaciado entre letras; anchor l/c/r respecto a x."""
    anchos = [dr.textlength(ch, font=f) for ch in txt]
    total = sum(anchos) + track * f.size * (len(txt) - 1)
    x, y = xy
    if anchor == "c":
        x -= total / 2
    elif anchor == "r":
        x -= total
    for ch, w in zip(txt, anchos):
        dr.text((x, y), ch, font=f, fill=fill, anchor="ls", stroke_width=stroke, stroke_fill=stroke_fill)
        x += w + track * f.size
    return total


# ───────────────────────── datos auxiliares ─────────────────────────
def gmrt_mosaico(lim, paso):
    o, s, e, n = lim
    fs = []
    for lo in range(math.floor(o), math.ceil(e)):
        for la in range(math.floor(s), math.ceil(n)):
            f = GMRT / f"gmrt_{lo}_{la}.tif"
            if f.exists():
                fs.append(rasterio.open(f))
    a, t = merge(fs, bounds=lim, res=(paso, paso), resampling=Resampling.bilinear)
    for f in fs:
        f.close()
    z = a[0].astype(np.float32)
    malo = ~np.isfinite(z)
    if malo.any():
        idx = ndi.distance_transform_edt(malo, return_distances=False, return_indices=True)
        z = z[tuple(idx)]
    return z


def volcanes(lim):
    o, s, e, n = lim
    d = json.load(open(DATOS / "gvp" / "holoceno.json"))
    out = []
    for f in d["features"]:
        lon, lat = f["geometry"]["coordinates"]
        if o < lon < e and s < lat < n:
            p = f["properties"]
            nom = NOMBRES_GVP.get(p["Volcano_Name"], p["Volcano_Name"])
            a = p["Last_Eruption_Year"]
            out.append((lon, lat, nom, None if a is None else (f"c. {a}" if a < 1500 else str(a))))
    return out


# ───────────────────────── mapa ─────────────────────────
def tintas(cls, dem, pal):
    rgb = np.zeros(cls.shape + (3,), np.float32)
    rgb[:] = pal["mar"]
    for cod, k, _ in CLASES:
        rgb[cls == cod] = pal[k]
    alto = (cls == 20) & (dem >= UMBRAL_MATORRAL)
    rgb[alto] = pal.get("matorral_alto", mezclar(pal["matorral"], pal["pastizal"], 0.45))
    return rgb, alto


def contactos(cls_ext):
    """Bordes entre unidades (incluida la costa) de 1 px."""
    c = cls_ext.astype(np.int16)
    b = np.zeros(c.shape, bool)
    b[:, 1:] |= c[:, 1:] != c[:, :-1]
    b[1:, :] |= c[1:, :] != c[:-1, :]
    return b


def mapa(nombre, pal, luz_png):
    d = np.load(SALIDA / nombre / "rejilla.npz")
    cls, dem, tierra, lim, paso = d["cls"], d["dem"], d["tierra"], tuple(d["lim"]), float(d["paso"])
    rgb, alto = tintas(cls, dem, pal)
    # unidades con el matorral partido, para las líneas de contacto
    u = cls.astype(np.int16) + alto * 100
    linea = contactos(u)
    costa = contactos(tierra.astype(np.int16))
    lin = ndi.gaussian_filter(linea.astype(np.float32), 0.6) * 1.6
    cos_ = ndi.gaussian_filter(ndi.binary_dilation(costa, iterations=1).astype(np.float32), 0.7) * 1.2
    a_lin = np.clip(lin * 0.55, 0, 0.6)[..., None]
    rgb = rgb * (1 - a_lin) + np.array(pal["linea"], np.float32) * a_lin

    # veriles finos (GMRT): 200, 1000, 2000 y 3000 m, solo en el mar
    try:
        z = gmrt_mosaico(lim, paso)[: cls.shape[0], : cls.shape[1]]
        zs = ndi.gaussian_filter(z, 3)
        ver = np.zeros(cls.shape, np.float32)
        for nivel, peso in ((-200, 0.35), (-1000, 0.45), (-2000, 0.45), (-3000, 0.45)):
            m = zs < nivel
            b = contactos(m.astype(np.int16))
            ver = np.maximum(ver, ndi.gaussian_filter(b.astype(np.float32), 0.6) * 1.5 * peso)
        ver[tierra] = 0
        ver[ndi.binary_dilation(tierra, iterations=4)] = 0
        a_v = np.clip(ver, 0, 0.5)[..., None]
        rgb = rgb * (1 - a_v) + np.array(mezclar(pal["agua"], pal["tinta"], 0.3), np.float32) * a_v
    except Exception as ex:  # sin GMRT: sin veriles
        print("sin veriles:", ex)

    a_c = np.clip(cos_ * 0.8, 0, 0.85)[..., None]
    rgb = rgb * (1 - a_c) + np.array(pal["tinta"], np.float32) * a_c

    # luz de Blender: 1 = papel plano
    luz = np.array(Image.open(luz_png)).astype(np.float32) / 65535
    luz = luz[: cls.shape[0], : cls.shape[1]]
    ref = np.median(luz[~ndi.binary_dilation(tierra, iterations=60)])
    s = (luz / ref) ** 1.7
    sombra = np.clip(s, 0, 1)[..., None]
    brillo = np.clip(s - 1, 0, 0.8)[..., None]
    # sombras algo cálidas (no grises): se mezcla hacia el color de sombra de la paleta
    col_s = np.array(pal["sombra"], np.float32)
    rgb = rgb * (0.35 + 0.65 * sombra) * (0.55 + 0.45 * sombra) + col_s * (1 - sombra) * 0.18
    rgb = rgb + (255 - rgb) * brillo * 0.75
    return np.clip(rgb, 0, 255).astype(np.uint8), cls, dem, lim, paso, alto


# ───────────────────────── perfil ─────────────────────────
def perfil_datos(n=1400):
    pts = np.array(PERFIL)
    seg = np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1]))
    acum = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, acum[-1], n)
    lon = np.interp(t, acum, pts[:, 0])
    lat = np.interp(t, acum, pts[:, 1])
    km = t * 111.32
    lim = (pts[:, 0].min() - 0.05, pts[:, 1].min() - 0.05, pts[:, 0].max() + 0.05, pts[:, 1].max() + 0.05)

    def muestrear(archivos, metodo):
        fs = [rasterio.open(f) for f in archivos]
        a, tr = merge(fs, bounds=lim, res=(0.0005, 0.0005), resampling=metodo)
        for f in fs:
            f.close()
        col = ((lon - tr.c) / tr.a).astype(int)
        fil = ((lat - tr.f) / tr.e).astype(int)
        return a[0][np.clip(fil, 0, a.shape[1] - 1), np.clip(col, 0, a.shape[2] - 1)]

    cop = muestrear(sorted(COPERNICUS.glob("Copernicus_DSM_COG_10_*_DEM.tif")), Resampling.average)
    gm = muestrear([GMRT / f"gmrt_{lo}_{la}.tif" for lo in range(-92, -88) for la in (-1,)], Resampling.bilinear)
    wc = muestrear(sorted((DATOS / "wc").glob("*.tif")), Resampling.mode)
    tierra = (cop > 0.5) | ((wc != 80) & (wc != 0))
    gm = np.where(np.isfinite(gm), gm, np.nanmin(gm))
    z = np.where(tierra, np.maximum(cop, 1), ndi.gaussian_filter1d(np.minimum(gm, -1), 2))
    return km, z, wc, tierra, lon, lat


def dibujar_perfil(lam, caja, pal, exag, escala_txt):
    """caja = (x0, y0, x1, y1) en la lámina."""
    km, z, wc, tierra, lon, lat = perfil_datos()
    X0, Y0, X1, Y1 = caja
    hoja = Image.new("RGB", (X1 - X0, Y1 - Y0 + 2), pal["papel"])
    x0, y0, x1, y1 = 0, 2, X1 - X0, Y1 - Y0
    dr = ImageDraw.Draw(hoja)
    ancho_px = x1 - x0
    km_px = km[-1] / ancho_px
    m_px = km_px * 1000 / exag            # metros por píxel en vertical
    zmax, zmin = 1800, -3400
    alto_px = (zmax - zmin) / m_px
    yc = y0 + (y1 - y0 - alto_px) / 2 + zmax / m_px   # línea del nivel del mar
    X = x0 + km / km_px
    Y = yc - z / m_px
    fondo = y1
    # mar
    mar_col = mezclar(pal["papel"], pal["agua"], 0.35)
    dr.rectangle([x0, yc, x1, fondo], fill=mar_col)
    for yy in np.arange(yc + 6, fondo, 7):
        dr.line([x0, yy, x1, yy], fill=mezclar(mar_col, pal["agua"], 0.35), width=1)
    # cuerpo (roca, relleno neutro: no se inventan capas)
    poly = [(x0, fondo)] + list(zip(X, Y)) + [(x1, fondo)]
    roca = mezclar(pal["papel"], pal["sombra"], 0.55)
    dr.polygon(poly, fill=roca)
    for k in range(-40, 80):   # trama diagonal fina
        xa = x0 + k * 24
        dr.line([xa, fondo, xa + (fondo - yc + 400), fondo - (fondo - yc + 400)], fill=mezclar(roca, pal["tinta"], 0.12), width=1)
    # recorta la trama por arriba de la superficie: repinta el cielo
    cielo = [(x0, y0 - 2)] + list(zip(X, np.minimum(Y, fondo))) + [(x1, y0 - 2)]
    dr.polygon(cielo, fill=pal["papel"])
    # mar sobre la trama (zonas con agua encima)
    for i in range(len(X) - 1):
        if not tierra[i] and Y[i] > yc:
            dr.polygon([(X[i], yc), (X[i + 1] + 0.6, yc), (X[i + 1] + 0.6, Y[i + 1]), (X[i], Y[i])], fill=mar_col)
    # banda de cobertura en tierra (color de la unidad en la superficie)
    codigos = {c: k for c, k, _ in CLASES}
    for i in range(len(X) - 1):
        if tierra[i]:
            k = codigos.get(int(wc[i]), "lava")
            col = pal[k]
            if k == "matorral" and z[i] >= UMBRAL_MATORRAL:
                col = pal.get("matorral_alto", mezclar(pal["matorral"], pal["pastizal"], 0.45))
            dr.polygon([(X[i], Y[i] - 0.5), (X[i + 1] + 0.6, Y[i + 1] - 0.5), (X[i + 1] + 0.6, Y[i + 1] + 7),
                        (X[i], Y[i] + 7)], fill=col)
    dr.line(list(zip(X, Y)), fill=pal["tinta"], width=2)
    dr.line([x0, yc, x1, yc], fill=mezclar(pal["tinta"], pal["papel"], 0.3), width=1)
    dr.line([x0, yc, x1, yc], fill=mezclar(pal["tinta"], pal["papel"], 0.3), width=1)
    # pega la hoja (el papel de la lámina se conserva por multiplicación)
    base = np.array(lam.crop((X0, Y0 - 2, X1, Y1))).astype(np.float32)
    m = np.array(hoja).astype(np.float32) / np.array(pal["papel"], np.float32)
    lam.paste(Image.fromarray(np.clip(base * m, 0, 255).astype(np.uint8)), (X0, Y0 - 2))
    dr = ImageDraw.Draw(lam)
    dr.rectangle([X0, Y0, X1, Y1], outline=pal["tinta"], width=2)
    X, Y, yc = X + X0, Y + Y0 - 2, yc + Y0 - 2
    x0, y0, x1, y1, fondo = X0, Y0, X1, Y1, Y1
    # rótulos
    fi = fuente("Baskerville.ttc", 22, 2)
    fp = fuente("GillSans.ttc", 17, 0)
    for lo, la, nom in PERFIL_NOMBRES:
        i = int(np.argmin(np.hypot(lon - lo, lat - la)))
        j0, j1 = max(i - 40, 0), min(i + 40, len(z))
        j = j0 + int(np.argmax(z[j0:j1]))
        dr.line([X[j], Y[j] - 8, X[j], Y[j] - 30], fill=pal["tinta"], width=1)
        dr.text((X[j], Y[j] - 34), f"{nom}  {z[j]:.0f} m", font=fi, fill=pal["tinta"], anchor="ms")
    dr.text((x0 + 8, yc - 6), "nivel del mar", font=fp, fill=pal["tinta"], anchor="ls")
    for prof in (-1000, -2000, -3000):
        yy = yc - prof / m_px
        if yy < fondo - 4:
            dr.line([x1 - 14, yy, x1, yy], fill=pal["tinta"], width=1)
            dr.text((x1 - 18, yy + 6), f"{-prof} m", font=fp, fill=pal["tinta"], anchor="rs")
    dr.text((x0, y0 - 16), "O", font=fp, fill=pal["tinta"], anchor="ls")
    dr.text((x1, y0 - 16), "E", font=fp, fill=pal["tinta"], anchor="rs")
    return km[-1]


# ───────────────────────── lámina ─────────────────────────
def gms(v, hemi):
    v = abs(v)
    g = int(v)
    m = round((v - g) * 60)
    if m == 60:
        g, m = g + 1, 0
    return f"{g}°{m:02d}′ {hemi}"


def marco_graduado(dr, caja, lim, pal, fp):
    x0, y0, x1, y1 = caja
    o, s, e, n = lim
    t = pal["tinta"]
    g = 14  # grosor de la barra graduada
    dr.rectangle([x0 - g - 6, y0 - g - 6, x1 + g + 6, y1 + g + 6], outline=t, width=2)
    dr.rectangle([x0, y0, x1, y1], outline=t, width=2)
    lon2x = lambda lon: x0 + (lon - o) / (e - o) * (x1 - x0)  # noqa: E731
    lat2y = lambda lat: y0 + (n - lat) / (n - s) * (y1 - y0)  # noqa: E731
    paso = 5 / 60
    k0 = math.floor(o / paso)
    for k in range(k0, math.ceil(e / paso) + 1):
        a, b = k * paso, (k + 1) * paso
        xa, xb = max(lon2x(a), x0), min(lon2x(b), x1)
        if xb <= xa:
            continue
        if k % 2 == 0:
            dr.rectangle([xa, y0 - g, xb, y0 - 1], fill=t)
            dr.rectangle([xa, y1 + 1, xb, y1 + g], fill=t)
    k0 = math.floor(s / paso)
    for k in range(k0, math.ceil(n / paso) + 1):
        a, b = k * paso, (k + 1) * paso
        ya, yb = max(lat2y(b), y0), min(lat2y(a), y1)
        if yb <= ya:
            continue
        if k % 2 == 0:
            dr.rectangle([x0 - g, ya, x0 - 1, yb], fill=t)
            dr.rectangle([x1 + 1, ya, x1 + g, yb], fill=t)
    dr.rectangle([x0 - g, y0 - g, x1 + g, y1 + g], outline=t, width=1)
    # rótulos cada 10′ (o 20′ si no caben) y cuadrícula fina
    d10 = 10 / 60 if (e - o) < 1.5 else 20 / 60
    for k in range(math.ceil(o / d10), math.floor(e / d10) + 1):
        lon = k * d10
        x = lon2x(lon)
        dr.text((x, y0 - g - 12), gms(lon, "O"), font=fp, fill=t, anchor="ms")
        dr.text((x, y1 + g + 30), gms(lon, "O"), font=fp, fill=t, anchor="ms")
    for k in range(math.ceil(s / d10), math.floor(n / d10) + 1):
        lat = k * d10
        y = lat2y(lat)
        h = "S" if lat < 0 else ("N" if lat > 0 else "")
        txt = "0° Ecuador" if abs(lat) < 1e-9 else gms(lat, h)
        dr.text((x0 - g - 10, y + 6), txt, font=fp, fill=t, anchor="rs")
        dr.text((x1 + g + 10, y + 6), txt, font=fp, fill=t, anchor="ls")
    return lon2x, lat2y, d10


def reticula(lam, caja, lim, pal, d10):
    x0, y0, x1, y1 = caja
    o, s, e, n = lim
    dr = ImageDraw.Draw(lam)
    col = mezclar(pal["papel"], pal["tinta"], 0.35)
    for k in range(math.ceil(o / d10), math.floor(e / d10) + 1):
        x = x0 + (k * d10 - o) / (e - o) * (x1 - x0)
        dr.line([x, y0, x, y1], fill=col, width=1)
    for k in range(math.ceil(s / d10), math.floor(n / d10) + 1):
        y = y0 + (n - k * d10) / (n - s) * (y1 - y0)
        dr.line([x0, y, x1, y], fill=col, width=1)


def papel(w, h, pal, semilla=3):
    """Papel crema con manchas muy suaves (baja frecuencia, sin grano)."""
    rng = np.random.default_rng(semilla)
    base = np.array(pal["papel"], np.float32)
    ruido = ndi.gaussian_filter(rng.normal(0, 1, (h // 8 + 1, w // 8 + 1)), 18)
    ruido = np.kron(ruido / (ruido.std() + 1e-6), np.ones((8, 8)))[:h, :w]
    yy, xx = np.mgrid[0:h, 0:w]
    vig = ((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2)
    img = base[None, None] * (1 - 0.012 * ruido[..., None]) * (1 - 0.10 * vig[..., None])
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def leyenda(lam, xy, pal, presentes, alto_presente, cols=2, ancho_col=560):
    dr = ImageDraw.Draw(lam)
    x0, y0 = xy
    ft = fuente("Baskerville.ttc", 25, 0)
    fn = fuente("GillSans.ttc", 20, 4)
    fh = fuente("Copperplate.ttc", 30, 0)
    texto_espaciado(dr, (x0, y0), "ÍNDICE", fh, pal["tinta"], track=0.25)
    items = []
    for cod, k, txt in CLASES:
        if cod in presentes:
            if k == "matorral" and alto_presente:
                items.append(("matorral", ["Matorral bajo", f"(por debajo de {UMBRAL_MATORRAL} m)"]))
                items.append(("matorral_alto", ["Matorral alto", f"(desde {UMBRAL_MATORRAL} m)"]))
            else:
                items.append((k, txt))
    sw, sh = 92, 50
    filas = math.ceil(len(items) / cols)
    sombra = Image.new("L", lam.size, 0)
    ds = ImageDraw.Draw(sombra)
    pos = []
    for i, (k, txt) in enumerate(items):
        c, f = divmod(i, filas)
        x = x0 + c * ancho_col
        y = y0 + 30 + f * (sh + 22)
        pos.append((x, y, k, txt, i + 1))
        ds.rectangle([x + 7, y + 8, x + sw + 7, y + sh + 8], fill=150)
    sombra = sombra.filter(ImageFilter.GaussianBlur(6))
    capa = Image.new("RGB", lam.size, mezclar(pal["sombra"], (0, 0, 0), 0.3))
    lam.paste(capa, (0, 0), sombra)
    dr = ImageDraw.Draw(lam)
    for x, y, k, txt, num in pos:
        col = pal.get(k) or mezclar(pal["matorral"], pal["pastizal"], 0.45)
        dr.rectangle([x, y, x + sw, y + sh], fill=col)
        dr.line([x, y, x + sw, y], fill=mezclar(col, (255, 255, 255), 0.45), width=3)
        dr.line([x, y, x, y + sh], fill=mezclar(col, (255, 255, 255), 0.3), width=2)
        dr.line([x, y + sh, x + sw, y + sh], fill=mezclar(col, (0, 0, 0), 0.35), width=2)
        dr.line([x + sw, y, x + sw, y + sh], fill=mezclar(col, (0, 0, 0), 0.35), width=2)
        luma = 0.3 * col[0] + 0.59 * col[1] + 0.11 * col[2]
        dr.text((x + sw / 2, y + sh / 2), str(num), font=fn, fill=(250, 244, 230) if luma < 120 else pal["tinta"], anchor="mm")
        for j, ln in enumerate(txt):
            dr.text((x + sw + 22, y + sh / 2 - 14 * (len(txt) - 1) + 28 * j), ln, font=ft, fill=pal["tinta"], anchor="lm")
    return y0 + 30 + filas * (sh + 22)


def titulo_grabado(lam, centro, lineas, pal):
    """Letras huecas con sombra corta: el aire de los títulos grabados."""
    x, y = centro
    for txt, tam, track, alto in lineas:
        f = fuente("Copperplate.ttc", tam, 0)
        sombra = Image.new("L", lam.size, 0)
        texto_espaciado(ImageDraw.Draw(sombra), (x + tam * 0.05, y + tam * 0.06), txt, f, 200, track, "c",
                        stroke=max(1, tam // 28), stroke_fill=200)
        sombra = sombra.filter(ImageFilter.GaussianBlur(tam * 0.04))
        lam.paste(Image.new("RGB", lam.size, pal["sombra"]), (0, 0), sombra.point(lambda v: v * 0.55))
        dr = ImageDraw.Draw(lam)
        texto_espaciado(dr, (x, y), txt, f, mezclar(pal["papel"], (255, 255, 255), 0.4), track, "c",
                        stroke=max(1, tam // 30), stroke_fill=pal["tinta"])
        y += alto
    return y


def rotulos_mapa(lam, nombre, lon2x, lat2y, lim, pal):
    dr = ImageDraw.Draw(lam)
    t = pal["tinta"]
    fv = fuente("Baskerville.ttc", 26, 3)
    fa = fuente("Baskerville.ttc", 21, 2)
    for lon, lat, nom, anio in volcanes(lim):
        x, y = lon2x(lon), lat2y(lat)
        dr.polygon([(x, y - 9), (x - 8, y + 6), (x + 8, y + 6)], outline=t, fill=(250, 244, 232))
        lbl = nom if nom.startswith(("Sierra", "Cerro")) else f"V. {nom}"
        sombra_txt(lam, (x + 16, y + 4), lbl, fv, t, pal)
        if anio:
            sombra_txt(lam, (x + 16, y + 30), f"última erupción {anio}", fa, t, pal)
    islas = {
        "isabela": [("ISABELA", -91.05, -0.62, 64, 0.5), ("FERNANDINA", -91.55, -0.50, 40, 0.4),
                    ("SANTIAGO", -90.80, -0.33, 34, 0.35)],
        "archipielago": [("ISABELA", -91.10, -0.62, 54, 0.5), ("FERNANDINA", -91.55, -0.52, 30, 0.35),
                         ("SANTIAGO", -90.78, -0.12, 34, 0.35), ("SANTA CRUZ", -90.35, -0.48, 36, 0.35),
                         ("SAN CRISTÓBAL", -89.48, -0.70, 32, 0.35), ("FLOREANA", -90.43, -1.38, 28, 0.35),
                         ("ESPAÑOLA", -89.68, -1.45, 26, 0.3), ("PINTA", -90.62, 0.60, 24, 0.3),
                         ("MARCHENA", -90.33, 0.42, 24, 0.3), ("GENOVESA", -89.95, 0.38, 22, 0.3),
                         ("SANTA FE", -90.06, -0.89, 20, 0.3), ("PINZÓN", -90.66, -0.66, 18, 0.3)],
    }[nombre]
    mares = {
        "isabela": [("CANAL", -91.445, -0.255, 26), ("BOLÍVAR", -91.445, -0.280, 26),
                    ("OCÉANO", -91.58, -0.80, 40), ("PACÍFICO", -91.58, -0.845, 40)],
        "archipielago": [("OCÉANO  PACÍFICO", -91.45, -1.30, 42), ("CANAL BOLÍVAR", -91.43, -0.12, 22)],
    }[nombre]
    for txt, lon, lat, tam, tr in islas:
        f = fuente("Copperplate.ttc", tam, 0)
        x, y = lon2x(lon), lat2y(lat)
        capa = Image.new("L", lam.size, 0)
        texto_espaciado(ImageDraw.Draw(capa), (x, y), txt, f, 255, tr, "c", stroke=3, stroke_fill=255)
        capa = capa.filter(ImageFilter.GaussianBlur(2))
        lam.paste(Image.new("RGB", lam.size, (246, 238, 222)), (0, 0), capa.point(lambda v: v * 0.55))
        texto_espaciado(ImageDraw.Draw(lam), (x, y), txt, f, t, tr, "c")
    fm = fuente("Baskerville.ttc", 30, 2)
    for txt, lon, lat, tam in mares:
        texto_espaciado(dr, (lon2x(lon), lat2y(lat)), txt, fuente("Baskerville.ttc", tam, 2),
                        mezclar(t, pal["agua"], 0.55), 0.35, "c")
    del fm


def sombra_txt(lam, xy, txt, f, col, pal):
    capa = Image.new("L", lam.size, 0)
    ImageDraw.Draw(capa).text(xy, txt, font=f, fill=255, anchor="ls", stroke_width=3, stroke_fill=255)
    capa = capa.filter(ImageFilter.GaussianBlur(2))
    lam.paste(Image.new("RGB", lam.size, (246, 238, 222)), (0, 0), capa.point(lambda v: v * 0.6))
    ImageDraw.Draw(lam).text(xy, txt, font=f, fill=col, anchor="ls")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("encuadre")
    ap.add_argument("paleta")
    ap.add_argument("luz")
    ap.add_argument("salida")
    ap.add_argument("--exag-perfil", type=float, default=10)
    ap.add_argument("--exag-mapa", type=float, default=5)
    ap.add_argument("--lado", type=int, default=2000)
    a = ap.parse_args()
    pal = PALETAS[a.paleta]
    img, cls, dem, lim, paso, alto = mapa(a.encuadre, pal, a.luz)
    mh, mw = img.shape[:2]

    M = 150                         # margen exterior
    vertical = mh > mw
    ley_h = 330 if vertical else 0
    per_h = 470
    W = mw + 2 * M + (0 if vertical else 760)
    H = mh + 2 * M + ley_h + per_h + 60
    lam = papel(W, H, pal)
    mx0 = M + (0 if vertical else 760)
    my0 = M
    # multiplica el mapa sobre el papel (el mar del mapa es papel: se respeta la mancha del papel)
    base = np.array(lam.crop((mx0, my0, mx0 + mw, my0 + mh))).astype(np.float32)
    m = img.astype(np.float32) / np.array(pal["papel"], np.float32)
    lam.paste(Image.fromarray(np.clip(base * m, 0, 255).astype(np.uint8)), (mx0, my0))
    dr = ImageDraw.Draw(lam)
    fp = fuente("Baskerville.ttc", 23, 0)
    lon2x, lat2y, d10 = marco_graduado(dr, (mx0, my0, mx0 + mw, my0 + mh), lim, pal, fp)
    reticula(lam, (mx0, my0, mx0 + mw, my0 + mh), lim, pal, d10)
    rotulos_mapa(lam, a.encuadre, lon2x, lat2y, lim, pal)

    # título
    if a.encuadre == "isabela":
        cx, cy = mx0 + mw * 0.79, my0 + 120
        lineas = [("LAVAS", 84, 0.22, 92), ("Y VEGETACIÓN", 52, 0.18, 76), ("DE ISABELA", 40, 0.2, 50),
                  ("Y FERNANDINA", 40, 0.2, 60)]
    else:
        cx, cy = M + 360, M + 110
        lineas = [("LAVAS", 96, 0.22, 100), ("Y VEGETACIÓN", 54, 0.18, 70), ("DE LAS ISLAS", 40, 0.2, 50),
                  ("GALÁPAGOS", 52, 0.25, 70)]
    y = titulo_grabado(lam, (cx, cy), lineas, pal)
    dr = ImageDraw.Draw(lam)
    fs = fuente("Baskerville.ttc", 24, 2)
    sub = ["Cobertura del suelo sobre el relieve volcánico",
           f"Exageración vertical del relieve ×{a.exag_mapa:g}"]
    for i, s_ in enumerate(sub):
        dr.text((cx, y + 4 + 32 * i), s_, font=fs, fill=pal["tinta"], anchor="ms")
    # escala gráfica
    km_px = paso * 111.32
    largo = 20 if a.encuadre == "isabela" else 50
    px = largo / km_px
    ye = y + 100
    xa = cx - px / 2
    for i in range(5):
        dr.rectangle([xa + i * px / 5, ye, xa + (i + 1) * px / 5, ye + 9], fill=pal["tinta"] if i % 2 == 0 else pal["papel"],
                     outline=pal["tinta"])
    fq = fuente("GillSans.ttc", 19, 0)
    for i in (0, 5):
        dr.text((xa + i * px / 5, ye + 32), f"{largo * i // 5}" + (" km" if i == 5 else ""), font=fq, fill=pal["tinta"],
                anchor="ms")

    # leyenda y perfil
    presentes = {c for c in np.unique(cls) if c and (cls == c).sum() > 150}
    if vertical:
        yl = my0 + mh + 95
        leyenda(lam, (mx0, yl), pal, presentes, alto.sum() > 150, cols=3, ancho_col=mw // 3 + 5)
        yp = yl + ley_h + 20
        px0, px1 = mx0, mx0 + mw
    else:
        leyenda(lam, (M, my0 + 560), pal, presentes, alto.sum() > 150, cols=1)
        yp = my0 + mh + 95
        px0, px1 = M, mx0 + mw
    dr = ImageDraw.Draw(lam)
    ft = fuente("Copperplate.ttc", 26, 0)
    texto_espaciado(dr, ((px0 + px1) / 2, yp + 10),
                    "CORTE TOPOGRÁFICO DE FERNANDINA A SAN CRISTÓBAL POR ISABELA Y SANTA CRUZ", ft, pal["tinta"], 0.12, "c")
    long_km = dibujar_perfil(lam, (px0, yp + 75, px1, yp + per_h - 70), pal, a.exag_perfil, "")
    dr = ImageDraw.Draw(lam)
    fq = fuente("Baskerville.ttc", 21, 2)
    dr.text(((px0 + px1) / 2, yp + per_h - 36),
            f"{long_km:.0f} km de costa a costa  ·  escala vertical {a.exag_perfil:g} veces la horizontal  ·  "
            "relieve Copernicus GLO-30, fondo marino GMRT", font=fq, fill=pal["tinta"], anchor="ms")
    # pie (fuera del marco)
    fpie = fuente("GillSans.ttc", 17, 0)
    pie = ("Cobertura: ESA WorldCover 2021 (CC BY 4.0) · Relieve: Copernicus GLO-30 (© DLR/Airbus, ESA) · "
           "Fondo marino: GMRT (CC BY 4.0) · Volcanes: Global Volcanism Program, Smithsonian · "
           "No es un mapa geológico: muestra la cobertura del suelo")
    corte = pie.index(" · Volcanes")
    dr.text((M, H - 70), pie[:corte], font=fpie, fill=mezclar(pal["tinta"], pal["papel"], 0.3), anchor="ls")
    dr.text((M, H - 44), pie[corte + 3:], font=fpie, fill=mezclar(pal["tinta"], pal["papel"], 0.3), anchor="ls")
    texto_espaciado(dr, (W - M, H - 50), "ART GALÁPAGOS", fuente("Copperplate.ttc", 22, 0),
                    pal["tinta"], 0.3, "r")

    s = a.lado / max(W, H)
    out = lam.resize((round(W * s), round(H * s)), Image.LANCZOS)
    pathlib.Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    out.save(a.salida, optimize=True)
    print("escrito", a.salida, out.size)


if __name__ == "__main__":
    main()
