# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""«Carta altimétrica y batimétrica del archipiélago de Galápagos»: lámina vertical de 600 × 800 mm.

Relieve continuo de tierra y fondo marino renderizado en Blender (luz rasante del noroeste),
tintas hipsométricas y batimétricas de litografía antigua, papel envejecido, y encima, en
vectores: marco graduado, retícula, toponimia y cartela. Pieza decorativa de Art Galápagos:
no sirve para navegar ni es un dato oficial.

Uso (desde esta carpeta):
    .venv/bin/python -I terreno.py descargar
    .venv/bin/python -I batimetrico.py --ppp 100            # borrador
    .venv/bin/python -I batimetrico.py --ppp 300 --final    # 600 × 800 mm: PDF, TIFF, JPEG, 16 bits
    .venv/bin/python -I batimetrico.py --ppp 300 --final --pagina A   # lo mismo en A1 y en A0
"""
import argparse
import json
import math
import pathlib
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # con «python -I» no entra sola
import terreno  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
AQUI = pathlib.Path(__file__).resolve().parent
TRAB = terreno.DESC / "trabajo"
FUENTES = terreno.DESC / "fuentes"
SALIDA = AQUI / "salida" / "batimetrico-vintage"

# ───────────────────────── página (mm) ─────────────────────────
PAG_W, PAG_H = 600.0, 800.0
VX0, VY0, VW, VH = 40.0, 40.0, 520.0, 720.0          # ventana del mapa (desde arriba-izquierda)
ESCALA = 800_000
LON_C, LAT_C = -90.62, -0.10
ANCHO_GRADOS = math.degrees(VW / 1000.0 * ESCALA / terreno.R_TIERRA)
EXAG = 5.0                     # fondo marino
EXAG_TIERRA = 12.0             # las islas, para que su relieve pese lo mismo que el del fondo
SOL_AZ, SOL_ALT = 315.0, 25.0

# ───────────────────────── tintas ─────────────────────────
# (desde, color sRGB). Tierra en metros de altitud; mar en metros de profundidad.
TIERRA = [(0, (224, 200, 146)), (100, (216, 182, 120)), (300, (204, 160, 98)), (600, (186, 135, 80)),
          (900, (164, 110, 66)), (1200, (139, 87, 54)), (1500, (113, 68, 46))]
MAR = [(0, (216, 216, 184)), (200, (205, 209, 177)), (500, (191, 199, 168)), (1000, (175, 186, 158)),
       (1500, (159, 172, 148)), (2000, (142, 157, 138)), (2500, (125, 141, 127)), (3000, (109, 125, 116)),
       (3500, (94, 109, 105))]
PAPEL = (238, 228, 200)
TINTA = (58, 42, 28)            # sepia de los textos y las líneas
SOMBRA = (62, 52, 44)           # hacia dónde se van las sombras
LUZ = (252, 246, 226)           # hacia dónde se van las luces

# Cartela: caja en mm de página (x, y desde arriba, ancho, alto)
CARTELA = (52.0, 540.0, 146.0, 208.0)
PAGINA = "600x800mm"


def pagina_a1():
    """Pasa la página a A1 (594 × 841 mm) sin tocar la ventana del mapa ni la escala: solo cambian
    los márgenes de papel. De esta página sale también el A0, ampliándola."""
    global PAG_W, PAG_H, VX0, VY0, CARTELA, PAGINA
    dx, dy = (594.0 - VW) / 2 - VX0, 50.0 - VY0
    PAG_W, PAG_H, VX0, VY0 = 594.0, 841.0, VX0 + dx, VY0 + dy
    CARTELA = (CARTELA[0] + dx, CARTELA[1] + dy, CARTELA[2], CARTELA[3])
    PAGINA = "A1"

# ───────────────────────── toponimia ─────────────────────────
# (texto, lon, lat, estilo, opciones). Estilos: isla1, isla2, isla3, volcan, mar, oceano, fondo, puerto.
NOMBRES = [
    ("ISABELA", -90.96, -1.165, "isla1", {}),
    ("FERNANDINA", -91.56, -0.56, "isla2", {}),
    ("SANTIAGO", -90.77, -0.118, "isla2", {}),
    ("SANTA CRUZ", -90.37, -0.845, "isla2", {}),
    ("SAN CRISTÓBAL", -89.40, -1.02, "isla2", {}),
    ("FLOREANA", -90.43, -1.395, "isla3", {}),
    ("ESPAÑOLA", -89.68, -1.44, "isla3", {}),
    ("MARCHENA", -90.47, 0.425, "isla3", {}),
    ("PINTA", -90.75, 0.69, "isla3", {}),
    ("GENOVESA", -89.955, 0.385, "isla3", {}),
    ("SANTA FE", -90.06, -0.875, "isla3", {}),
    ("Pinzón", -90.665, -0.665, "islote", {}),
    ("Baltra", -90.235, -0.415, "islote", {}),
    ("Rábida", -90.71, -0.455, "islote", {}),
    ("WOLF", -91.815, 1.44, "isla3", {}),
    ("DARWIN", -92.003, 1.735, "isla3", {}),
    ("Roca Redonda", -91.625, 0.31, "islote", {}),
    # volcanes y cumbres con cota (m)
    ("V. Wolf", -91.35, 0.02, "volcan", {"cota": 1707}),
    ("V. Ecuador", -91.55, -0.02, "volcan", {"cota": 790, "lado": "o"}),
    ("V. Darwin", -91.285, -0.185, "volcan", {"cota": 1330}),
    ("V. Alcedo", -91.12, -0.435, "volcan", {"cota": 1130}),
    ("V. Sierra Negra", -91.13, -0.81, "volcan", {"cota": 1124}),
    ("Cerro Azul", -91.415, -0.915, "volcan", {"cota": 1640, "lado": "o"}),
    ("La Cumbre", -91.55, -0.37, "volcan", {"cota": 1476, "lado": "o"}),
    ("Co. Crocker", -90.327, -0.642, "volcan", {"cota": 864}),
    ("Co. San Joaquín", -89.51, -0.895, "volcan", {"cota": 730, "lado": "ne"}),
    ("Co. Pajas", -90.455, -1.305, "volcan", {"cota": 640, "lado": "ne"}),
    # puertos
    ("Pto. Ayora", -90.312, -0.743, "puerto", {}),
    ("Pto. Baquerizo Moreno", -89.615, -0.902, "puerto", {"lado": "o"}),
    ("Pto. Villamil", -90.965, -0.957, "puerto", {"lado": "s"}),
    ("Pto. Velasco Ibarra", -90.488, -1.275, "puerto", {"lado": "o"}),
    # mar
    ("Canal Bolívar", -91.40, -0.27, "mar", {"rot": 58}),
    ("Bahía Elizabeth", -91.20, -0.60, "mar", {}),
    ("O C É A N O   P A C Í F I C O", -90.05, -2.36, "oceano", {}),
    ("PLATAFORMA DE GALÁPAGOS", -90.05, -0.20, "fondo", {"rot": -16}),
    ("DORSAL DE GALÁPAGOS", -89.55, 0.965, "fondo", {"rot": -3.5}),
    ("Falla transformante", -90.72, 1.52, "mar", {"rot": -84}),
    ("Lineamiento Wolf–Darwin", -91.55, 1.33, "mar", {"rot": 52}),
    ("DORSAL DE CARNEGIE", -89.25, -1.86, "fondo", {"rot": -8}),
]


def mm_a_px(mm, ppp):
    return int(round(mm / 25.4 * ppp))


def marco_de(ppp):
    return terreno.Marco(LON_C, LAT_C, ANCHO_GRADOS, VH / VW, mm_a_px(VW, ppp))


# ───────────────────────── relieve en Blender ─────────────────────────
def renderizar(z, marco, ppp, muestras, malla_max, etiqueta):
    """Devuelve los pases (sol, cielo) al tamaño de la ventana."""
    TRAB.mkdir(parents=True, exist_ok=True)
    base = TRAB / f"bati_{etiqueta}"
    if not (pathlib.Path(str(base) + "_cielo.npy")).exists():
        f = max(1.0, marco.nx / malla_max)
        zm = z if f == 1.0 else ndi.zoom(ndi.gaussian_filter(z, 0.35 * f), 1.0 / f, order=1)
        # «resolution bumping» en tierra (receta del banco de relieve): la forma general pesa el doble
        # que la rugosidad de lava y bosque del modelo de 30 m, y el volcán se lee como volcán
        px_km = marco.ancho_km / zm.shape[1]
        g = ndi.gaussian_filter(zm, 1.2 / px_km)
        zm = np.where(zm > 0, np.maximum(g + 0.5 * (zm - g), 0.5) * (EXAG_TIERRA / EXAG), zm)
        np.save(str(base) + "_z.npy", zm.astype(np.float32))
        par = dict(z=str(base) + "_z.npy", ancho_km=marco.ancho_km, exageracion=EXAG, px_x=marco.nx,
                   sol_azimut=SOL_AZ, sol_altura=SOL_ALT, sol_blando=3.0, muestras=muestras, salida=str(base))
        terreno.blender(AQUI / "batimetrico_blender.py", par)
    sol = np.load(str(base) + "_sol.npy")
    cielo = np.load(str(base) + "_cielo.npy")
    if sol.shape != z.shape:   # por redondeo puede diferir una fila
        sol = np.asarray(Image.fromarray(sol).resize(z.shape[::-1], Image.BILINEAR))
        cielo = np.asarray(Image.fromarray(cielo).resize(z.shape[::-1], Image.BILINEAR))
    return sol, cielo


# ───────────────────────── tintas y sombreado ─────────────────────────
def a_lineal(c):
    c = np.asarray(c, np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def a_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def tintas(z, tierra, ppp):
    """Imagen lineal (ny, nx, 3) con las tintas por clases, con el corte apenas difuminado."""
    ny, nx = z.shape
    img = np.empty((ny, nx, 3), np.float32)
    cortes_t = np.array([c for c, _ in TIERRA[1:]], np.float32)
    cortes_m = np.array([c for c, _ in MAR[1:]], np.float32)
    col_t = a_lineal([c for _, c in TIERRA])
    col_m = a_lineal([c for _, c in MAR])
    es_tierra = tierra >= 0.5
    clase_t = np.digitize(z, cortes_t)
    clase_m = np.digitize(-z, cortes_m)
    for k in range(3):
        img[..., k] = np.where(es_tierra, col_t[clase_t, k], col_m[clase_m, k])
    s = 0.9 * ppp / 300.0
    for k in range(3):
        img[..., k] = ndi.gaussian_filter(img[..., k], s)
    return img


def detalle(z, px_m):
    """Sombreado fino (coladas, conos, quebradas): la parte del relieve más menuda que la malla,
    como luz del noroeste sobre el relieve sin su forma general. ≈ 0 en lo liso."""
    def luz(a, ex):
        gy, gx = np.gradient(a, px_m)
        gx, gy = gx * ex, gy * ex
        az, el = math.radians(SOL_AZ), math.radians(45.0)
        lx, ly, lz = math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)
        return (-gx * lx + gy * ly + lz) / np.sqrt(gx * gx + gy * gy + 1)      # fila 0 = norte
    ex = np.where(z > 0, EXAG_TIERRA, EXAG).astype(np.float32)
    return (luz(z, ex) - luz(ndi.gaussian_filter(z, 2500.0 / px_m), ex)).astype(np.float32)


def sombrear(img, sol, cielo, tierra, fino=None):
    """Tinta × luz, con la receta del banco de relieve: sol rasante (55 %) + cielo (45 %), cada pase
    dividido por su mediana, curva de tono por percentiles y sombra sepia rojiza. La curva se ajusta
    por separado en tierra y en mar, para que las islas tengan la misma fuerza que el fondo."""
    t = tierra >= 0.5
    luz = np.empty(sol.shape, np.float32)
    for mascara, tonos in ((t, (0.12, 0.66, 1.12)), (~t, (0.30, 0.86, 1.10))):
        if not mascara.any():
            continue
        l = 0.55 * sol / np.median(sol[mascara]) + 0.45 * cielo / np.median(cielo[mascara])
        if fino is not None:
            l = l * (1 + 0.22 * np.clip(fino, -0.6, 0.6))
        p5, p50, p95 = np.percentile(l[mascara][::7], (5, 50, 95))
        curva = np.interp(l, [0.0, p5, p50, p95, p95 + 2 * (p95 - p50)], [0.0, *tonos, tonos[2] + 0.12])
        luz[mascara] = curva[mascara]
    luz = ndi.gaussian_filter(luz, 0.6)[..., None]
    som = np.array((0.32, 0.19, 0.11), np.float32)                     # sepia rojizo
    res = img * (som + (1 - som) * np.clip(luz, 0, 1))
    claro = np.clip(luz - 1.0, 0, 1) * 1.6
    return res * (1 - claro) + a_lineal(LUZ) * claro


# ───────────────────────── papel ─────────────────────────
def papel(ny, nx, ppp, semilla=7):
    """Textura de papel (multiplicativa, ≈ 1) y manchas de edad, sin exagerar."""
    g = np.random.default_rng(semilla)
    e = ppp / 300.0

    def ruido(escala_px, fuerza):
        h, w = max(8, int(ny / escala_px) + 2), max(8, int(nx / escala_px) + 2)
        r = g.standard_normal((h, w)).astype(np.float32)
        r = ndi.zoom(r, (ny / h, nx / w), order=3)[:ny, :nx]
        r = np.pad(r, ((0, ny - r.shape[0]), (0, nx - r.shape[1])), mode="edge")
        return r * fuerza

    t = np.ones((ny, nx), np.float32)
    t += ruido(900 * e, 0.018) + ruido(220 * e, 0.012) + ruido(40 * e, 0.012)
    grano = g.standard_normal((ny, nx)).astype(np.float32)
    t += ndi.gaussian_filter(grano, 0.8 * e + 0.3) * 0.045
    # fibras: ruido estirado en horizontal
    fib = ndi.gaussian_filter(g.standard_normal((ny, nx)).astype(np.float32), (0.6 * e + 0.2, 7 * e))
    t += fib * 0.055
    # el borde de la hoja, algo más tostado
    yy = np.linspace(-1, 1, ny, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, nx, dtype=np.float32)[None, :]
    borde = np.maximum(np.abs(xx), np.abs(yy)) ** 6
    t -= borde * 0.05
    return t


def componer(ppp, muestras, malla_max, etiqueta, ruta16=None):
    """Devuelve la página en sRGB uint8 (papel + mapa + muestras de la leyenda)."""
    marco = marco_de(ppp)
    z, tierra = terreno.rejilla(marco, cache=TRAB / f"bati_terreno_{etiqueta}.npz")
    sol, cielo = renderizar(z, marco, ppp, muestras, malla_max, etiqueta)
    img = sombrear(tintas(z, tierra, ppp), sol, cielo, tierra, detalle(z, marco.ancho_km * 1000 / marco.nx))
    del sol, cielo
    ny, nx = z.shape
    PW, PH = mm_a_px(PAG_W, ppp), mm_a_px(PAG_H, ppp)
    x0, y0 = mm_a_px(VX0, ppp), mm_a_px(VY0, ppp)
    pag = np.empty((PH, PW, 3), np.float32)
    pag[:] = a_lineal(PAPEL)
    pag[y0:y0 + ny, x0:x0 + nx] = img
    del img
    # cartela: papel limpio
    cx, cy, cw, ch = (mm_a_px(v, ppp) for v in CARTELA)
    pag[cy:cy + ch, cx:cx + cw] = a_lineal(PAPEL)
    # muestras de la leyenda (mismas tintas, misma impresión)
    for (x, y, w, h, color) in muestras_leyenda():
        a, b, c, d = mm_a_px(x, ppp), mm_a_px(y, ppp), mm_a_px(w, ppp), mm_a_px(h, ppp)
        pag[b:b + d, a:a + c] = a_lineal(color)
    # impresión: la tinta sobre el papel
    t = papel(PH, PW, ppp)
    g = np.random.default_rng(3)
    moteado = ndi.gaussian_filter(g.standard_normal((PH // 4 + 1, PW // 4 + 1)).astype(np.float32), 1.2)
    moteado = np.asarray(Image.fromarray(moteado).resize((PW, PH), Image.BICUBIC)) * 0.05
    for k in range(3):
        pag[..., k] *= t * (1 + moteado * (0.6 + 0.2 * k))
    # amarilleo general suave
    pag *= a_lineal((255, 250, 238))
    pag = a_srgb(pag)
    if ruta16:                       # la página en 16 bits, para el máster sin bandas
        np.save(ruta16, (np.clip(pag, 0, 1) * 65535 + 0.5).astype(np.uint16))
    return (pag * 255 + 0.5).astype(np.uint8), marco, z


# ───────────────────────── leyenda ─────────────────────────
def muestras_leyenda():
    """Rectángulos (x, y, w, h en mm, color): la altitud sube desde el nivel del mar y la profundidad baja."""
    cx, cy, cw, ch = CARTELA
    res = []
    w, h = 13.0, 4.3
    y_mar = cy + 121.0 + len(TIERRA) * h
    xa = cx + cw / 2 - 16.0 - w           # altitud, a la izquierda
    xp = cx + cw / 2 + 16.0               # profundidad, a la derecha
    for i, (_, col) in enumerate(reversed(TIERRA)):        # arriba la más alta
        res.append((xa, y_mar - (len(TIERRA) - i) * h, w, h, col))
    for i, (_, col) in enumerate(MAR):                     # hacia abajo, más hondo
        res.append((xp, y_mar + i * h, w, h, col))
    return res


# ───────────────────────── capa vectorial (PDF) ─────────────────────────
def hacer_pdf(ruta_pdf, ruta_fondo, marco, emblema=None, cumbres=None, factor=1.0):
    """La lámina en PDF: la imagen de fondo y encima todo lo vectorial. Sin fondo, solo la capa
    vectorial sobre transparente. «factor» es la ampliación con la que se imprimirá (A0 desde A1):
    solo cambia la escala numérica que se rotula; la escala gráfica vale a cualquier tamaño."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    for nom, arch in (("OS", "OldStandard-Regular.ttf"), ("OSI", "OldStandard-Italic.ttf"),
                      ("OSB", "OldStandard-Bold.ttf")):
        pdfmetrics.registerFont(TTFont(nom, str(FUENTES / arch)))
    MM = 72.0 / 25.4
    c = canvas.Canvas(str(ruta_pdf), pagesize=(PAG_W * MM, PAG_H * MM), pageCompression=1)
    c.setTitle("Carta altimétrica y batimétrica del archipiélago de Galápagos")
    c.setAuthor("Art Galápagos")
    if ruta_fondo:
        c.drawImage(ImageReader(str(ruta_fondo)), 0, 0, PAG_W * MM, PAG_H * MM)
    tinta = tuple(v / 255 for v in TINTA)
    papel_c = tuple(v / 255 for v in PAPEL)

    def X(mm):
        return mm * MM

    def Y(mm):                      # mm desde arriba → puntos desde abajo
        return (PAG_H - mm) * MM

    def geo(lon, lat):
        u, v = marco.xy(lon, lat)
        return VX0 + float(u) * VW, VY0 + float(v) * VH

    def linea(x1, y1, x2, y2, grosor_mm, alfa=1.0, color=tinta):
        c.setStrokeColorRGB(*color)
        c.setStrokeAlpha(alfa)
        c.setLineWidth(grosor_mm * MM)
        c.line(X(x1), Y(y1), X(x2), Y(y2))
        c.setStrokeAlpha(1)

    def texto(s, x, y, fuente="OS", tam=8.0, cs=0.0, ancla="c", rot=0.0, alfa=1.0, halo=0.0, color=tinta):
        """Texto con interletrado `cs` (pt). (x, y) en mm; y es la línea base."""
        ancho = pdfmetrics.stringWidth(s, fuente, tam) + cs * (len(s) - 1)
        dx = {"c": -ancho / 2, "i": 0.0, "d": -ancho}[ancla]
        c.saveState()
        c.translate(X(x), Y(y))
        if rot:
            c.rotate(rot)
        for pasada in ((1, 0) if halo else (0,)):
            t = c.beginText(dx, 0)
            t.setFont(fuente, tam)
            t.setCharSpace(cs)
            if pasada:
                t._code.append("1 Tr")          # solo contorno (se escribe a mano: reportlab no lo repite)
                c.setStrokeColorRGB(*papel_c)
                c.setStrokeAlpha(halo)
                c.setLineWidth(tam * 0.10)
                c.setLineJoin(1)
            else:
                t._code.append("0 Tr")
                c.setFillColorRGB(*color)
                c.setFillAlpha(alfa)
            t.textOut(s)
            c.drawText(t)
        c.restoreState()
        c.setFillAlpha(1)
        c.setStrokeAlpha(1)
        return ancho / MM

    # ── retícula y marco graduado ──
    lon_a, lon_b = math.ceil(marco.lon0 * 2) / 2, math.floor(marco.lon1 * 2) / 2
    lat_a, lat_b = math.ceil(marco.lat0 * 2) / 2, math.floor(marco.lat1 * 2) / 2
    c.saveState()
    pth = c.beginPath()
    pth.rect(X(VX0), Y(VY0 + VH), X(VW), X(VH))
    cxm, cym, cwm, chm = CARTELA
    c.clipPath(pth, stroke=0, fill=0)
    for lon in np.arange(lon_a, lon_b + 1e-6, 0.5):
        x, _ = geo(lon, 0)
        linea(x, cym + chm if cxm < x < cxm + cwm else VY0, x, VY0 + VH, 0.10, 0.34)
    for lat in np.arange(lat_a, lat_b + 1e-6, 0.5):
        _, y = geo(LON_C, lat)
        linea(VX0, y, cxm if cym < y < cym + chm else VX0 + VW, y,
              0.16 if abs(lat) < 1e-6 else 0.10, 0.55 if abs(lat) < 1e-6 else 0.34)
    c.restoreState()

    # costa (OSM), en vectores
    c.saveState()
    pth = c.beginPath()
    pth.rect(X(VX0), Y(VY0 + VH), X(VW), X(VH))
    c.clipPath(pth, stroke=0, fill=0)
    c.setStrokeColorRGB(*tinta)
    c.setStrokeAlpha(0.85)
    c.setLineWidth(0.13 * MM)
    c.setLineJoin(1)
    for pol in terreno.anillos_costa():
        co = np.array(pol.simplify(0.00012).exterior.coords)
        u, v = marco.xy(co[:, 0], co[:, 1])
        pth = c.beginPath()
        pth.moveTo(X(VX0 + u[0] * VW), Y(VY0 + v[0] * VH))
        for a, b in zip(u[1:], v[1:]):
            pth.lineTo(X(VX0 + a * VW), Y(VY0 + b * VH))
        pth.close()
        c.drawPath(pth, stroke=1, fill=0)
    c.restoreState()

    # marco: filete interior, banda graduada cada 10′ y filete exterior
    B = 3.2                         # ancho de la banda (mm)
    c.setStrokeColorRGB(*tinta)
    c.setLineWidth(0.22 * MM)
    c.rect(X(VX0), Y(VY0 + VH), X(VW), X(VH))
    c.rect(X(VX0 - B), Y(VY0 + VH + B), X(VW + 2 * B), X(VH + 2 * B))
    c.setLineWidth(0.7 * MM)
    c.rect(X(VX0 - B - 1.6), Y(VY0 + VH + B + 1.6), X(VW + 2 * B + 3.2), X(VH + 2 * B + 3.2))
    c.setFillColorRGB(*tinta)
    paso = 1 / 6
    k0 = math.floor(marco.lon0 / paso)
    for k in range(k0, math.ceil(marco.lon1 / paso) + 1):
        a, b = max(k * paso, marco.lon0), min((k + 1) * paso, marco.lon1)
        if b <= a:
            continue
        xa, xb = geo(a, 0)[0], geo(b, 0)[0]
        for ytop in (VY0 - B, VY0 + VH):
            if k % 2 == 0:
                c.rect(X(xa), Y(ytop + B / 2), X(xb - xa), X(B / 2), stroke=0, fill=1)
            else:
                c.rect(X(xa), Y(ytop + B), X(xb - xa), X(B / 2), stroke=0, fill=1)
    k0 = math.floor(marco.lat0 / paso)
    for k in range(k0, math.ceil(marco.lat1 / paso) + 1):
        a, b = max(k * paso, marco.lat0), min((k + 1) * paso, marco.lat1)
        if b <= a:
            continue
        ya, yb = geo(LON_C, a)[1], geo(LON_C, b)[1]          # ya > yb (mm desde arriba)
        for xizq in (VX0 - B, VX0 + VW):
            dx = 0 if k % 2 == 0 else B / 2
            c.rect(X(xizq + dx), Y(ya), X(B / 2), X(ya - yb), stroke=0, fill=1)

    def grado(v, pos, neg):
        g = abs(v)
        gr, mi = int(g + 1e-9), int(round((g - int(g + 1e-9)) * 60))
        if abs(v) < 1e-9:
            return "0°"
        return f"{gr}°" + (f"{mi:02d}′" if mi else "") + " " + (pos if v > 0 else neg)

    for lon in np.arange(lon_a, lon_b + 1e-6, 0.5):
        x, _ = geo(lon, 0)
        entero = abs(lon - round(lon)) < 1e-6
        for y in (VY0 - B - 3.6, VY0 + VH + B + 6.0):
            texto(grado(lon, "E", "O"), x, y, "OS", 8.2 if entero else 6.6)
    for lat in np.arange(lat_a, lat_b + 1e-6, 0.5):
        _, y = geo(LON_C, lat)
        entero = abs(lat - round(lat)) < 1e-6
        texto(grado(lat, "N", "S"), VX0 - B - 3.4, y, "OS", 8.2 if entero else 6.6, rot=90)
        texto(grado(lat, "N", "S"), VX0 + VW + B + 3.4, y, "OS", 8.2 if entero else 6.6, rot=-90)
    # rótulo del ecuador sobre su línea
    xe, ye = geo(marco.lon0, 0)
    texto("L Í N E A   E Q U I N O C C I A L", VX0 + 62, ye - 1.3, "OSI", 7.0, alfa=0.8)

    # ── toponimia ──
    est = {
        "isla1": dict(fuente="OS", tam=21, cs=7.0, halo=0.0),
        "isla2": dict(fuente="OS", tam=13.5, cs=3.4, halo=0.0),
        "isla3": dict(fuente="OS", tam=10.0, cs=2.0, halo=0.0),
        "islote": dict(fuente="OSI", tam=8.2, cs=0.3, halo=0.4),
        "volcan": dict(fuente="OSI", tam=7.6, cs=0.2, halo=0.4),
        "puerto": dict(fuente="OS", tam=7.4, cs=0.2, halo=0.4),
        "mar": dict(fuente="OSI", tam=8.6, cs=0.8, halo=0.0, alfa=0.9),
        "oceano": dict(fuente="OSI", tam=22, cs=3.0, halo=0.0, alfa=0.72),
        "fondo": dict(fuente="OSI", tam=10.5, cs=3.2, halo=0.0, alfa=0.78),
    }
    for s, lon, lat, estilo, op in NOMBRES:
        if estilo == "volcan" and cumbres and s in cumbres:
            lon, lat = cumbres[s][:2]              # el triángulo va en el punto más alto del modelo
        x, y = geo(lon, lat)
        e = dict(est[estilo])
        fuente, tam = e.pop("fuente"), e.pop("tam")
        if estilo == "volcan":
            # triangulito en la cumbre, nombre y cota al lado
            r = 0.95
            pth = c.beginPath()
            pth.moveTo(X(x), Y(y - r)); pth.lineTo(X(x - r * 0.9), Y(y + r * 0.7)); pth.lineTo(X(x + r * 0.9), Y(y + r * 0.7))
            pth.close()
            c.setFillColorRGB(*papel_c); c.setStrokeColorRGB(*tinta); c.setLineWidth(0.16 * MM)
            c.drawPath(pth, stroke=1, fill=1)
            # el rótulo va en la ladera iluminada (oeste) o, si no cabe, al noreste: nunca sobre la
            # sombra de la cumbre, donde la tinta oscura no se lee
            if op.get("lado", "o") == "o":
                xt, yt, anc = x - 4.6, y - 1.6, "d"
            else:
                xt, yt, anc = x + 3.6, y - 3.4, "i"
            texto(s, xt, yt, fuente, tam, ancla=anc, **e)
            texto(f"{op['cota']} m", xt, yt + 2.8, "OS", 6.6, ancla=anc, halo=0.4)
        elif estilo == "puerto":
            c.setFillColorRGB(*papel_c); c.setStrokeColorRGB(*tinta); c.setLineWidth(0.18 * MM)
            c.circle(X(x), Y(y), 0.55 * MM, stroke=1, fill=1)
            lado = op.get("lado", "e")
            if lado == "o":
                texto(s, x - 1.4, y + 0.9, fuente, tam, ancla="d", **e)
            elif lado == "s":
                texto(s, x, y + 3.6, fuente, tam, ancla="c", **e)
            else:
                texto(s, x + 1.4, y + 0.9, fuente, tam, ancla="i", **e)
        else:
            texto(s, x, y, fuente, tam, rot=op.get("rot", 0.0), **e)

    # ── cartela ──
    cx, cy, cw, ch = CARTELA
    c.setStrokeColorRGB(*tinta)
    c.setLineWidth(0.55 * MM)
    c.rect(X(cx), Y(cy + ch), X(cw), X(ch))
    c.setLineWidth(0.15 * MM)
    c.rect(X(cx + 1.5), Y(cy + ch - 1.5), X(cw - 3), X(ch - 3))
    xm = cx + cw / 2

    def filete(y, medio, grosor=0.18):
        linea(xm - medio, y, xm + medio, y, grosor)

    texto("CARTA", xm, cy + 15, "OS", 12, cs=7)
    texto("ALTIMÉTRICA Y BATIMÉTRICA", xm, cy + 24.5, "OS", 15.5, cs=2.2)
    texto("del archipiélago de", xm, cy + 32.5, "OSI", 12.5, cs=0.6)
    texto("GALÁPAGOS", xm, cy + 49, "OSB", 39, cs=5.5)
    filete(cy + 55.0, 20, 0.35)
    filete(cy + 56.0, 20, 0.12)
    texto("ECUADOR", xm, cy + 64, "OS", 13, cs=8)
    texto("Relieve de las islas y del fondo del mar", xm, cy + 72.5, "OSI", 9.4)
    texto("con tintas de altitud y de profundidad", xm, cy + 77.0, "OSI", 9.4)

    # escala gráfica (km y millas náuticas)
    texto(f"ESCALA  1 : {round(ESCALA / factor, -3):,.0f}".replace(",", " "), xm, cy + 88.5, "OS", 10.5, cs=1.6)
    km_mm = 1e6 / ESCALA                   # mm de papel por km
    xb0 = cx + 13.0
    yb = cy + 94.0
    for i, a in enumerate(range(0, 80, 10)):
        c.setFillColorRGB(*(tinta if i % 2 == 0 else papel_c))
        c.rect(X(xb0 + a * km_mm), Y(yb + 1.3), X(10 * km_mm), X(1.3), stroke=0, fill=1)
    c.setStrokeColorRGB(*tinta); c.setLineWidth(0.15 * MM)
    c.rect(X(xb0), Y(yb + 1.3), X(80 * km_mm), X(1.3), stroke=1, fill=0)
    for a in (0, 10, 20, 40, 60, 80):
        texto(str(a), xb0 + a * km_mm, yb - 1.2, "OS", 6.8)
    texto("kilómetros", xb0 + 80 * km_mm + 2.5, yb + 1.2, "OSI", 7.2, ancla="i")
    mn_mm = 1.852 * km_mm
    yb2 = yb + 7.6
    for i, a in enumerate(range(0, 40, 5)):
        c.setFillColorRGB(*(tinta if i % 2 == 0 else papel_c))
        c.rect(X(xb0 + a * mn_mm), Y(yb2 + 1.3), X(5 * mn_mm), X(1.3), stroke=0, fill=1)
    c.rect(X(xb0), Y(yb2 + 1.3), X(40 * mn_mm), X(1.3), stroke=1, fill=0)
    for a in (0, 5, 10, 20, 30, 40):
        texto(str(a), xb0 + a * mn_mm, yb2 - 1.2, "OS", 6.8)
    texto("millas náuticas", xb0 + 40 * mn_mm + 2.5, yb2 + 1.2, "OSI", 7.2, ancla="i")
    texto("Proyección de Mercator · Datum WGS 84 · Escala exacta en el ecuador", xm, cy + 109.5, "OSI", 7.4)

    # leyenda de tintas: la altitud sube desde el nivel del mar; la profundidad baja
    filete(cy + 113.5, cw / 2 - 12, 0.12)
    rects = muestras_leyenda()
    nt = len(TIERRA)
    xa, ya0, w, h = rects[0][:4]
    xp, y_mar = rects[nt][0], rects[nt][1]
    texto("ALTITUD", xa + w / 2, ya0 - 2.6, "OS", 8.2, cs=2.2)
    texto("PROFUNDIDAD", xp + w / 2, y_mar - 2.6, "OS", 8.2, cs=2.2)
    c.setStrokeColorRGB(*tinta); c.setLineWidth(0.13 * MM)
    for (x, y, w, h, _) in rects:
        c.rect(X(x), Y(y + h), X(w), X(h), stroke=1, fill=0)
    for i, (d, _) in enumerate(reversed(TIERRA)):            # cota en el borde inferior de cada muestra
        if d:
            texto(f"{d:,}".replace(",", " "), xa - 1.8, ya0 + (i + 1) * h + 0.9, "OS", 6.8, ancla="d")
    texto("metros", xa - 1.8, ya0 + 0.9, "OSI", 6.8, ancla="d")
    for i, (d, _) in enumerate(MAR):
        if d:
            texto(f"{d:,}".replace(",", " "), xp + w + 1.8, y_mar + i * h + 0.9, "OS", 6.8, ancla="i")
    texto("metros", xp + w + 1.8, y_mar + len(MAR) * h + 0.9, "OSI", 6.8, ancla="i")
    linea(xa - 12, y_mar, xp + w + 12, y_mar, 0.22)
    texto("0", xa - 13.5, y_mar + 0.9, "OS", 6.8, ancla="d")
    texto("0", xp + w + 13.5, y_mar + 0.9, "OS", 6.8, ancla="i")
    texto("nivel del mar", xa + w / 2, y_mar + 3.6, "OSI", 7.0)

    # flecha de norte, pequeña (bajo la altitud)
    xn, yn, rn = xa + w / 2, y_mar + 20.5, 5.0
    c.setLineWidth(0.13 * MM)
    c.circle(X(xn), Y(yn), rn * MM, stroke=1, fill=0)
    for ang, largo, relleno in ((0, 1.55, 1), (180, 1.0, 0), (90, 1.0, 0), (270, 1.0, 0)):
        a = math.radians(ang)
        px, py = math.sin(a), -math.cos(a)                    # hacia arriba = norte
        qx, qy = -py, px
        for lado, rell in ((1, relleno), (-1, 0)):
            pth = c.beginPath()
            pth.moveTo(X(xn + px * rn * largo), Y(yn + py * rn * largo))
            pth.lineTo(X(xn + qx * lado * rn * 0.2), Y(yn + qy * lado * rn * 0.2))
            pth.lineTo(X(xn), Y(yn))
            pth.close()
            c.setFillColorRGB(*(tinta if rell else papel_c))
            c.drawPath(pth, stroke=1, fill=1)
    texto("N", xn, yn - rn * 1.55 - 1.2, "OS", 8.5)

    yq = cy + ch - 9.5
    texto(f"Relieve iluminado desde el noroeste; alturas exageradas {EXAG_TIERRA:g} veces en las islas "
          f"y {EXAG:g} en el fondo marino.", xm, yq, "OSI", 7.0)
    texto("Cotas en metros sobre el nivel del mar.", xm, yq + 3.6, "OSI", 7.2)

    # ── pie editorial ──
    yp = VY0 + VH + 25.5
    if emblema:
        try:
            dibujar_emblema(c, emblema, PAG_W / 2, yp - 9.6, 10.5, MM)
        except Exception as e:
            print("emblema no dibujado:", e)
    texto("ART GALÁPAGOS", PAG_W / 2, yp, "OS", 9.5, cs=4.2)
    texto("MMXXVI", PAG_W / 2, yp + 4.6, "OS", 6.8, cs=2.6)
    texto("Relieve: Copernicus GLO-30 (ESA) · Fondo marino: GMRT Synthesis, CC BY 4.0 · Costa: © OpenStreetMap, ODbL",
          VX0 - 4.8, yp + 1.5, "OSI", 6.4, ancla="i", alfa=0.85)
    texto("Lámina decorativa: no sirve para la navegación", VX0 + VW + 4.8, yp + 1.5, "OSI", 6.4, ancla="d", alfa=0.85)
    c.showPage()
    c.save()


