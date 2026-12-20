# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Une las teselas del render de frente y saca las láminas por tamaño de la serie A.

Las teselas (lamina.sh → 04_blender.py --tesela) son PNG de 16 bits, llevan en el nombre su esquina
inferior izquierda en píxeles y tienen 24 px de solape; aquí se funden con una rampa para que no se
note la costura del quitarruido.

Uso:
  .venv/bin/python -I 06_lamina.py --teselas salida/lamina-a0 --ancho 14043 --tamanos A0,A1 --ajuste A1:0.92
  .venv/bin/python -I 06_lamina.py --teselas salida/lamina-a2 --ancho 7016 --tamanos A2,A3 --recortes ""

Por cada tamaño escribe, a 300 ppp y con el pie de atribución:
  <pieza>_A0_300ppp.tif   RGB de 8 bits, Deflate, perfil sRGB incrustado y resolución escrita
  <pieza>_A0_300ppp.jpg   calidad 97, sin submuestreo de color (4:4:4), línea base, sRGB y resolución
  <pieza>_A0.pdf          página exacta en mm que envuelve ese JPEG sin recomprimirlo
  <pieza>_A0_vista-2000px.png
y, del primero (el mayor), el máster de 16 bits (<pieza>_A0_300ppp_16bits.tif) y los recortes al 100 % y al 300 %.
"""
import argparse
import re
import sys
from pathlib import Path

import img2pdf
import numpy as np
import tifffile
from PIL import Image, ImageCms, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun as C  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
PPP = 300
SERIE_A = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297)}     # apaisado, mm
SOLAPE = 24
CALIDAD_JPEG = 97
# recortes del tamaño mayor: nombre → centro (fracción del ancho, fracción del alto desde arriba)
RECORTES = {"veta-y-borde-de-capas": (0.335, 0.615), "rotulo-grabado": (0.545, 0.515), "cartela": (0.50, 0.835)}

# Pie de la lámina: la atribución exacta que pide cada licencia (ver LEEME, «Fuentes y licencias»).
PIE = [
    "ARCHIPIÉLAGO DE GALÁPAGOS · ECUADOR — mapa batimétrico de madera por capas · Art Galápagos, 2026 · No sirve para navegar",
    "Batimetría: Global Multi-Resolution Topography (GMRT) Synthesis, Ryan et al. (2009), doi:10.1029/2008GC002332, CC BY 4.0 · "
    "GEBCO Compilation Group (2021) GEBCO 2021 Grid, doi:10.5285/c6612cbe-50b3-0cff-e053-6c86abc09f8f · "
    "Costa: © OpenStreetMap contributors, ODbL 1.0",
    "Relieve: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 "
    "provided under COPERNICUS by the European Union and ESA; all rights reserved · "
    "Tipografías: Cormorant Garamond y Jost, SIL OFL 1.1",
]
PIE_PT = {"A0": 10, "A1": 7, "A2": 7, "A3": 6}          # cuerpo del pie en cada tamaño (nunca menos de 5 pt)


def srgb():
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def leer(f):
    """Tesela como uint16 (alto, ancho, 3)."""
    import cv2
    t = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
    if t is None:
        sys.exit(f"no se pudo leer {f}")
    t = t[..., :3][..., ::-1]                                 # BGR(A) → RGB
    if t.dtype == np.uint8:
        t = t.astype("uint16") * 257
    return t


def unir(carpeta, ancho):
    """Devuelve el cuadro completo en uint16 (alto, ancho, 3)."""
    teselas = []
    for f in sorted(carpeta.glob("t-x*-y*.png")):
        x0, y0 = (int(v) for v in re.match(r"t-x(\d+)-y(\d+)", f.name).groups())
        teselas.append((y0, x0, f))
    if not teselas:
        sys.exit(f"no hay teselas en {carpeta}")
    alto = max(y0 + Image.open(f).size[1] for y0, _, f in teselas)
    lienzo = np.zeros((alto, ancho, 3), "uint16")
    lleno = np.zeros((alto, ancho), bool)
    for y0, x0, f in teselas:
        t = leer(f)
        h, w = t.shape[:2]
        fila = alto - y0 - h                                 # Blender cuenta «y» desde abajo
        rx = np.clip((np.minimum(np.arange(w), w - 1 - np.arange(w)) + 0.5) / (2 * SOLAPE), 0, 1)
        ry = np.clip((np.minimum(np.arange(h), h - 1 - np.arange(h)) + 0.5) / (2 * SOLAPE), 0, 1)
        peso = (ry[:, None] * rx[None, :])[..., None].astype("float32")
        zona = lienzo[fila:fila + h, x0:x0 + w]
        ya = lleno[fila:fila + h, x0:x0 + w][..., None]
        mezcla = zona * (1 - peso) + t * peso
        zona[:] = np.where(ya, np.rint(mezcla), t).astype("uint16")
        lleno[fila:fila + h, x0:x0 + w] = True
    if not lleno.all():
        sys.exit(f"faltan teselas: {100 * (1 - lleno.mean()):.1f} % del cuadro sin cubrir")
    return lienzo


def a_8_bits(m16):
    """Pasa a 8 bits con un tramado mínimo (±½ nivel) para que los degradados del mar no hagan bandas."""
    rng = np.random.default_rng(7)
    out = np.empty(m16.shape, "uint8")
    for y in range(0, m16.shape[0], 1024):                    # por franjas, para no duplicar la memoria
        f = m16[y:y + 1024].astype("float32") / 257.0
        f += rng.random(f.shape, dtype="float32") - 0.5
        out[y:y + 1024] = np.clip(np.rint(f), 0, 255).astype("uint8")
    return out


def pie(tamano_px, tam, fondo):
    """Máscara del pie centrado en el margen inferior y la tinta que contrasta con la pared."""
    w, h = tamano_px
    px = PIE_PT[tam] / 72 * PPP
    fuente = ImageFont.truetype(str(C.DESCARGAS / "fuentes" / "Jost-500.ttf"), round(px))
    alto = round(len(PIE) * px * 1.5) + 4
    mascara = Image.new("L", (w, alto), 0)
    d = ImageDraw.Draw(mascara)
    if max(d.textlength(t, font=fuente) for t in PIE) > 0.94 * w:
        sys.exit(f"el pie no cabe en {tam} a {PIE_PT[tam]} pt")
    for i, t in enumerate(PIE):
        d.text((w / 2, i * px * 1.5), t, font=fuente, fill=255, anchor="ma")
    y0 = h - round(0.014 * h) - alto
    claro = fondo[y0:y0 + alto, w // 4:3 * w // 4].mean() > 110
    tinta = np.array((58, 50, 44) if claro else (226, 220, 210), "float32")
    return y0, np.asarray(mascara, "float32")[..., None] / 255.0, tinta


def con_pie(a8, tam):
    y0, m, tinta = pie((a8.shape[1], a8.shape[0]), tam, a8)
    zona = a8[y0:y0 + m.shape[0]]
    zona[:] = np.rint(zona * (1 - m) + tinta * m).astype("uint8")
    return a8


def guardar(a8, mm, base, tam):
    """TIFF, JPEG y PDF de un tamaño, más la vista de 2000 px."""
    im = Image.fromarray(a8)
    perfil = srgb()
    tif = base.with_name(f"{base.name}_{tam}_{PPP}ppp.tif")
    im.save(tif, compression="tiff_adobe_deflate", dpi=(PPP, PPP), icc_profile=perfil)
    jpg = tif.with_suffix(".jpg")
    Image.open(tif).save(jpg, quality=CALIDAD_JPEG, subsampling=0, progressive=False, optimize=True,
                         dpi=(PPP, PPP), icc_profile=perfil)
    pdf = base.with_name(f"{base.name}_{tam}.pdf")
    pagina = (img2pdf.mm_to_pt(mm[0]), img2pdf.mm_to_pt(mm[1]))
    pdf.write_bytes(img2pdf.convert(str(jpg), layout_fun=img2pdf.get_layout_fun(pagina)))
    vista = base.with_name(f"{base.name}_{tam}_vista-2000px.png")
    im.resize((2000, round(2000 * a8.shape[0] / a8.shape[1])), Image.LANCZOS).save(vista)
    for f in (tif, jpg, pdf):
        print(f"{f.name}: {a8.shape[1]} × {a8.shape[0]} px, {f.stat().st_size / 1e6:.0f} MB")
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teselas", required=True)
    ap.add_argument("--ancho", type=int, required=True)
    ap.add_argument("--tamanos", default="A0,A1")
    ap.add_argument("--salida", default="salida/laminas")
    ap.add_argument("--nombre", default="galapagos-madera")
    ap.add_argument("--recortes", default="si")
    ap.add_argument("--credito", default="", help="texto que se añade al final del pie (p. ej. la fuente de las texturas)")
    ap.add_argument("--ajuste", default="", help="p. ej. A1:0.92 → usa solo el 92 % central del máster en ese tamaño")
    a = ap.parse_args()
    ajuste = {t.split(":")[0]: float(t.split(":")[1]) for t in a.ajuste.split(",") if t}
    if a.credito:
        PIE[-1] += " · " + a.credito
    destino = Path(a.salida)
    destino.mkdir(parents=True, exist_ok=True)
    base = destino / a.nombre
    tamanos = a.tamanos.split(",")

    m16 = unir(Path(a.teselas), a.ancho)
    mayor = tamanos[0]
    px0 = tuple(round(v / 25.4 * PPP) for v in SERIE_A[mayor])
    if abs(m16.shape[1] - px0[0]) > 2 or abs(m16.shape[0] - px0[1]) > 2:
        sys.exit(f"el máster mide {m16.shape[1]} × {m16.shape[0]}, no {px0} ({mayor} a {PPP} ppp)")
    m16 = np.ascontiguousarray(m16[:px0[1], :px0[0]])          # la última tesela puede traer una fila de más
    limpio = a_8_bits(m16)                                    # sin pie: de aquí salen los demás tamaños

    # máster de 16 bits, con su pie
    y0, m, tinta = pie((m16.shape[1], m16.shape[0]), mayor, limpio)
    zona = m16[y0:y0 + m.shape[0]]
    zona[:] = np.rint(zona * (1 - m) + tinta * 257.0 * m).astype("uint16")
    f16 = base.with_name(f"{base.name}_{mayor}_{PPP}ppp_16bits.tif")
    tifffile.imwrite(f16, m16, photometric="rgb", compression="zlib", predictor=True, resolution=(PPP, PPP),
                     resolutionunit="INCH", iccprofile=srgb(), rowsperstrip=64)
    print(f"{f16.name}: 16 bits, {f16.stat().st_size / 1e6:.0f} MB")
    del m16, zona

    for i, tam in enumerate(tamanos):
        mm = SERIE_A[tam]
        px = (round(mm[0] / 25.4 * PPP), round(mm[1] / 25.4 * PPP))
        if i == 0:
            a8 = limpio.copy()
        else:
            im = Image.fromarray(limpio)
            if tam in ajuste:                                 # margen reajustado: recorte centrado del máster
                k = ajuste[tam]
                w, h = im.size
                im = im.crop((round(w * (1 - k) / 2), round(h * (1 - k) / 2), round(w * (1 + k) / 2), round(h * (1 + k) / 2)))
            a8 = np.array(im.resize(px, Image.LANCZOS))
        im = guardar(con_pie(a8, tam), mm, base, tam)
        if i == 0 and a.recortes:
            for nombre, (fx, fy) in RECORTES.items():
                cx, cy = int(fx * px[0]), int(fy * px[1])
                im.crop((cx - 1000, cy - 700, cx + 1000, cy + 700)).save(
                    base.with_name(f"{base.name}_{tam}_recorte-100_{nombre}.png"))
                im.crop((cx - 333, cy - 233, cx + 334, cy + 234)).resize((2001, 1401), Image.NEAREST).save(
                    base.with_name(f"{base.name}_{tam}_recorte-300_{nombre}.png"))


if __name__ == "__main__":
    main()
