# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 4: la carta de FitzRoy en lámina (máster de 1000 × 1333 mm y serie A, a 300 ppp).

Junta la piel reconstruida (paso 0, piel_<ancho>.npy) con la luz de Blender renderizada por teselas
(paso 2 con "tesela") y monta la lámina: fondo claro, sombra de la hoja, emblema y una línea de
crédito. Todo se hace por franjas para no pasar de unos pocos GB de memoria.

La luz se renderiza a la mitad de la resolución de impresión (es suave: no tiene detalle más fino) y
aquí se amplía con un spline cúbico. Cada lámina sale en TIFF sin pérdida, en JPEG de alta calidad y en
un PDF que solo envuelve ese JPEG en una página del tamaño exacto; el máster sale además en TIFF de
16 bits por canal.

Uso:
  geodatos/.venv/bin/python -I arte-mapas/hoja-antigua-relieve/04_fitzroy_grande.py --recortes DIR   # tres recortes al 100 %
  geodatos/.venv/bin/python -I arte-mapas/hoja-antigua-relieve/04_fitzroy_grande.py --salida DIR     # máster, A0, A1 y A2
"""
import argparse
import json
import os
import re

import numpy as np
import tifffile
from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
D = os.path.join(W, "1841")
FUENTES = os.environ.get("FUENTES_DIR", os.path.join(W, "fuentes"))
EMBLEMA = os.environ.get("EMBLEMA_SVG", os.path.join(W, "emblema.svg"))

PPP = 300.0
FONDO = (234, 230, 221)
TINTA = (52, 44, 38)
TINTA2 = (112, 101, 90)
SOMBRA = np.array([0.32, 0.19, 0.11], np.float32)
TONO = (0.26, 0.86, 1.04)               # el achurado ya oscurece la tierra: curva suave
CIELO = 0.45
CREDITO = ("Carta n.º 1375 del Almirantazgo británico, levantada por el capitán Robert FitzRoy y los oficiales del "
           "H.M.S. Beagle en 1836, edición de 1841 · Escaneo: Royal Museums Greenwich en Wikimedia Commons, dominio "
           "público · Relieve: Copernicus DEM GLO-30 (ESA) · Carta histórica: no sirve para navegar")
SOMBRA_MAR = 0.6                        # densidad de la sombra arrojada sobre el mar: las sondas se leen debajo
# Rótulos y cotas escritos sobre la tierra (cajas en fitzroy_1841.json, en px del escaneo): debajo de ellos
# la sombra se quita casi del todo para que se lean como en el escaneo. La tinta no se toca.
CAJAS = json.load(open(os.path.join(AQUI, "fitzroy_1841.json"), encoding="utf-8"))
FONDO_MIN = 0.40                        # donde el achurado ya es denso la sombra se frena: tinta × sombra no baja de aquí
CIERRE = 8                              # px de la luz: las sombras sueltas más pequeñas que esto se rellenan
JPEG_CALIDAD = 97
# Centros de los recortes al 100 %, en px del escaneo.
RECORTES = {"ladera-santa-cruz": (3330, 5230), "cumbre-santa-cruz": (3060, 5020), "chatham": (5080, 5560)}

LUT = np.arange(256) / 255.0
LUT = np.where(LUT <= 0.04045, LUT / 12.92, ((LUT + 0.055) / 1.055) ** 2.4).astype(np.float32)


def a_srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055) * 255.0


class Carta:
    """La carta con relieve, por recuadros de la imagen final de `ancho` px."""

    def __init__(self, ancho, carpeta="teselas"):
        f = os.path.join(D, f"piel_{ancho}.npy")
        if not os.path.exists(f):
            raise SystemExit(f"falta {f}: corre 00_reconstruir_tinta.py --ancho {ancho}")
        self.piel = np.load(f, mmap_mode="r")
        self.H, self.Wd = self.piel.shape[:2]
        self.aj = json.load(open(os.path.join(D, "ajuste.json")))
        self.esc = self.Wd / self.aj["escaneo_px"][0]
        self.dt = os.path.join(D, carpeta)
        self.tes = json.load(open(os.path.join(self.dt, "teselas.json")))
        self.alt = np.load(os.path.join(D, "alturas2.npz"))
        self.dens = np.load(os.path.join(D, "densidad.npy"), mmap_mode="r")
        self.cache = {}
        # El papel plano y los percentiles de la curva salen del render de baja resolución.
        sol = np.load(os.path.join(D, "luz_sol.npy")).astype(np.float32)
        cielo = np.load(os.path.join(D, "luz_cielo.npy")).astype(np.float32)
        self.plano = (float(np.median(sol)), float(np.median(cielo)))
        luz = (1 - CIELO) * sol / self.plano[0] + CIELO * cielo / self.plano[1]
        Ws, Hs = self.aj["escaneo_px"]
        z = np.zeros((Hs, Ws), np.float32)
        gruesa = np.load(os.path.join(D, "alturas.npz"))
        for k, (xa, ya, xb, yb) in enumerate(self.aj["parches"], start=1):
            z[ya:yb, xa:xb] = np.maximum(z[ya:yb, xa:xb], gruesa[f"z{k}"])
        jj = np.minimum(((np.arange(luz.shape[0]) + 0.5) * Hs / luz.shape[0]).astype(int), Hs - 1)
        ii = np.minimum(((np.arange(luz.shape[1]) + 0.5) * Ws / luz.shape[1]).astype(int), Ws - 1)
        z = z[jj][:, ii]
        rot = np.zeros((Hs, Ws), np.float32)
        if [Ws, Hs] == CAJAS["escaneo_px"]:
            for xa, ya, xb, yb in CAJAS["rotulos_tierra"]:
                rot[int(ya) - 8:int(yb) + 8, int(xa) - 8:int(xb) + 8] = 1
        self.rotulos = ndi.gaussian_filter(rot, 6)
        self.perc = np.percentile(luz[z > 0.5], [5, 50, 95])
        yy, xx = np.ogrid[-CIERRE:CIERRE + 1, -CIERRE:CIERRE + 1]
        self.disco = xx * xx + yy * yy <= CIERRE * CIERRE

    def luz(self, ys, xs):
        """Luz en las coordenadas (ys, xs) del escaneo (matrices), leída de las teselas y ampliada."""
        T, e = self.tes["tesela"], self.tes["escala"]
        py, px = (ys + 0.5) * e - 0.5, (xs + 0.5) * e - 0.5
        m = 3 * CIERRE + 6
        j0, j1, i0, i1 = int(py.min()) - m, int(py.max()) + m, int(px.min()) - m, int(px.max()) + m
        sol = np.full((j1 - j0, i1 - i0), self.plano[0], np.float32)
        cielo = np.full((j1 - j0, i1 - i0), self.plano[1], np.float32)
        for tj in range(max(j0, 0) // T, (j1 - 1) // T + 1):
            for ti in range(max(i0, 0) // T, (i1 - 1) // T + 1):
                if (tj, ti) not in self.cache:
                    f = os.path.join(self.dt, f"t_{tj:02d}_{ti:02d}.npz")
                    if len(self.cache) > 30:
                        self.cache.clear()
                    self.cache[tj, ti] = dict(np.load(f)) if os.path.exists(f) else None
                t = self.cache[tj, ti]
                if t is None:
                    continue
                a, b = max(j0, tj * T), min(j1, tj * T + t["sol"].shape[0])
                c, d = max(i0, ti * T), min(i1, ti * T + t["sol"].shape[1])
                if b <= a or d <= c:
                    continue
                sol[a - j0:b - j0, c - i0:d - i0] = t["sol"][a - tj * T:b - tj * T, c - ti * T:d - ti * T]
                cielo[a - j0:b - j0, c - i0:d - i0] = t["cielo"][a - tj * T:b - tj * T, c - ti * T:d - ti * T]
        luz = (1 - CIELO) * sol / self.plano[0] + CIELO * cielo / self.plano[1]
        # Cierre morfológico: rellena las sombritas sueltas (conos de pocos píxeles) que parecerían motas.
        cer = ndi.grey_erosion(ndi.grey_dilation(luz, footprint=self.disco), footprint=self.disco)
        luz += ndi.gaussian_filter(cer - luz, CIERRE * 0.35)
        return np.maximum(ndi.map_coordinates(luz, [py - j0, px - i0], order=3, mode="nearest"), 0)

    def alturas(self, j0, j1, i0, i1):
        z = np.zeros((j1 - j0, i1 - i0), np.float32)
        e = self.esc
        for k, (xa, ya, xb, yb) in enumerate(self.aj["parches"], start=1):
            ja, jb = max(j0, int(ya * e)), min(j1, int(np.ceil(yb * e)))
            ia, ib = max(i0, int(xa * e)), min(i1, int(np.ceil(xb * e)))
            if jb <= ja or ib <= ia:
                continue
            yy, xx = np.mgrid[ja:jb, ia:ib].astype(np.float32)
            # px final → px del escaneo → celda de la rejilla fina (dos por px)
            v = ndi.map_coordinates(self.alt[f"z{k}"], [((yy + 0.5) / e - ya) * 2 - 0.5, ((xx + 0.5) / e - xa) * 2 - 0.5],
                                    order=1, cval=0)
            s = (slice(ja - j0, jb - j0), slice(ia - i0, ib - i0))
            z[s] = np.maximum(z[s], v)
        return z

    def region(self, j0, j1, i0, i1, bits=8):
        """RGB (uint8, o uint16 con bits=16) del recuadro [j0:j1, i0:i1] de la carta final."""
        m = 6
        ja, jb, ia, ib = max(0, j0 - m), min(self.H, j1 + m), max(0, i0 - m), min(self.Wd, i1 + m)
        yy, xx = np.mgrid[ja:jb, ia:ib].astype(np.float32)
        ys, xs = (yy + 0.5) / self.esc - 0.5, (xx + 0.5) / self.esc - 0.5
        del yy, xx
        luz = self.luz(ys, xs)
        tierra = self.alturas(ja, jb, ia, ib) > 0.5
        p5, p50, p95 = self.perc
        t_tierra = np.interp(luz, [0, p5, p50, p95, p95 + 2 * (p95 - p50)], [0.05, TONO[0], TONO[1], TONO[2], TONO[2] + 0.15])
        # La tinta del original se tiene que leer siempre. Bajo los rótulos la sombra casi desaparece; y donde
        # el achurado ya oscurece el papel, la sombra se frena para que el conjunto no se cierre en negro.
        y0s, x0s = max(0, int(ys.min()) - 2), max(0, int(xs.min()) - 2)
        y1s, x1s = int(ys.max()) + 3, int(xs.max()) + 3
        co = [ys - y0s, xs - x0s]
        w = ndi.map_coordinates(self.rotulos[y0s:y1s, x0s:x1s], co, order=1, mode="nearest")
        dens = ndi.map_coordinates(np.asarray(self.dens[y0s:y1s, x0s:x1s], np.float32), co, order=1, mode="nearest")
        del ys, xs, co
        t_tierra = np.maximum(t_tierra, np.minimum(FONDO_MIN / np.maximum(1 - dens, 0.05), TONO[1]))
        t_tierra += 0.9 * w * (np.maximum(t_tierra, 1.0) - t_tierra)
        # En el mar el papel al sol se queda como está; la sombra arrojada baja, pero no tanto que tape una sonda.
        t_mar = 1 - SOMBRA_MAR * (1 - np.minimum(luz / 0.99, 1.0) ** 2.3)
        peso = ndi.gaussian_filter(tierra.astype(np.float32), 1.3)
        tono = (peso * t_tierra + (1 - peso) * t_mar)[j0 - ja:j1 - ja, i0 - ia:i1 - ia]
        piel = LUT[self.piel[j0:j1, i0:i1]]
        out = np.empty(piel.shape, np.uint16 if bits == 16 else np.uint8)
        k = 257.0 if bits == 16 else 1.0
        for c in range(3):
            out[..., c] = np.clip(a_srgb(piel[..., c] * (SOMBRA[c] + (1 - SOMBRA[c]) * tono)) * k + 0.5, 0, 255 * k)
        return out


def emblema_poligonos():
    """El emblema (un solo trazado M/L/Z, par-impar) como lista de polígonos en una caja de 0 a 1."""
    svg = open(EMBLEMA, encoding="utf-8").read()
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    d = re.search(r'<path[^>]*\sd="([^"]+)"', svg).group(1)
    pols, act = [], []
    fichas = re.findall(r"[MLZz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    i = 0
    while i < len(fichas):
        f = fichas[i]
        if f in "MLZz":
            if f in "MZz" and len(act) > 2:
                pols.append(act)
            if f in "MZz":
                act = []
            i += 1
            continue
        act.append(((float(f) - vb[0]) / vb[2], (float(fichas[i + 1]) - vb[1]) / vb[3]))
        i += 2
    if len(act) > 2:
        pols.append(act)
    return pols


def emblema_mascara(px):
    s = 4
    m = Image.new("1", (px * s, px * s), 0)
    for pol in emblema_poligonos():
        capa = Image.new("1", m.size, 0)
        ImageDraw.Draw(capa).polygon([(x * px * s, y * px * s) for x, y in pol], fill=1)
        m = ImageChops.logical_xor(m, capa)
    return m.convert("L").resize((px, px), Image.LANCZOS)


def fuente(nombre, px):
    return ImageFont.truetype(os.path.join(FUENTES, nombre), max(1, round(px)))


def texto_png(d, xy, s, f, color, interletra=0.0, ancla="l"):
    anchos = [d.textlength(ch, font=f) for ch in s]
    total = sum(anchos) + interletra * (len(s) - 1)
    x, y = xy
    if ancla == "r":
        x -= total
    for ch, w in zip(s, anchos):
        d.text((x, y), ch, font=f, fill=color, anchor="ls")
        x += w + interletra


# Láminas que se montan desde la misma carta: (nombre, ancho, alto, margen lateral, parte del sobrante que va arriba).
MAESTRA = ("1000x1333mm", 1000.0, 1333.3, 40.0, 0.40)
# En A3 las sondas quedarían de menos de 1 mm de alto: no se entrega (se puede pedir con --solo A3).
SERIE_A = [("A0", 841.0, 1189.0), ("A1", 594.0, 841.0), ("A2", 420.0, 594.0), ("A3", 297.0, 420.0)]
POR_DEFECTO = ("1000x1333mm", "A0", "A1", "A2")
PT = 25.4 / 72                          # un punto tipográfico, en mm
F_CRED = "CormorantGaramond-Regular.ttf"


def partir(texto, ancho_mm, cuerpo_mm):
    """Parte el crédito en líneas que quepan (mide con la misma fuente, a 100 px por mm)."""
    f = fuente(F_CRED, cuerpo_mm * 100)
    lineas, act = [], ""
    for pal in texto.split(" "):
        cand = (act + " " + pal).strip()
        if act and f.getlength(cand) / 100 > ancho_mm:
            lineas.append(act)
            act = pal
        else:
            act = cand
    return lineas + [act]


def medidas(LW, LH, lado):
    """Píxeles de la lámina y ancho de la carta dentro de ella, a 300 ppp."""
    k = PPP / 25.4
    Wp, Hp = round(LW * k), round(LH * k)
    return Wp, Hp, Wp - 2 * round(lado * k)


def pdf_de_jpeg(jpg, pdf, ancho_mm, alto_mm, px, icc):
    """PDF de una página del tamaño exacto que solo envuelve el JPEG (sin recomprimirlo), con su perfil sRGB."""
    datos = open(jpg, "rb").read()
    wpt, hpt = ancho_mm * 72 / 25.4, alto_mm * 72 / 25.4
    dibujo = f"q {wpt:.4f} 0 0 {hpt:.4f} 0 0 cm /Im0 Do Q".encode()
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {wpt:.4f} {hpt:.4f}] /Resources << /XObject << /Im0 4 0 R >> >> "
        f"/Contents 5 0 R >>".encode(),
        f"<< /Type /XObject /Subtype /Image /Width {px[0]} /Height {px[1]} /ColorSpace [/ICCBased 6 0 R] "
        f"/BitsPerComponent 8 /Filter /DCTDecode /Length {len(datos)} >>\nstream\n".encode() + datos + b"\nendstream",
        f"<< /Length {len(dibujo)} >>\nstream\n".encode() + dibujo + b"\nendstream",
        f"<< /N 3 /Alternate /DeviceRGB /Length {len(icc)} >>\nstream\n".encode() + icc + b"\nendstream",
    ]
    with open(pdf, "wb") as o:
        o.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        pos = []
        for n, ob in enumerate(objetos, start=1):
            pos.append(o.tell())
            o.write(f"{n} 0 obj\n".encode() + ob + b"\nendobj\n")
        x = o.tell()
        o.write(f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode())
        for p_ in pos:
            o.write(f"{p_:010d} 00000 n \n".encode())
        o.write(f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode())


def montar(carta_img, nombre, LW, LH, lado, arriba, salida, base, carta16=None):
    """Monta la carta en una lámina de LW × LH mm a 300 ppp: fondo, sombra de la hoja, crédito y emblema."""
    k = PPP / 25.4
    Wp, Hp, cw = medidas(LW, LH, lado)
    ch = round(cw * carta_img.height / carta_img.width)
    cx, cy = (Wp - cw) // 2, round((Hp - ch) * arriba)
    esc = LW / MAESTRA[1]

    # Fondo con la sombra de la hoja (cae al sureste, como la de las islas), calculada en pequeño.
    r = 8
    s = np.zeros((Hp // r + 1, Wp // r + 1), np.float32)
    d = 2.4 * esc * k / r
    s[round(cy / r + d):round((cy + ch) / r + d), round(cx / r + d):round((cx + cw) / r + d)] = 1
    s = ndi.gaussian_filter(s, 2.6 * esc * k / r)
    lam = np.empty((Hp, Wp, 3), np.uint8)
    rng = np.random.default_rng(1841)
    claro = np.array(FONDO, np.float32)
    oscuro = claro * (SOMBRA + (1 - SOMBRA) * 0.55)
    for j in range(0, Hp, 1024):
        n = min(1024, Hp - j)
        yy, xx = np.mgrid[j:j + n, 0:Wp].astype(np.float32)
        sj = ndi.map_coordinates(s, [yy / r, xx / r], order=1, mode="nearest")[..., None]
        # un punto de ruido antes de redondear: el degradado de la sombra no hace bandas
        lam[j:j + n] = np.clip(claro * (1 - sj) + oscuro * sj + rng.random((n, Wp, 1), np.float32), 0, 255)
    lam = Image.fromarray(lam)
    lam.paste(carta_img if carta_img.size == (cw, ch) else carta_img.resize((cw, ch), Image.LANCZOS), (cx, cy))

    # Pie: el crédito a la izquierda (nunca por debajo de 5 pt) y el emblema a la derecha, centrados en el margen.
    izq, der = cx / k, (cx + cw) / k
    abajo = (Hp - cy - ch) / k
    emb_mm = max(20.0 * esc, 9.0)
    centro = (cy + ch) / k + abajo * 0.52
    cuerpo = max(3.7 * esc, 5.0 * PT)
    lineas = partir(CREDITO, der - izq - emb_mm - 8 * esc, cuerpo)
    y0 = centro - (len(lineas) - 1) * cuerpo * 1.3 / 2 + cuerpo * 0.3
    textos = [(izq, y0 + i * cuerpo * 1.3, li, F_CRED, cuerpo, TINTA2, 0.016 * cuerpo, "l") for i, li in enumerate(lineas)]
    emb_x, emb_y = der - emb_mm, centro - emb_mm / 2
    hay_emblema = os.path.exists(EMBLEMA)

    # El pie se dibuja en la imagen. Salen tres archivos del mismo tamaño y los mismos píxeles: TIFF sin
    # pérdida (RGB de 8 bits, Deflate), JPEG (calidad 97, sin submuestreo de color, línea base) y un PDF que
    # envuelve ese JPEG. Todos con el perfil sRGB incrustado y los 300 ppp escritos.
    dib = ImageDraw.Draw(lam)
    for x, y, s_, fu, cu, color, inter, ancla in textos:
        texto_png(dib, (x * k, y * k), s_, fuente(fu, cu * k), color, inter * k, ancla)
    if hay_emblema:
        px = round(emb_mm * k)
        lam.paste(Image.new("RGB", (px, px), TINTA), (round(emb_x * k), round(emb_y * k)), emblema_mascara(px))
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    tif = os.path.join(salida, f"{base}_{nombre}_300ppp.tif")
    lam.save(tif, compression="tiff_adobe_deflate", dpi=(PPP, PPP), icc_profile=icc)
    jpg = os.path.join(salida, f"{base}_{nombre}_300ppp.jpg")
    lam.save(jpg, quality=JPEG_CALIDAD, subsampling=0, progressive=False, optimize=True, dpi=(round(PPP), round(PPP)),
             icc_profile=icc)
    pdf_de_jpeg(jpg, os.path.join(salida, f"{base}_{nombre}.pdf"), Wp / k, Hp / k, (Wp, Hp), icc)
    print(f"listo: {tif} (+ .jpg y .pdf)  {lam.size} px; {LW:.0f} × {LH:.0f} mm; carta de {cw / k:.0f} mm de ancho; "
          f"crédito a {cuerpo / PT:.1f} pt en {len(lineas)} línea(s)", flush=True)
    lam.resize((round(2000 * Wp / Hp), 2000), Image.LANCZOS).save(
        os.path.join(salida, f"{base}_{nombre}_vista-2000px.jpg"), quality=92)
    if carta16 is not None:
        # El máster, además, en 16 bits por canal: la luz del relieve se calcula con decimales y así no hace bandas.
        l16 = np.asarray(lam, np.uint16) * 257
        l16[cy:cy + ch, cx:cx + cw] = carta16
        f16 = os.path.join(salida, f"{base}_{nombre}_300ppp_16bits.tif")
        tifffile.imwrite(f16, l16, photometric="rgb", compression="zlib", predictor=True, rowsperstrip=64,
                         resolution=(PPP, PPP), resolutionunit="INCH", iccprofile=icc)
        print("listo:", f16, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=os.path.join(W, "salida"))
    ap.add_argument("--recortes", default=None, help="solo saca los tres recortes al 100 %% del A0 en esta carpeta")
    ap.add_argument("--prefijo", default="")
    ap.add_argument("--base", default="fitzroy-1841-relieve")
    ap.add_argument("--teselas", default="teselas", help="carpeta de las teselas de luz dentro de 1841/")
    ap.add_argument("--solo", default=None, help="solo estas láminas, separadas por comas (1000x1333mm, A0, A1…)")
    a = ap.parse_args()
    laminas = {n: (w, h, lado, arriba) for n, w, h, lado, arriba in
               [MAESTRA] + [(n, w, h, round(0.033 * w, 1), 0.40) for n, w, h in SERIE_A]}
    ancho_a0 = medidas(*laminas["A0"][:3])[2]

    def entera(ancho, bits):
        carta = Carta(ancho, a.teselas)
        print(f"carta {carta.Wd} × {carta.H} px; percentiles de luz {carta.perc.round(3)}", flush=True)
        img = np.empty((carta.H, carta.Wd, 3), np.uint16 if bits == 16 else np.uint8)
        for j in range(0, carta.H, 512):
            n = min(512, carta.H - j)
            img[j:j + n] = carta.region(j, j + n, 0, carta.Wd, bits)
            if (j // 512) % 4 == 3:
                print(f"  carta {j + n}/{carta.H}", flush=True)
        return img

    if a.recortes:
        carta = Carta(ancho_a0, a.teselas)
        os.makedirs(a.recortes, exist_ok=True)
        for nombre, (x, y) in RECORTES.items():
            i0, j0 = int(x * carta.esc) - 900, int(y * carta.esc) - 600
            f = os.path.join(a.recortes, f"{a.prefijo}{nombre}.png")
            Image.fromarray(carta.region(j0, j0 + 1200, i0, i0 + 1800)).save(f, dpi=(PPP, PPP))
            print("recorte:", f)
        return
    os.makedirs(a.salida, exist_ok=True)
    quiero = a.solo.split(",") if a.solo else POR_DEFECTO
    if MAESTRA[0] in quiero:
        # El máster tiene su propia piel, a su tamaño exacto: no se reescala nada.
        c16 = entera(medidas(*laminas[MAESTRA[0]][:3])[2], 16)
        c8 = Image.fromarray(((c16.astype(np.uint32) + 128) // 257).astype(np.uint8))
        montar(c8, MAESTRA[0], *laminas[MAESTRA[0]], a.salida, a.base, carta16=c16)
        del c16, c8
    serie = [n for n, _, _ in SERIE_A if n in quiero]
    if serie:
        # El A0 también tiene su piel a tamaño exacto; A1, A2 y A3 se reducen desde él.
        c8 = Image.fromarray(entera(ancho_a0, 8))
        for n in serie:
            montar(c8, n, *laminas[n], a.salida, a.base)


if __name__ == "__main__":
    main()