def dibujar_emblema(c, ruta_svg, x, y, alto_mm, MM):
    """Dibuja el emblema centrado en (x, y) mm, a una tinta. Lee un SVG de un solo trazado con
    órdenes M, L y Z (relleno par-impar), que es como lo deja el guion de la carta náutica."""
    import re
    from reportlab.pdfgen.pathobject import PDFPathObject  # noqa: F401
    s = pathlib.Path(ruta_svg).read_text()
    caja = [float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split()]
    f = alto_mm * MM / caja[3]
    x0, y0 = x * MM - caja[2] * f / 2, (PAG_H - y) * MM + caja[3] * f / 2
    pth = c.beginPath()
    for d in re.findall(r'\sd="([^"]*)"', s):
        for orden, args in re.findall(r"([MLZ])([^MLZ]*)", d):
            if orden == "Z":
                pth.close()
                continue
            px, py = (float(v) for v in args.strip().split(","))
            (pth.moveTo if orden == "M" else pth.lineTo)(x0 + (px - caja[0]) * f, y0 - (py - caja[1]) * f)
    c.setFillColorRGB(*(v / 255 for v in TINTA))
    c.drawPath(pth, stroke=0, fill=1, fillMode=0)          # 0 = par-impar


# ───────────────────────── formatos de imprenta ─────────────────────────
def rasterizar(pdf, ppp, alfa=False):
    """La página del PDF como imagen de Pillow."""
    import pymupdf
    pm = pymupdf.open(pdf)[0].get_pixmap(dpi=ppp, alpha=alfa)
    if alfa:                          # el PNG deja el alfa sin premultiplicar
        import io
        return Image.open(io.BytesIO(pm.tobytes("png"))).convert("RGBA")
    return Image.frombytes("RGB", (pm.width, pm.height), pm.samples)


