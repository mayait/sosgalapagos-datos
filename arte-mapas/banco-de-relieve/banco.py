# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Banco de pruebas del relieve «vintage» para volcanes de escudo.

    .venv/bin/python -I banco.py <hoja> [--px 1100] [--zonas isabela santa-cruz archipielago]

Hojas: tecnicas, exageracion, sol-altura, sol-direccion, sol-dureza, suavizado,
       batimetria, mezcla-cielo, final.

Todas las técnicas comparten la misma «piel» (papel antiguo + curvas sepia) y la
misma normalización de tono, para que la hoja compare la forma del relieve y no
la exposición. Blender (blender_pases.py) solo calcula la luz; aquí se combina.
"""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

AQUI = Path(__file__).resolve().parent
DATOS, REND = AQUI / "datos", AQUI / "render"
SALIDA = Path(os.environ.get("BANCO_SALIDA", AQUI / "salida"))
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
# un solo Blender a la vez en la Mac: hace cola en este candado
CANDADO = os.environ.get("BANCO_CANDADO", "/tmp/art-galapagos-blender.lock")
FUENTE = "/System/Library/Fonts/Supplemental/Georgia.ttf"
FUENTE_I = "/System/Library/Fonts/Supplemental/Georgia Italic.ttf"

# Línea base de cada zona (lo que no se barre en una hoja se queda así)
BASE = {
    "isabela":      dict(exag=4.0, az=315, el=25, disco=3.0, cielo=0.35),
    "santa-cruz":   dict(exag=4.0, az=315, el=25, disco=3.0, cielo=0.35),
    "archipielago": dict(exag=10.0, az=315, el=25, disco=3.0, cielo=0.35),
}

# Receta recomendada (ver LEEME.md). bump = % del modelo fino sobre uno de sigma 1,2 km.
RECETA = {
    "isla":         dict(zc="base_bump50", exag=4.0, az=315, el=25, disco=3.0, cielo=0.35,
                         curva=None, objetivo=(0.14, 0.64, 1.04), tinta=(0.32, 0.19, 0.11)),
    "archipielago": dict(zc="fusion-mar0.5_bump50", exag=5.0, az=315, el=25, disco=3.0, cielo=0.45,
                         curva=None, objetivo=(0.14, 0.64, 1.04), tinta=(0.32, 0.19, 0.11)),
}

# Colores de la piel (sRGB 0–1)
PAPEL = np.array([0.925, 0.878, 0.768])
MAR_LLANO = np.array([0.835, 0.845, 0.790])
MAR_HONDO = np.array([0.640, 0.690, 0.665])
SEPIA = np.array([0.43, 0.27, 0.15])
AZUL_ISOBATA = np.array([0.36, 0.43, 0.45])
TINTA_SOMBRA = np.array([0.33, 0.235, 0.175])   # las sombras van a sepia, no a gris


# ----------------------------------------------------------------- datos ----
def cargar(zona):
    d = np.load(DATOS / f"{zona}.npz")
    return json.loads(str(d["meta"])), d["cop"], d["gmrt"], d["tierra"]


def fundir_mar(cop, gmrt, tierra, kmpx, escala_mar=1.0, borde_km=1.0):
    """Copernicus en tierra + GMRT en el mar, con una rampa de `borde_km` desde la costa."""
    d_km = ndi.distance_transform_edt(~tierra) * kmpx
    f = np.clip(d_km / borde_km, 0, 1)
    f = f * f * (3 - 2 * f)
    mar = -2 + (np.minimum(gmrt, -2) + 2) * f
    return np.where(tierra, cop, mar * escala_mar).astype(np.float32)


def variante_z(zona, clave):
    """Rejillas de altura (metros) de cada variante. Devuelve la ruta .npy."""
    meta, cop, gmrt, tierra = cargar(zona)
    kmpx = meta["km_px"]
    ruta = REND / zona / f"z_{clave}.npy"
    if ruta.exists():
        return ruta
    ruta.parent.mkdir(parents=True, exist_ok=True)
    partes = clave.split("_")
    if zona == "archipielago":
        if partes[0] == "gmrt":                     # una sola fuente (GMRT) en tierra y mar
            z = gmrt.copy()
        elif partes[0] == "marplano":
            z = cop.copy()
        else:                                       # fusion[-mar0.4]
            esc = float(partes[0][len("fusion-mar"):]) if partes[0].startswith("fusion-mar") else 1.0
            z = fundir_mar(cop, gmrt, tierra, kmpx, esc)
    else:
        z = cop.copy()
    for p in partes[1:]:
        if p.startswith("s"):                       # suavizado gaussiano, sigma en metros
            sig = float(p[1:]) / 1000 / kmpx
            z = ndi.gaussian_filter(z, sig)
        elif p.startswith("bump"):                  # resolution bumping (Patterson)
            k = float(p[4:]) / 100                  # peso del modelo fino
            gen = ndi.gaussian_filter(z, 1.2 / kmpx)  # modelo general: sigma 1,2 km
            z = gen + k * (z - gen)
    np.save(ruta, z.astype(np.float32))
    return ruta


# ------------------------------------------------------------- Blender ----
def nombre_pase(zona, zc, exag, pase, px, az=None, el=None, disco=None):
    s = f"{zc}_x{exag:g}_{pase}_{px}"
    if pase == "sol":
        s += f"_az{az:g}_el{el:g}_d{disco:g}"
    return REND / zona / f"{s}.png"


def pedir(zona, pedidos):
    """pedidos: lista de dicts (zc, exag, pase, px, az, el, disco). Renderiza lo que falte."""
    meta = cargar(zona)[0]
    trab = []
    for q in pedidos:
        sal = nombre_pase(zona, **q)
        if sal.exists() or any(t["salida"] == str(sal) for t in trab):
            continue
        t = dict(z=str(variante_z(zona, q["zc"])), exag=q["exag"], pase=q["pase"], px=q["px"],
                 salida=str(sal), muestras=40 if q["pase"] == "sol" else 64)
        if q["pase"] == "sol":
            t.update(az=q["az"], el=q["el"], disco=q["disco"])
        trab.append(t)
    if not trab:
        return
    trab.sort(key=lambda t: (t["z"], t["exag"]))
    f = REND / zona / f"trabajos_{hashlib.md5(json.dumps(trab).encode()).hexdigest()[:8]}.json"
    f.write_text(json.dumps(dict(meta=meta, trabajos=trab)))
    print(f"[blender] {zona}: {len(trab)} pases", flush=True)
    subprocess.run(["/usr/bin/lockf", "-k", CANDADO, "nice", "-n", "10", BLENDER, "-b", "--factory-startup", "-t", "4",
                    "-P", str(AQUI / "blender_pases.py"), "--", str(f)],
                   check=True, stdout=subprocess.DEVNULL)


def leer_pase(ruta):
    return np.asarray(Image.open(ruta), dtype=np.float32) / 65535.0


# --------------------------------------------------------- sombreados ----
def visible(meta, a):
    return a[meta["pad_y"]:meta["ny"] - meta["pad_y"], meta["pad_x"]:meta["nx"] - meta["pad_x"]]


def a_tamano(a, shape):
    zy, zx = shape[0] / a.shape[0], shape[1] / a.shape[1]
    return ndi.zoom(a, (zy, zx), order=1, mode="nearest")[:shape[0], :shape[1]]


def gradiente(z, kmpx, exag):
    """Pendientes este y norte (adimensionales) con el operador de Horn."""
    zz = z * exag / (kmpx * 1000)
    gx = ndi.correlate(zz, np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]) / 8.0, mode="nearest")
    gy = ndi.correlate(zz, np.array([[1, 2, 1], [0, 0, 0], [-1, -2, -1]]) / 8.0, mode="nearest")
    return gx, gy  # gx: sube hacia el este; gy: sube hacia el norte


def sombreado(z, kmpx, exag, az, el):
    gx, gy = gradiente(z, kmpx, exag)
    a, e = np.radians(az), np.radians(el)
    lx, ly, lz = np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)
    return np.clip((-gx * lx - gy * ly + lz) / np.sqrt(1 + gx * gx + gy * gy), 0, 1)


def multidireccional(z, kmpx, exag, el=45):
    """El sombreado multidireccional de gdaldem (-multidirectional): 225, 270, 315 y 360°,
    cada uno pesado por cuánto mira la pendiente hacia esa dirección."""
    gx, gy = gradiente(z, kmpx, exag)
    num = np.zeros_like(z)
    den = np.zeros_like(z)
    for az in (225, 270, 315, 360):
        a = np.radians(az)
        w = (gx * np.sin(a) + gy * np.cos(a)) ** 2
        num += w * sombreado(z, kmpx, exag, az, el)
        den += w
    plano = np.sin(np.radians(el))
    return np.where(den > 1e-12, num / np.maximum(den, 1e-12), plano)


def sombreado_textura(z, alfa=0.5):
    """«Texture shading» de Leland Brown: laplaciano fraccionario por FFT (|k|^alfa).
    Crestas claras, valles oscuros, sin dirección de luz."""
    ny, nx = z.shape
    zp = np.pad(z - z.mean(), ((0, ny), (0, nx)), mode="symmetric")   # espejo: sin costuras
    ky = np.fft.fftfreq(zp.shape[0])[:, None]
    kx = np.fft.rfftfreq(zp.shape[1])[None, :]
    k = np.sqrt(kx * kx + ky * ky)
    t = np.fft.irfft2(np.fft.rfft2(zp) * k ** alfa, s=zp.shape)[:ny, :nx]
    return t.astype(np.float32)


def normalizar(s, mascara, objetivo=(0.30, 0.80, 1.0)):
    """Lleva los percentiles 5, 50 y 95 de la tierra a valores fijos (tramos lineales).
    Así todas las técnicas salen con la misma «exposición»."""
    p5, p50, p95 = np.percentile(s[mascara], [5, 50, 95])
    lo, me, hi = objetivo
    abajo = me + (s - p50) * (me - lo) / max(p50 - p5, 1e-6)
    arriba = me + (s - p50) * (hi - me) / max(p95 - p50, 1e-6)
    return np.clip(np.where(s < p50, abajo, arriba), 0.0, 1.06)


# --------------------------------------------------------------- piel ----
def curvas(z, intervalo, ancho_px):
    """Alfa de curvas de nivel antialiasadas: distancia en píxeles a la curva más cercana."""
    gy, gx = np.gradient(z)
    g = np.hypot(gx, gy) + 1e-6
    fr = z / intervalo
    d = np.abs(((fr + 0.5) % 1.0) - 0.5) * intervalo / g
    return np.clip(1.0 - d / ancho_px, 0, 1) * (g * 1.0 < intervalo * 0.9)   # sin manchas en acantilados


def piel(meta, zvis, tierra_vis, shape, px_ref=1100):
    """Papel + mar + curvas sepia + isobatas. Devuelve (rgb, máscara de tierra) al tamaño `shape`."""
    z = a_tamano(zvis, shape)
    tierra = a_tamano(tierra_vis.astype(np.float32), shape) > 0.5
    esc = shape[0] / px_ref if shape[0] > shape[1] else shape[1] / px_ref
    rgb = np.empty(shape + (3,), np.float32)
    rgb[:] = PAPEL
    if meta["mar"] == "gmrt":
        f = np.clip(-z / 3500.0, 0, 1)[..., None] ** 0.7
        mar = MAR_LLANO * (1 - f) + MAR_HONDO * f
    else:
        mar = np.broadcast_to(MAR_LLANO, rgb.shape)
    rgb = np.where(tierra[..., None], rgb, mar)
    # grano de papel (semilla fija: igual en todas las pruebas)
    rng = np.random.default_rng(7)
    grano = ndi.gaussian_filter(rng.standard_normal(shape), 0.8) * 0.025 \
        + ndi.gaussian_filter(rng.standard_normal(shape), 60 * esc) * 0.6
    rgb *= (1 + grano)[..., None]
    zt = np.where(tierra, z, 0)
    a = curvas(zt, meta["curvas"], 0.55 * esc) * 0.40 * tierra
    am = curvas(zt, meta["curvas"] * meta["maestra"], 0.9 * esc) * 0.60 * tierra
    a = np.maximum(a, am)
    rgb = rgb * (1 - a[..., None]) + SEPIA * a[..., None]
    if meta.get("isobatas"):
        zm = np.where(tierra, 0, z)
        ai = curvas(zm, meta["isobatas"], 0.5 * esc) * 0.35 * (~tierra) * (z < -60)
        rgb = rgb * (1 - ai[..., None]) + AZUL_ISOBATA * ai[..., None]
    # costa: borde de la máscara, más firme
    m = ndi.gaussian_filter(tierra.astype(np.float32), 0.8 * esc)
    ac = np.clip(1 - np.abs(m - 0.5) / 0.22, 0, 1) * 0.75
    rgb = rgb * (1 - ac[..., None]) + SEPIA * 0.8 * ac[..., None]
    return np.clip(rgb, 0, 1), tierra


def aplicar_luz(rgb, s, tinta=TINTA_SOMBRA):
    """Multiplica la piel por la luz; las sombras se tiñen de sepia, las luces aclaran apenas."""
    s = s[..., None]
    tinta = np.asarray(tinta)
    sombra = tinta + (1 - tinta) * np.clip(s, 0, 1)
    out = rgb * sombra
    out = out + (1 - out) * np.clip(s - 1, 0, 1) * 1.5
    return np.clip(out, 0, 1)


def guardar(rgb, ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(rgb, 0, 1) ** (1 / 1.0) * 255 + 0.5).astype(np.uint8)).save(ruta)
    return ruta


# ------------------------------------------------- receta de un cuadro ----
def cuadro(zona, px, tecnica="b", zc="base", **kw):
    """Un cuadro de prueba. tecnica: a (solo sol), b (sol + cielo), c (multidireccional),
    c1 (sombreado clásico 315/45), d (textura sola), dc (textura + c), db (textura + b),
    k (solo cielo)."""
    p = dict(BASE[zona], **kw)
    meta, cop, gmrt, tierra = cargar(zona)
    kmpx = meta["km_px"]
    z = np.load(variante_z(zona, zc))
    zvis, tvis = visible(meta, z), visible(meta, tierra)
    if zona == "archipielago" and zc != "marplano":
        tvis_luz = np.ones_like(tvis)     # la luz del mar también cuenta
    else:
        tvis_luz = tvis
    usa_blender = tecnica in ("a", "b", "db", "k")
    if usa_blender:
        ped = [dict(zc=zc, exag=p["exag"], pase="sol", px=px, az=p["az"], el=p["el"], disco=p["disco"]),
               dict(zc=zc, exag=p["exag"], pase="cielo", px=px)]
        pedir(zona, ped)
        sol = leer_pase(nombre_pase(zona, **ped[0]))
        cie = leer_pase(nombre_pase(zona, **ped[1]))
        shape = sol.shape
    else:
        vx, vy = zvis.shape[1], zvis.shape[0]
        shape = (int(round(px * vy / vx)), px) if vx >= vy else (px, int(round(px * vx / vy)))
    rgb, msk = piel(meta, zvis, tvis, shape)
    mluz = a_tamano(tvis_luz.astype(np.float32), shape) > 0.5
    if usa_blender:
        sn = sol / np.median(sol[mluz])
        cn = cie / np.median(cie[mluz])
        if tecnica == "a":
            s = sn
        elif tecnica == "k":
            s = cn
        else:
            s = (1 - p["cielo"]) * sn + p["cielo"] * cn
    if tecnica in ("c", "dc"):
        s = a_tamano(visible(meta, multidireccional(z, kmpx, p["exag"], p.get("el_c", 45))), shape)
    if tecnica == "c1":
        s = a_tamano(visible(meta, sombreado(z, kmpx, p["exag"], 315, 45)), shape)
    if tecnica in ("d", "dc", "db"):
        t = a_tamano(visible(meta, sombreado_textura(z, p.get("alfa", 0.5))), shape)
        tn = normalizar(t, mluz)
        if tecnica == "d":
            s = t
        else:
            s = (1 - p.get("peso_textura", 0.4)) * normalizar(s, mluz) + p.get("peso_textura", 0.4) * tn
    if p.get("curva") and usa_blender and tecnica != "db":
        # curva fija (receta): mediana de la tierra -> 0,86 y gamma > 1 para hundir las sombras
        s = np.clip(p.get("brillo", 0.86) * np.clip(s, 0, 1.4) ** p["curva"], 0, 1.06)
    else:
        s = normalizar(s, mluz, p.get("objetivo", (0.30, 0.80, 1.0)))
    if meta["mar"] != "gmrt" or zc == "marplano":
        # mar llano: queda claro y solo guarda las sombras arrojadas por la costa
        mar = ~msk
        s = np.where(msk, s, np.clip(s / max(np.median(s[mar]), 1e-3), 0, 1) * 0.92) if mar.any() else s
    return aplicar_luz(rgb, s, p.get("tinta", TINTA_SOMBRA))


# --------------------------------------------------------- hoja de contacto ----
def hoja(titulo, subtitulo, celdas, ruta, ancho_celda=820, columnas=4):
    """celdas: lista de (imagen rgb float, rótulo, subrótulo)."""
    fT = ImageFont.truetype(FUENTE, 46)
    fS = ImageFont.truetype(FUENTE_I, 24)
    fR = ImageFont.truetype(FUENTE, 26)
    fr = ImageFont.truetype(FUENTE_I, 20)
    ims = []
    for img, r1, r2 in celdas:
        im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
        h = int(im.height * ancho_celda / im.width)
        ims.append((im.resize((ancho_celda, h), Image.LANCZOS), r1, r2))
    alto_celda = max(i[0].height for i in ims)
    col = min(columnas, len(ims))
    filas = (len(ims) + col - 1) // col
    m, pie = 40, 78
    W = col * ancho_celda + (col + 1) * m
    H = 150 + filas * (alto_celda + pie + m) + 40
    lienzo = Image.new("RGB", (W, H), (246, 242, 233))
    dr = ImageDraw.Draw(lienzo)
    dr.text((m, 30), titulo, font=fT, fill=(60, 40, 25))
    dr.text((m, 92), subtitulo, font=fS, fill=(100, 80, 60))
    for i, (im, r1, r2) in enumerate(ims):
        x = m + (i % col) * (ancho_celda + m)
        y = 150 + (i // col) * (alto_celda + pie + m)
        lienzo.paste(im, (x, y))
        dr.rectangle([x - 1, y - 1, x + im.width, y + im.height], outline=(150, 130, 110))
        dr.text((x, y + im.height + 10), r1, font=fR, fill=(50, 35, 20))
        dr.text((x, y + im.height + 42), r2, font=fr, fill=(110, 90, 70))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lienzo.save(ruta, optimize=True)
    print("HOJA", ruta, flush=True)
    return ruta


def recorte(img, zona, frac):
    """Recorte de detalle (fracciones x0, y0, x1, y1 del cuadro)."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = frac
    return img[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


DETALLE = {  # una caldera o un escarpe para mirar de cerca
    "isabela": (0.30, 0.52, 0.80, 0.95),       # Sierra Negra
    "santa-cruz": (0.25, 0.25, 0.75, 0.75),    # tierras altas y conos
    "archipielago": (0.12, 0.25, 0.55, 0.60),  # Isabela y Fernandina
}


# ------------------------------------------------------------------ hojas ----
def rot_base(zona, **kw):
    p = dict(BASE[zona], **kw)
    return f"exag. {p['exag']:g}× · sol {p['az']:g}°/{p['el']:g}° · disco {p['disco']:g}°"


def h_tecnicas(zona, px):
    b = BASE[zona]
    c = [
        (cuadro(zona, px, "a"), "(a) Blender: solo sol bajo", rot_base(zona)),
        (cuadro(zona, px, "b"), "(b) Blender: sol + cielo (oclusión)", rot_base(zona) + f" · cielo {b['cielo']:.0%}"),
        (cuadro(zona, px, "c1"), "(c0) SIG clásico 315°/45°", f"una luz · exag. {b['exag']:g}×"),
        (cuadro(zona, px, "c"), "(c) SIG multidireccional (gdaldem)", f"225-270-315-360° · 45° · exag. {b['exag']:g}×"),
        (cuadro(zona, px, "d"), "(d) Texture shading sola (Brown)", "alfa 0,5 · sin luz"),
        (cuadro(zona, px, "dc"), "(d+c) Textura + multidireccional", "40 % textura"),
        (cuadro(zona, px, "db"), "(d+b) Textura + Blender sol+cielo", "40 % textura"),
        (cuadro(zona, px, "b", zc="base_bump35"), "(e) Resolution bumping + (b)", "35 % del modelo fino sobre uno de σ 1,2 km"),
    ]
    meta = cargar(zona)[0]
    hoja(f"Banco de relieve · técnicas · {meta['nombre']}",
         "Misma piel, mismo encuadre, misma exposición (percentiles 5-50-95 igualados). "
         "(f) rayshader no se probó: R no está en esta Mac.",
         c, SALIDA / f"hoja-tecnicas-{zona}.png")
    return c


def barrido(zona, px, titulo, nota, variantes, tecnica="b", archivo=None):
    """variantes: lista de (kw, rótulo). Fila de arriba: cuadro entero; fila de abajo: detalle."""
    meta = cargar(zona)[0]
    enteros, detalles = [], []
    for kw, rot in variantes:
        kw = dict(kw)
        t = kw.pop("tecnica", tecnica)
        img = cuadro(zona, px, t, **kw)
        sub = rot_base(zona, **{k: v for k, v in kw.items() if k in BASE[zona]})
        if "zc" in kw:
            sub += f" · {kw['zc']}"
        enteros.append((img, rot, sub))
        detalles.append((recorte(img, zona, DETALLE[zona]), rot + " · detalle", ""))
    n = len(enteros)
    hoja(f"Banco de relieve · {titulo} · {meta['nombre']}", nota, enteros + detalles,
         SALIDA / f"hoja-{archivo or titulo}-{zona}.png", columnas=n, ancho_celda=min(820, 3300 // n))


EXAGS = {"isabela": [1.5, 3, 5, 8], "santa-cruz": [1.5, 3, 5, 8], "archipielago": [3, 5, 8, 12, 20]}


def h_exageracion(zona, px):
    barrido(zona, px, "exageración vertical", "Técnica (b), sol 315°/25°, disco 3°, cielo 35 %.",
            [(dict(exag=e), f"exag. {e:g}×") for e in EXAGS[zona]], archivo="exageracion")


def h_sol_altura(zona, px):
    barrido(zona, px, "altura del sol", "Técnica (b). Cuanto más bajo, más largas las sombras arrojadas.",
            [(dict(el=e), f"sol a {e}°") for e in (15, 25, 40, 55)], archivo="sol-altura")


def h_sol_direccion(zona, px):
    barrido(zona, px, "dirección del sol", "Técnica (b). 315° (NO) es la convención; con luz del sur el relieve se invierte a la vista.",
            [(dict(az=a), f"sol desde {a}°") for a in (270, 315, 340, 20)], archivo="sol-direccion")


def h_sol_dureza(zona, px):
    barrido(zona, px, "dureza de la sombra", "Técnica (b). Disco = tamaño aparente del sol: chico = sombra de borde duro.",
            [(dict(disco=d), f"disco {d:g}°") for d in (0.5, 3, 8, 16)], archivo="sol-dureza")


def h_suavizado(zona, px):
    barrido(zona, px, "suavizado del modelo", "Técnica (b). sN = gaussiano de N m; bumpK = resolution bumping, K % del modelo fino sobre σ 1,2 km.",
            [(dict(zc=z), r) for z, r in (("base", "sin suavizar"), ("base_s60", "σ 60 m"), ("base_s150", "σ 150 m"),
                                          ("base_bump50", "bumping 50 %"), ("base_bump25", "bumping 25 %"))],
            archivo="suavizado")


def h_mezcla_cielo(zona, px):
    barrido(zona, px, "luz de cielo", "Mismo par de pases; solo cambia el peso del cielo (oclusión ambiental) frente al sol.",
            [(dict(cielo=c, tecnica="a" if c == 0 else ("k" if c == 1 else "b")), f"cielo {c:.0%}") for c in (0, 0.2, 0.35, 0.55, 1.0)],
            archivo="mezcla-cielo")


def h_batimetria(zona, px):
    if zona != "archipielago":
        return
    barrido(zona, px, "fondo marino", "Técnica (b), exag. 10×. fusion = Copernicus en tierra + GMRT en el mar (rampa de 1 km en la costa).",
            [(dict(zc=z), r) for z, r in (("base", "misma exag. que la tierra"), ("fusion-mar0.5", "mar a la mitad"),
                                          ("fusion-mar0.25", "mar a un cuarto"), ("gmrt", "solo GMRT (una fuente)"),
                                          ("marplano", "mar plano, sin relieve"))], archivo="batimetria")


def h_drama(zona, px):
    """Hoja 3: la receta candidata y sus vecinos, con sombras más hondas."""
    r = dict(RECETA["archipielago" if zona == "archipielago" else "isla"])
    zc0 = r.pop("zc")
    if zona == "archipielago":
        var = [
            (dict(r, zc=zc0), "RECETA · exag. 14×, mar a la mitad"),
            (dict(r, zc=zc0, exag=20.0), "exag. 20×"),
            (dict(r, zc="base_bump50"), "mar a la misma exag."),
            (dict(r, zc=zc0, el=15), "sol a 15°"),
        ]
    else:
        var = [
            (dict(r, zc="base", exag=4.0, el=25, disco=3.0, cielo=0.35, curva=None, tinta=TINTA_SOMBRA),
             "antes: (b) sin bumping, tono suave"),
            (dict(r, zc=zc0), "RECETA · bump 50 %, exag. 6×, sol 20°"),
            (dict(r, zc=zc0, exag=9.0), "exag. 9×"),
            (dict(r, zc=zc0, el=15), "sol a 15°"),
            (dict(r, zc="base_bump35"), "bump 35 %"),
        ]
    barrido(zona, px, "receta con dramatismo",
            "Técnica (b) sobre modelo con resolution bumping; curva fija gamma 1,5 y sombra rojiza "
            "en vez de percentiles igualados. Abajo, detalle.", var, archivo="drama")


def h_drama2(zona, px):
    """Hoja 4: la hoja 3 se pasó (6× tapa los flancos con sombra plana). Exageración
    moderada, más cielo para que la sombra arrojada conserve forma, gamma 1,3."""
    r = dict(zc="base_bump50", az=315, disco=3.0, cielo=0.35, curva=1.3, brillo=0.82,
             tinta=(0.32, 0.19, 0.11))
    var = [(dict(r, exag=3.0, el=25), "exag. 3×, sol 25°"),
           (dict(r, exag=4.0, el=25), "exag. 4×, sol 25°"),
           (dict(r, exag=4.0, el=32), "exag. 4×, sol 32°"),
           (dict(r, exag=3.0, el=20, cielo=0.45), "exag. 3×, sol 20°, cielo 45 %"),
           (dict(r, exag=4.0, el=25, disco=8.0), "exag. 4×, sol 25°, disco 8°")]
    if zona == "archipielago":
        r.update(zc="fusion-mar0.5_bump50", cielo=0.45)
        var = [(dict(r, exag=3.0, el=25), "exag. 3×, mar a la mitad"),
               (dict(r, exag=5.0, el=25), "exag. 5×, mar a la mitad"),
               (dict(r, exag=8.0, el=25), "exag. 8×, mar a la mitad"),
               (dict(r, exag=5.0, el=25, zc="fusion-mar0.25_bump50"), "exag. 5×, mar a un cuarto"),
               (dict(r, exag=5.0, el=25, zc="base_bump50"), "exag. 5×, mar entero")]
    barrido(zona, px, "receta moderada", "bump 50 %, cielo 35 %, curva gamma 1,3 (mediana 0,82), sombra rojiza.",
            var, archivo="drama2")


def h_tono(zona, px):
    """Hoja 5: misma luz que la hoja 4 (sin renders nuevos), tono más contrastado.
    objetivo = valores de los percentiles 5-50-95 de la tierra."""
    r = dict(zc="base_bump50", az=315, disco=3.0, cielo=0.35, curva=None, tinta=(0.32, 0.19, 0.11))
    ex = 4.0
    if zona == "archipielago":
        r.update(zc="fusion-mar0.5_bump50", cielo=0.45)
        ex = 5.0
    var = [(dict(r, exag=ex, el=25, objetivo=(0.30, 0.80, 1.0)), "tono suave (5-50-95 → 0,30-0,80-1,00)"),
           (dict(r, exag=ex, el=25, objetivo=(0.22, 0.70, 1.02)), "tono medio (0,22-0,70-1,02)"),
           (dict(r, exag=ex, el=25, objetivo=(0.14, 0.64, 1.04)), "tono fuerte (0,14-0,64-1,04)"),
           (dict(r, exag=ex, el=25, objetivo=(0.08, 0.58, 1.05)), "tono muy fuerte (0,08-0,58-1,05)"),
           (dict(r, exag=3.0, el=20, cielo=0.45, objetivo=(0.14, 0.64, 1.04)), "exag. 3×, sol 20°, tono fuerte")]
    barrido(zona, px, "tono", "La luz sale de los mismos pases; solo cambia la curva de tono. bump 50 %, sol 315°.",
            var, archivo="tono")


def h_final(zona, px):
    """Vista previa con la receta (v1 Isabela, v2 Santa Cruz, v3 archipiélago)."""
    r = dict(RECETA["archipielago" if zona == "archipielago" else "isla"])
    img = cuadro(zona, px, "b", **r)
    n = {"isabela": "v1", "santa-cruz": "v2", "archipielago": "v3"}[zona]
    guardar(img, SALIDA / f"{n}-receta-{zona}.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("hoja")
    ap.add_argument("--px", type=int, default=1100)
    ap.add_argument("--zonas", nargs="*", default=["santa-cruz", "isabela", "archipielago"])
    a = ap.parse_args()
    for zona in a.zonas:
        globals()["h_" + a.hoja.replace("-", "_")](zona, a.px)
