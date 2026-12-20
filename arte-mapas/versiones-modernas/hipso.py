# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Láminas «hipsométrico vibrante»: tintas de altura saturadas con relieve sombreado.

Todo en numpy, sin Blender: relieve con *resolution bumping*, luz direccional, sombras
arrojadas por marcha de horizonte y una oclusión barata (z − gauss(z)). La sombra
modula solo la luminosidad L de Oklab, así las tintas no se ensucian de gris.

Uso (siempre con nice y un solo proceso):
    nice -n 10 geodatos/.venv/bin/python -I arte-mapas/hipsometrico-vibrante/hipso.py \
        --version v1 --cop <carpeta teselas Copernicus GLO-30> --gmrt <gmrt.tif> \
        --fuentes <carpeta con Jost> --emblema <emblema.svg> --salida <carpeta>

Las rejillas se guardan en datos/ (fuera de git) y se reutilizan.
"""
import argparse
import glob
import json
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image, ImageDraw, ImageFont
from rasterio.merge import merge
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from scipy import ndimage as ndi

AQUI = Path(__file__).resolve().parent
M_GRADO = 111_320.0

# ---------------------------------------------------------------- paletas
# Paradas (metros, color). Mar por profundidad, tierra por altura; corte duro en la costa.
PALETAS = {
    "arrecife": {  # v1: petróleo → turquesa | magenta → naranja → amarillo
        "mar": [(-4200, "#04121d"), (-3000, "#082a3d"), (-2000, "#0b4458"), (-1000, "#0e6873"),
                (-400, "#11908c"), (-120, "#22bda5"), (0, "#62e2c6")],
        "tierra": [(0, "#8e1460"), (120, "#c8227a"), (350, "#f2386a"), (650, "#ff6a3d"),
                   (1000, "#ffa22a"), (1350, "#ffd23a"), (1750, "#fff6a8")],
        "fondo": "#04121d", "texto": "#f4f1e8", "tenue": "#7fb3b4", "acento": "#ffb22e",
        "costa": "#e8fff6",
    },
    "fosforo": {  # v2: negro violáceo → índigo → azul eléctrico → cian | violeta → rosa → blanco
        "mar": [(-4200, "#050414"), (-3000, "#0c0a33"), (-2000, "#141c6e"), (-1000, "#1640b4"),
                (-400, "#1478e0"), (-120, "#1fbaf2"), (0, "#62efff")],
        "tierra": [(0, "#5a37c8"), (150, "#8b4ef0"), (400, "#c25ef5"), (750, "#ff74cf"),
                   (1100, "#ffb3dd"), (1450, "#fff0f7")],
        "fondo": "#050414", "texto": "#f6f2ff", "tenue": "#8f88d8", "acento": "#ff74cf",
        "costa": "#e9fbff",
    },
    "atardecer": {  # v3: mar ciruela → granate → coral → durazno | tierra petróleo → menta → blanco
        "mar": [(-2500, "#1a0d26"), (-1200, "#3a1245"), (-500, "#6e1a55"), (-200, "#b02a5c"),
                (-60, "#f0606a"), (0, "#ffb08a")],
        "tierra": [(0, "#0b4f63"), (50, "#0f7c86"), (150, "#17a99d"), (300, "#4fd6b0"),
                   (500, "#a6f0c9"), (870, "#f6fff4")],
        "fondo": "#1a0d26", "texto": "#fff4ee", "tenue": "#c48aa8", "acento": "#ffb08a",
        "costa": "#fff1ea",
    },
}

# ---------------------------------------------------------------- versiones
# centro y ancho en grados; el alto sale del rectángulo del mapa en la página.
ISLAS = {
    "Isabela": (-91.08, -0.62), "Fernandina": (-91.55, -0.38), "Santiago": (-90.78, -0.22),
    "Santa Cruz": (-90.34, -0.63), "San Cristóbal": (-89.45, -0.86), "Floreana": (-90.44, -1.30),
    "Española": (-89.68, -1.39), "Genovesa": (-89.96, 0.32), "Marchena": (-90.48, 0.34),
    "Pinta": (-90.75, 0.58), "Pinzón": (-90.665, -0.61), "Rábida": (-90.71, -0.41),
    "Santa Fe": (-90.06, -0.82), "Baltra": (-90.275, -0.44), "Darwin": (-92.003, 1.677),
    "Wolf": (-91.817, 1.383), "Seymour Norte": (-90.285, -0.395), "Daphne": (-90.37, -0.423),
    "Plaza Sur": (-90.165, -0.583),
}

VERSIONES = {
    "v1": dict(
        titulo="GALÁPAGOS", sub="Archipiélago · relieve y fondo marino",
        paleta="arrecife", pagina=(2000, 1414), centro=(-90.50, -0.38), ancho=2.80,
        km_px=None, exag=5.0, mar_exag=0.7, sol=(315, 32), recuadro=dict(
            lon=(-92.10, -91.72), lat=(1.27, 1.79), lugar="noroeste"),
        rotulos={k: ISLAS[k] for k in ["Isabela", "Fernandina", "Santiago", "Santa Cruz",
                                         "San Cristóbal", "Floreana", "Española", "Genovesa",
                                         "Marchena", "Pinta", "Santa Fe", "Pinzón"]},
        desp={"Isabela": (-0.30, -0.12), "Fernandina": (-0.02, -0.215), "Santiago": (0.0, 0.16),
              "Santa Cruz": (0.0, -0.27), "San Cristóbal": (0.0, -0.23), "Floreana": (0.0, -0.16),
              "Española": (0.0, -0.12), "Genovesa": (0.0, 0.10), "Marchena": (0.0, 0.10),
              "Pinta": (0.0, 0.12), "Santa Fe": (0.19, 0.0), "Pinzón": (0.0, -0.075)},
        cuadricula=0.5,
    ),
    "v2": dict(
        titulo="ISABELA Y FERNANDINA", sub="Los volcanes del oeste",
        paleta="fosforo", pagina=(1414, 2000), centro=(-91.22, -0.43), ancho=1.02,
        exag=3.5, mar_exag=0.4, sol=(315, 30), recuadro=None,
        rotulos={"Isabela": (-90.87, -0.56), "Fernandina": (-91.55, -0.38),
                 "Volcán Wolf": (-91.37, 0.02), "Darwin": (-91.28, -0.18),
                 "Alcedo": (-91.12, -0.43), "Sierra Negra": (-91.13, -0.82),
                 "Cerro Azul": (-91.40, -0.90), "Volcán Ecuador": (-91.54, -0.02)},
        desp={"Fernandina": (0.0, 0.135), "Volcán Wolf": (0.0, 0.085), "Darwin": (0.10, 0.0),
              "Alcedo": (0.13, 0.0), "Sierra Negra": (0.18, 0.0), "Cerro Azul": (-0.04, -0.12),
              "Volcán Ecuador": (0.0, 0.07)},
        estilo_rotulo={"Isabela": "isla", "Fernandina": "isla", "Darwin": "volcan"},
        cuadricula=0.25,
    ),
    "v3": dict(
        titulo="SANTA CRUZ", sub="Con Baltra, Seymour, Daphne y Plazas",
        paleta="atardecer", pagina=(2000, 1414), centro=(-90.33, -0.60), ancho=0.53,
        exag=3.0, mar_exag=0.35, sol=(315, 30), recuadro=None, mar_suave=1400,
        rotulos={k: ISLAS[k] for k in ["Santa Cruz", "Baltra", "Seymour Norte", "Daphne",
                                         "Plaza Sur"]},
        desp={"Santa Cruz": (-0.08, 0.10), "Baltra": (0.08, -0.01), "Seymour Norte": (0.075, 0.0),
              "Daphne": (-0.02, 0.03), "Plaza Sur": (0.035, -0.022)},
        cuadricula=0.1,
    ),
}


# ---------------------------------------------------------------- color (Oklab)
def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float64) / 255


def srgb_a_lineal(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lineal_a_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])


def a_oklab(rgb):
    lms = srgb_a_lineal(rgb) @ _M1.T
    return np.cbrt(lms) @ _M2.T


def de_oklab(lab):
    lms = (lab @ np.linalg.inv(_M2).T) ** 3
    return lineal_a_srgb(lms @ np.linalg.inv(_M1).T)


def rampa(z, paradas):
    """Interpola las paradas en Oklab. z en metros → (..., 3) Oklab."""
    zs = np.array([p[0] for p in paradas], np.float64)
    labs = np.array([a_oklab(hex_rgb(p[1])) for p in paradas])
    zc = np.clip(z, zs[0], zs[-1])
    out = np.empty(z.shape + (3,), np.float32)
    for k in range(3):
        out[..., k] = np.interp(zc, zs, labs[:, k])
    return out


# ---------------------------------------------------------------- datos
def preparar(clave, ver, cop_dir, gmrt, ancho_px, alto_px):
    """Rejilla del rectángulo del mapa (+ margen) en datos/<clave>.npz."""
    destino = AQUI / "datos" / f"{clave}.npz"
    cx, cy = ver["centro"]
    paso = ver["ancho"] / ancho_px
    alto = paso * alto_px
    W, N = cx - ver["ancho"] / 2, cy + alto / 2
    marg = 0.06
    pad = int(round(max(ancho_px, alto_px) * marg))
    if destino.exists():
        d = np.load(destino)
        m = json.loads(str(d["meta"]))
        if m.get("paso") == paso and m.get("pad") == pad and "altmax" in d.files:
            return d
    nx, ny = ancho_px + 2 * pad, alto_px + 2 * pad
    W0, N0 = W - pad * paso, N + pad * paso
    sub = 3  # Copernicus a 1/3 del paso: altura media y fracción de tierra por celda
    fino = paso / sub
    teselas = sorted(glob.glob(str(Path(cop_dir) / "*.tif")))
    fuentes = [rasterio.open(t) for t in teselas]
    cop, _ = merge(fuentes, bounds=(W0, N0 - ny * paso, W0 + nx * paso, N0), res=fino,
                   resampling=Resampling.average, nodata=0)
    for f in fuentes:
        f.close()
    cop = cop[0, :ny * sub, :nx * sub].astype(np.float32)
    cop = np.pad(cop, ((0, ny * sub - cop.shape[0]), (0, nx * sub - cop.shape[1])))
    tierra_f = (cop > 0.05).astype(np.float32)
    frac = tierra_f.reshape(ny, sub, nx, sub).mean((1, 3))
    suma = (cop * tierra_f).reshape(ny, sub, nx, sub).sum((1, 3))
    n = tierra_f.reshape(ny, sub, nx, sub).sum((1, 3))
    alt = np.where(n > 0, suma / np.maximum(n, 1), 0).astype(np.float32)
    altmax = cop.reshape(ny, sub, nx, sub).max((1, 3)).astype(np.float32)
    del cop, tierra_f
    gm = np.full((ny, nx), np.nan, np.float32)
    with rasterio.open(gmrt) as g:
        reproject(rasterio.band(g, 1), gm, dst_transform=from_origin(W0, N0, paso, paso),
                  dst_crs="EPSG:4326", resampling=Resampling.bilinear, dst_nodata=np.nan)
    gm = np.where(np.isfinite(gm), gm, 0).astype(np.float32)
    meta = dict(paso=paso, pad=pad, W=W, N=N, nx=nx, ny=ny, ancho_px=ancho_px, alto_px=alto_px)
    destino.parent.mkdir(exist_ok=True)
    np.savez_compressed(destino, alt=alt, altmax=altmax, frac=frac.astype(np.float32), gmrt=gm,
                        meta=json.dumps(meta))
    return np.load(destino)


# ---------------------------------------------------------------- luz
def relieve(alt, frac, gm, paso, exag, mar_exag, mar_suave=700):
    px_m = paso * M_GRADO
    tierra = frac > 0.5
    # mar: GMRT suavizado (rayas de multihaz) y forzado bajo cero junto a la costa
    s_mar = max(1.0, mar_suave / px_m)
    mar = ndi.gaussian_filter(np.minimum(gm, 0), s_mar)
    dist = ndi.distance_transform_edt(~tierra) * px_m
    rampa_costa = np.clip(dist / min(1500, 8 * px_m), 0, 1)
    mar = np.minimum(mar, -2.0) * np.maximum(rampa_costa, 0.15)
    # tierra: resolution bumping (Patterson) al 50 %, σ 1,2 km
    g = ndi.gaussian_filter(alt, max(1.0, 1200 / px_m))
    tz = g + 0.5 * (alt - g)
    z_color = np.where(tierra, alt, mar)
    z_luz = np.where(tierra, tz * exag, mar * exag * mar_exag)
    # costa suave para la luz: mezcla por fracción de tierra
    z_luz = frac * np.where(tierra, z_luz, 0) + (1 - frac) * np.where(tierra, 0, z_luz)
    return z_color, z_luz.astype(np.float32), tierra


def sombreado(z, px_m, az, alt_sol):
    a = np.radians(az)
    h = np.radians(alt_sol)
    gy, gx = np.gradient(z, px_m)
    # norte arriba: fila creciente = sur
    sx, sy = np.sin(a), np.cos(a)  # vector hacia el sol (este, norte)
    nx, ny_, nz = -gx, gy, np.ones_like(z)
    norma = np.sqrt(nx ** 2 + ny_ ** 2 + 1)
    lamb = (nx * sx * np.cos(h) + ny_ * sy * np.cos(h) + nz * np.sin(h)) / norma
    # multidireccional suave para que los flancos opuestos no queden muertos
    multi = np.zeros_like(z)
    for d, w in ((az - 60, 0.25), (az, 0.5), (az + 60, 0.25)):
        b = np.radians(d)
        multi += w * (nx * np.sin(b) * np.cos(np.radians(45)) + ny_ * np.cos(b) * np.cos(np.radians(45))
                      + np.sin(np.radians(45))) / norma
    return np.clip(lamb, 0, 1), np.clip(multi, 0, 1)


def sombras_arrojadas(z, px_m, az, alt_sol, pasos=260):
    """1 = al sol, 0 = en sombra. Marcha hacia el sol comparando con el rayo; borde suave."""
    a = np.radians(az)
    dx, dy = np.sin(a), -np.cos(a)  # columnas, filas
    t = np.tan(np.radians(alt_sol))
    exceso = np.full(z.shape, -np.inf, np.float32)
    for k in range(1, pasos + 1):
        d = k * 1.5
        mov = ndi.shift(z, (-dy * d, -dx * d), order=1, mode="nearest", prefilter=False)
        exceso = np.maximum(exceso, mov - z - t * d * px_m)
    # disco del sol ≈ 3°: transición en ±(tan) de la distancia
    luz = 1 - np.clip(exceso / (px_m * 6) + 0.5, 0, 1)
    return ndi.gaussian_filter(luz, 0.8)


def oclusion(z, px_m):
    o = np.zeros_like(z)
    for s_m, w in ((600, 0.5), (2500, 0.35), (8000, 0.15)):
        s = max(1.0, s_m / px_m)
        o += w * np.tanh((z - ndi.gaussian_filter(z, s)) / (s * px_m * 0.15))
    return o  # >0 crestas, <0 hondonadas


# ---------------------------------------------------------------- página
def _jost(carpeta, peso, tam):
    f = ImageFont.truetype(str(Path(carpeta) / "Jost-VF.ttf"), tam)
    try:
        f.set_variation_by_axes([peso])
    except Exception:
        pass
    return f


def texto_espaciado(dr, xy, txt, f, color, esp=0.18, ancla="la", halo=None):
    """Texto con interletraje. Cada letra se apoya en la línea base (las tildes no la mueven)."""
    tam = f.size
    anchos = [dr.textlength(c, font=f) + esp * tam for c in txt]
    total = sum(anchos) - esp * tam
    x, y = xy
    if ancla[0] == "m":
        x -= total / 2
    elif ancla[0] == "r":
        x -= total
    asc, desc = f.getmetrics()
    cap = f.getbbox("H", anchor="ls")[1]  # negativo: alto de mayúscula sobre la base
    if ancla[1] == "t":
        y = y - cap
    elif ancla[1] == "m":
        y = y - cap / 2
    for c, w in zip(txt, anchos):
        if halo:
            dr.text((x, y), c, font=f, fill=halo[0], anchor="ls", stroke_width=halo[1],
                    stroke_fill=halo[0])
        dr.text((x, y), c, font=f, fill=color, anchor="ls")
        x += w
    return total


def emblema(svg, color, tam):
    txt = Path(svg).read_text().replace("#211d1a", color)
    with tempfile.TemporaryDirectory() as td:
        s = Path(td) / "e.svg"
        p = Path(td) / "e.png"
        s.write_text(txt)
        subprocess.run(["rsvg-convert", "-w", str(tam), "-h", str(tam), "-o", str(p), str(s)], check=True)
        return Image.open(p).convert("RGBA")


def componer(clave, a):
    ver = VERSIONES[clave]
    pal = PALETAS[ver["paleta"]]
    PW, PH = ver["pagina"]
    lateral = PW > PH  # horizontal: columna de texto a la derecha; vertical: pie abajo
    m = int(0.045 * min(PW, PH))
    col, gap, pie = int(0.18 * PW), int(0.025 * PW), int(0.115 * PH)
    if lateral:
        mw, mh = PW - 2 * m - col - gap, PH - 2 * m
    else:
        mw, mh = PW - 2 * m, PH - 2 * m - pie
    t0 = time.time()
    d = preparar(clave, ver, a.cop, a.gmrt, mw, mh)
    meta = json.loads(str(d["meta"]))
    paso, pad = meta["paso"], meta["pad"]
    px_m = paso * M_GRADO
    z_color, z_luz, tierra = relieve(d["alt"], d["frac"], d["gmrt"], paso, ver["exag"], ver["mar_exag"],
                                     ver.get("mar_suave", 700))
    frac = d["frac"]
    az, h = ver["sol"]
    lamb, multi = sombreado(z_luz, px_m, az, h)
    cast = sombras_arrojadas(z_luz, px_m, az, h)
    occ = oclusion(z_luz, px_m)
    t_luz = time.time() - t0

    # luz combinada: tierra con más contraste que el mar
    luz = 0.55 * lamb * (0.35 + 0.65 * cast) + 0.45 * multi
    luz = luz / np.median(luz[tierra]) if tierra.any() else luz
    occ_t = np.clip(1 + 0.5 * occ, 0.5, 1.3)
    occ_m = np.clip(1 + 0.25 * occ, 0.7, 1.15)
    luz_mar = ndi.gaussian_filter(luz, 0.6)

    lab_t = rampa(z_color, pal["tierra"])
    lab_m = rampa(z_color, pal["mar"])
    # sombra solo en L de Oklab; un poco de croma extra en la luz para que «brille»
    Lt = lab_t[..., 0] * np.clip(0.30 + 0.70 * luz * occ_t, 0.22, 1.25)
    Lm = lab_m[..., 0] * np.clip(0.45 + 0.55 * luz_mar * occ_m, 0.3, 1.2)
    lab_t[..., 0] = Lt
    lab_m[..., 0] = Lm
    lab_t[..., 1:] *= np.clip(0.75 + 0.35 * luz, 0.6, 1.15)[..., None]
    rgb_t = de_oklab(lab_t.astype(np.float64))
    rgb_m = de_oklab(lab_m.astype(np.float64))
    w = np.clip((frac - 0.5) * 2.2 + 0.5, 0, 1)[..., None]
    rgb = rgb_t * w + rgb_m * (1 - w)
    # costa: trazo fino donde la fracción cruza 0,5
    fs = ndi.gaussian_filter(frac, 0.7)
    borde = np.clip(1 - np.abs(fs - 0.5) / 0.22, 0, 1) * (np.hypot(*np.gradient(fs)) > 0.04)
    rgb = rgb * (1 - 0.7 * borde[..., None]) + hex_rgb(pal["costa"]) * 0.7 * borde[..., None]
    rgb = rgb[pad:pad + mh, pad:pad + mw]
    mapa = Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8))

    pagina = Image.new("RGB", (PW, PH), pal["fondo"])
    pagina.paste(mapa, (m, m))
    dr = ImageDraw.Draw(pagina)
    W, N = meta["W"], meta["N"]

    def a_px(lon, lat):
        return m + (lon - W) / paso, m + (N - lat) / paso

    # cuadrícula: solo marcas en el borde, finas
    c = ver.get("cuadricula")
    if c:
        ft = _jost(a.fuentes, 400, int(0.0085 * max(PW, PH)))
        lon = np.ceil(W / c) * c
        while lon < W + mw * paso:
            x, _ = a_px(lon, 0)
            dr.line([(x, m - 10), (x, m - 2)], fill=pal["tenue"], width=1)
            et = f"{abs(lon):.2f}".rstrip("0").rstrip(".").replace(".", ",") + "° O"
            dr.text((x, m - 14), et, font=ft, fill=pal["tenue"], anchor="ms")
            lon += c
        lat = np.ceil((N - mh * paso) / c) * c
        while lat < N:
            _, y = a_px(0, lat)
            dr.line([(m - 10, y), (m - 2, y)], fill=pal["tenue"], width=1)
            et = "0°" if abs(lat) < 1e-9 else f"{abs(lat):.2f}".rstrip("0").rstrip(".").replace(".", ",") + ("° S" if lat < 0 else "° N")
            dr.text((m - 6, y - 12), et, font=ft, fill=pal["tenue"], anchor="rs")
            lat += c

    # rótulos: versalitas espaciadas, blancas con halo oscuro, en el mar cuando cabe
    tam_r = int(0.0125 * max(PW, PH))
    for nombre, (lon, lat) in ver["rotulos"].items():
        dx, dy = ver.get("desp", {}).get(nombre, (0, 0))
        x, y = a_px(lon + dx, lat + dy)
        es_isla = ver.get("estilo_rotulo", {}).get(nombre, "isla" if nombre in ISLAS else "volcan")
        f = _jost(a.fuentes, 500 if es_isla == "isla" else 400,
                  tam_r if es_isla == "isla" else int(tam_r * 0.82))
        txt = nombre.upper() if es_isla == "isla" else nombre
        texto_espaciado(dr, (x, y), txt, f, pal["texto"], esp=0.22 if es_isla == "isla" else 0.06,
                        ancla="mm", halo=(pal["fondo"], 2))

    # recuadro de Darwin y Wolf (misma luz y tinta, otra rejilla)
    r = ver.get("recuadro")
    if r:
        rw = int(round((r["lon"][1] - r["lon"][0]) / paso))
        rh = int(round((r["lat"][1] - r["lat"][0]) / paso))
        sub_ver = dict(ver, centro=((r["lon"][0] + r["lon"][1]) / 2, (r["lat"][0] + r["lat"][1]) / 2),
                       ancho=r["lon"][1] - r["lon"][0])
        dd = preparar(clave + "-recuadro", sub_ver, a.cop, a.gmrt, rw, rh)
        mm_ = json.loads(str(dd["meta"]))
        zc, zl, ti = relieve(dd["alt"], dd["frac"], dd["gmrt"], mm_["paso"], ver["exag"], ver["mar_exag"])
        pxm = mm_["paso"] * M_GRADO
        la, mu = sombreado(zl, pxm, az, h)
        ca = sombras_arrojadas(zl, pxm, az, h, pasos=120)
        oc = oclusion(zl, pxm)
        lz = 0.55 * la * (0.35 + 0.65 * ca) + 0.45 * mu
        lz = lz / np.median(luz[tierra])
        lt = rampa(zc, pal["tierra"])
        lm = rampa(zc, pal["mar"])
        lt[..., 0] *= np.clip(0.30 + 0.70 * lz * np.clip(1 + 0.35 * oc, 0.55, 1.25), 0.25, 1.22)
        lm[..., 0] *= np.clip(0.45 + 0.55 * lz * np.clip(1 + 0.25 * oc, 0.7, 1.15), 0.4, 1.18)
        fr = dd["frac"]
        ww = np.clip((fr - 0.5) * 2.2 + 0.5, 0, 1)[..., None]
        rr = de_oklab(lt.astype(np.float64)) * ww + de_oklab(lm.astype(np.float64)) * (1 - ww)
        p2 = mm_["pad"]
        rr = rr[p2:p2 + rh, p2:p2 + rw]
        x0, y0 = m + 26, m + 26
        pagina.paste(Image.fromarray((np.clip(rr, 0, 1) * 255).astype(np.uint8)), (x0, y0))
        dr.rectangle([x0 - 1, y0 - 1, x0 + rw, y0 + rh], outline=pal["costa"], width=1)
        for nombre in ("Darwin", "Wolf"):
            lon, lat = ISLAS[nombre]
            px_ = x0 + (lon - mm_["W"]) / mm_["paso"]
            py_ = y0 + (mm_["N"] - lat) / mm_["paso"]
            f = _jost(a.fuentes, 500, int(tam_r * 0.8))
            texto_espaciado(dr, (px_ + (-22 if nombre == "Wolf" else 22), py_ - 4), nombre.upper(), f,
                            pal["texto"], esp=0.2, ancla="rm" if nombre == "Wolf" else "lm", halo=(pal["fondo"], 2))
        f = _jost(a.fuentes, 400, int(tam_r * 0.7))
        dr.text((x0 + 6, y0 + rh + 8), "Darwin y Wolf · misma escala, a unos 150 km al noroeste de Isabela",
                font=f, fill=pal["texto"], anchor="la")

    # escala gráfica (abajo a la izquierda del mapa)
    f_es = _jost(a.fuentes, 400, int(0.0095 * max(PW, PH)))
    km = 50 if ver["ancho"] > 2 else (20 if ver["ancho"] > 0.9 else 10)
    largo = km * 1000 / px_m
    xe, ye = m + 30, m + mh - 34
    dr.rectangle([xe, ye, xe + largo, ye + 4], fill=pal["texto"])
    dr.rectangle([xe, ye, xe + largo / 2, ye + 4], fill=pal["acento"])
    dr.text((xe + largo, ye - 8), f"{km} km", font=f_es, fill=pal["texto"], anchor="rs",
            stroke_width=2, stroke_fill=pal["fondo"])
    dr.text((xe, ye - 8), "0", font=f_es, fill=pal["texto"], anchor="ls", stroke_width=2,
            stroke_fill=pal["fondo"])

    # bloque de texto: columna a la derecha (horizontal) o pie (vertical)
    if lateral:
        bx, by, bw, bh = m + mw + gap, m, col, mh
    else:
        bx, by, bw, bh = m, m + mh + int(0.025 * PH), mw, pie - int(0.025 * PH)
    # título ajustado al ancho disponible
    ancho_tit = bw if lateral else bw * 0.58
    tam = int(0.06 * max(PW, PH))
    lineas_t = ver["titulo"].split(" Y ") if lateral and " Y " in ver["titulo"] else [ver["titulo"]]
    if len(lineas_t) > 1:
        lineas_t = [lineas_t[0] + " Y", lineas_t[1]]
    while True:
        f_t = _jost(a.fuentes, 600, tam)
        if max(sum(dr.textlength(c, font=f_t) + 0.12 * tam for c in L) for L in lineas_t) <= ancho_tit:
            break
        tam -= 2
    y = by + (0 if lateral else 4)
    for L in lineas_t:
        texto_espaciado(dr, (bx, y), L, f_t, pal["texto"], esp=0.12, ancla="lt")
        y += int(tam * 1.08)
    tam_s = int(0.0125 * max(PW, PH))
    f_s = _jost(a.fuentes, 400, tam_s)
    while dr.textlength(ver["sub"], font=f_s) > bw - 4:
        tam_s -= 1
        f_s = _jost(a.fuentes, 400, tam_s)
    dr.text((bx + 2, y + 6), ver["sub"], font=f_s, fill=pal["acento"], anchor="lt")
    y += int(f_s.size * 2.4)

    # leyenda: barra continua mar | tierra
    if lateral:
        xl, yl, lw = bx, y + 40, bw
    else:
        lw = int(bw * 0.36)
        xl, yl = bx + bw - lw, by + 22
    lh = 16
    zmar, ztie = pal["mar"][0][0], pal["tierra"][-1][0]
    xs = np.linspace(0, 1, lw)
    corte = 0.5
    zz = np.where(xs < corte, zmar * (1 - xs / corte), ztie * (xs - corte) / (1 - corte))
    col_ = np.where((xs < corte)[:, None], de_oklab(rampa(zz, pal["mar"]).astype(np.float64)),
                    de_oklab(rampa(zz, pal["tierra"]).astype(np.float64)))
    barra = np.repeat((np.clip(col_, 0, 1) * 255).astype(np.uint8)[None], lh, 0)
    pagina.paste(Image.fromarray(barra), (xl, yl))
    f_l = _jost(a.fuentes, 400, int(0.0082 * max(PW, PH)))
    for val, fx in ((zmar, 0), (0, corte), (ztie, 1)):
        et = f"{val:,.0f} m".replace(",", " ").replace("-", "−")
        dr.text((xl + fx * lw, yl + lh + 6), et, font=f_l, fill=pal["tenue"],
                anchor="la" if fx == 0 else ("ra" if fx == 1 else "ma"))
    dr.text((xl, yl - 6), "PROFUNDIDAD", font=f_l, fill=pal["tenue"], anchor="ls")
    dr.text((xl + lw, yl - 6), "ALTURA", font=f_l, fill=pal["tenue"], anchor="rs")

    # dos cifras del cuadro, medidas en la rejilla
    if lateral:
        vis = (slice(pad, pad + mh), slice(pad, pad + mw))
        zt = d["altmax"][vis].max()
        zm = z_color[vis].min()
        f_c = _jost(a.fuentes, 400, int(0.0105 * max(PW, PH)))
        yc = yl + lh + 70
        for et, v in (("Cumbre más alta del cuadro", zt), ("Fondo más hondo del cuadro", zm)):
            dr.text((bx, yc), et, font=f_c, fill=pal["tenue"], anchor="lt")
            vt = f"{v:,.0f} m".replace(",", " ").replace("-", "−")
            dr.text((bx, yc + f_c.size + 8), vt, font=_jost(a.fuentes, 500, int(f_c.size * 1.9)),
                    fill=pal["texto"], anchor="lt")
            yc += int(f_c.size * 4.6)

    # atribución (la exigen las licencias), ajustada al ancho
    f_a = _jost(a.fuentes, 400, max(12, int(0.0075 * max(PW, PH))))
    atr = ("Relieve: Copernicus DEM GLO-30 © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH "
           "2014-2018, facilitado bajo COPERNICUS por la Unión Europea y la ESA. Fondo marino: GMRT, "
           "Ryan et al. (2009), CC BY 4.0. Tipografía: Jost, SIL OFL 1.1. Proyección geográfica, "
           f"sombreado desde el noroeste, relieve exagerado {ver['exag']:g}×. Obra artística: no apta "
           "para la navegación.")
    ancho_a = bw if lateral else bw * 0.58
    lineas, act = [], ""
    for pal_ in atr.split(" "):
        prueba = (act + " " + pal_).strip()
        if dr.textlength(prueba, font=f_a) > ancho_a:
            lineas.append(act)
            act = pal_
        else:
            act = prueba
    lineas.append(act)
    alto_a = len(lineas) * int(f_a.size * 1.35)
    em_t = int(0.085 * max(PW, PH)) if lateral else int(bh * 0.52)
    if lateral:
        ya = by + bh - em_t - 40 - alto_a - 30
        xa = bx
    else:
        ya = by + int(f_t.size * 1.08) + int(f_s.size * 2.4) + 6
        xa = bx
    for i, L in enumerate(lineas):
        dr.text((xa, ya + i * int(f_a.size * 1.35)), L, font=f_a, fill=pal["tenue"], anchor="la")

    # emblema y marca
    em = emblema(a.emblema, pal["texto"], em_t)
    f_m = _jost(a.fuentes, 500, int(0.0085 * max(PW, PH)))
    if lateral:
        ex, ey = bx, by + bh - em_t - 30
        pagina.paste(em, (ex - 6, ey), em)
        texto_espaciado(dr, (ex + em_t + 6, ey + em_t // 2), "ART GALÁPAGOS", f_m, pal["texto"],
                        esp=0.24, ancla="lm")
        dr.text((ex + em_t + 6, ey + em_t // 2 + f_m.size + 6), "Edición 2026", font=f_m,
                fill=pal["tenue"], anchor="lt")
    else:
        ex, ey = bx + bw - em_t, by + bh - em_t - 4
        pagina.paste(em, (ex, ey), em)
        texto_espaciado(dr, (ex - 14, ey + em_t // 2), "ART GALÁPAGOS", f_m, pal["texto"], esp=0.24,
                        ancla="rm")
        dr.text((ex - 14, ey + em_t // 2 + f_m.size + 6), "Edición 2026", font=f_m, fill=pal["tenue"],
                anchor="ra")
    return pagina, dict(segundos_luz=round(t_luz, 1), px=mw * mh, paso=paso)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, choices=list(VERSIONES))
    ap.add_argument("--cop", required=True)
    ap.add_argument("--gmrt", required=True)
    ap.add_argument("--fuentes", required=True)
    ap.add_argument("--emblema", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--nombre")
    a = ap.parse_args()
    t0 = time.time()
    img, info = componer(a.version, a)
    sal = Path(a.salida)
    sal.mkdir(parents=True, exist_ok=True)
    nombre = a.nombre or f"{a.version}.png"
    img.save(sal / nombre, optimize=True)
    info["segundos_total"] = round(time.time() - t0, 1)
    print(json.dumps(info))