def ampliar(pdf, destino, ancho_mm, alto_mm):
    """Lleva la página a otro tamaño, hasta cubrirlo (lo que sobra, menos de 1 mm, es margen de papel).
    Los textos y las líneas siguen en vectores."""
    import pymupdf
    MM = 72.0 / 25.4
    src = pymupdf.open(pdf)
    r = src[0].rect
    f = max(ancho_mm * MM / r.width, alto_mm * MM / r.height)
    doc = pymupdf.open()
    pag = doc.new_page(width=ancho_mm * MM, height=alto_mm * MM)
    x0, y0 = (ancho_mm * MM - r.width * f) / 2, (alto_mm * MM - r.height * f) / 2
    pag.show_pdf_page(pymupdf.Rect(x0, y0, x0 + r.width * f, y0 + r.height * f), src, 0)
    doc.set_metadata(src.metadata)
    doc.save(destino, deflate=True, garbage=3)


def master16(ruta_npy, capa, destino, ppp):
    """Máster de 16 bits por canal: la página de 16 bits con la capa vectorial encima."""
    import tifffile
    from PIL import ImageCms
    pag = np.load(ruta_npy)
    capa = capa.resize((pag.shape[1], pag.shape[0]), Image.LANCZOS) if capa.size != pag.shape[1::-1] else capa
    v = np.asarray(capa)
    a = v[..., 3:4].astype(np.float32) / 255
    pag = (pag * (1 - a) + v[..., :3].astype(np.float32) * 257 * a + 0.5).astype(np.uint16)
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    tifffile.imwrite(destino, pag, photometric="rgb", compression="zlib", predictor=True,
                     resolution=(ppp, ppp), resolutionunit="INCH", iccprofile=icc)


# ───────────────────────── principal ─────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ppp", type=int, default=100)
    ap.add_argument("--muestras", type=int, default=64)
    ap.add_argument("--malla", type=int, default=3800, help="columnas máximas de la malla en Blender")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--pagina", default="600x800", choices=("600x800", "A"),
                    help="600x800: la lámina original. A: la misma carta en A1 (escala exacta) y en A0 (ampliada)")
    ap.add_argument("--emblema", default=None)
    ap.add_argument("--salida", default=str(SALIDA))
    a = ap.parse_args()
    sal = pathlib.Path(a.salida)
    sal.mkdir(parents=True, exist_ok=True)
    if a.pagina == "A":
        pagina_a1()
    etiqueta = f"{a.ppp}"
    ruta16 = TRAB / f"bati_pagina16_{PAGINA}_{etiqueta}.npy" if a.final else None
    pag, marco, z = componer(a.ppp, a.muestras, a.malla, etiqueta, ruta16)
    cumbres = {}
    lons, lats = marco.lonlat_px()
    for s, lon, lat, estilo, op in NOMBRES:
        if estilo == "volcan":                     # punto más alto a menos de ≈ 6 km del sitio anotado
            i0, i1 = np.searchsorted(-lats, [-(lat + 0.055), -(lat - 0.055)])
            j0, j1 = np.searchsorted(lons, [lon - 0.055, lon + 0.055])
            v = z[i0:i1, j0:j1]
            i, j = np.unravel_index(np.argmax(v), v.shape)
            cumbres[s] = (float(lons[j0 + j]), float(lats[i0 + i]), float(v[i, j]))
            print(f"   {s}: cota impresa {op['cota']} m; máximo del modelo {v[i, j]:.0f} m")
    del z
    fondo = TRAB / f"bati_fondo_{PAGINA}_{etiqueta}.jpg"
    Image.fromarray(pag).save(fondo, quality=96, subsampling=0, dpi=(a.ppp, a.ppp))
    base = "carta-batimetrica-galapagos"
    if not a.final:
        pdf = sal / f"{base}-borrador{a.ppp}.pdf"
        hacer_pdf(pdf, fondo, marco, a.emblema, cumbres)
        im = rasterizar(pdf, a.ppp)
        im.resize((round(2400 * im.width / im.height), 2400), Image.LANCZOS).save(sal / f"{base}-borrador{a.ppp}-vista.png")
        print("LISTO", pdf)
        return

    (sal / "vistas").mkdir(exist_ok=True)
    (sal / "recortes").mkdir(exist_ok=True)
    f = a.ppp / 25.4

    def entregar(pdf, tam, recortes):
        """TIFF y JPEG del PDF de un tamaño, su vista de 2400 px y sus recortes al 100 %."""
        im = rasterizar(pdf, a.ppp)
        terreno.guardar_master(im, sal / f"{base}_{tam}_{a.ppp}ppp", a.ppp)
        if tam == "600x800mm":            # el PNG que pedía el encargo
            im.save(sal / f"{base}_{tam}_{a.ppp}ppp.png", dpi=(a.ppp, a.ppp))
        im.resize((round(2400 * im.width / im.height), 2400), Image.LANCZOS).save(sal / "vistas" / f"{base}_{tam}-vista.png")
        for nom, (xmm, ymm) in recortes.items():
            x, y = int(xmm * f), int(ymm * f)
            im.crop((x - 1000, y - 700, x + 1000, y + 700)).save(sal / "recortes" / f"{base}_{tam}_{nom}.png")
        print("   ", tam, im.size)

    dx, dy = VX0 - 40.0, VY0 - 40.0
    recortes = {"recorte-1-isabela": (235 + dx, 470 + dy), "recorte-2-cartela": (125 + dx, 640 + dy),
                "recorte-3-dorsal": (300 + dx, 200 + dy)}
    pdf = sal / f"{base}_{PAGINA}.pdf"
    hacer_pdf(pdf, fondo, marco, a.emblema, cumbres)
    entregar(pdf, PAGINA, recortes)
    # máster de 16 bits del tamaño en que cada píxel es dato (sin ampliar)
    capa = TRAB / "bati_capa.pdf"
    hacer_pdf(capa, None, marco, a.emblema, cumbres)
    master16(ruta16, rasterizar(capa, a.ppp, alfa=True), sal / f"{base}_{PAGINA}_{a.ppp}ppp_16bits.tif", a.ppp)
    if a.pagina == "A":
        # A0: el fondo se amplía con Lanczos a 300 ppp del A0 (no lo interpola la imprenta) y lo vectorial se redibuja
        k = 841.0 / PAG_W
        grande = TRAB / f"bati_fondo_A0_{etiqueta}.jpg"
        fo = Image.fromarray(pag)
        fo.resize((round(fo.width * k), round(fo.height * k)), Image.LANCZOS).save(
            grande, quality=96, subsampling=0, dpi=(a.ppp, a.ppp))
        del fo
        tmp = TRAB / "bati_a0_previo.pdf"
        hacer_pdf(tmp, grande, marco, a.emblema, cumbres, factor=k)
        ampliar(tmp, sal / f"{base}_A0.pdf", 841.0, 1189.0)
        entregar(sal / f"{base}_A0.pdf", "A0", {n: (x * k, (y - (PAG_H * k - 1189.0) / 2 / k) * k) for n, (x, y) in recortes.items()})
    print("LISTO", sal)


if __name__ == "__main__":
    main()
