# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""«Relieve esculpido»: el archipiélago de Galápagos como una placa modelada en pasta y pintada a mano.

El terreno es el real (Copernicus GLO-30 + GMRT). Aquí se «esculpe» y se «pinta»:
  · alturas: tierra muy exagerada sobre una losa, fondo marino tallado en terrazas que siguen
    la profundidad real, grumos y pinceladas en relieve, borde de placa irregular y redondeado;
  · pintura: ocres y verdes en tierra, azules en el mar, pintura oscura acumulada en los huecos
    y pincel seco claro en las aristas;
  · sello «ART GALÁPAGOS» hundido en una esquina.
Luego `esculpido_blender.py` lo fotografía en Cycles con luz de estudio.

Uso (desde esta carpeta):
    .venv/bin/python -I esculpido.py --px 1600               # borrador
    .venv/bin/python -I esculpido.py --px 8268 --final       # PNG transparente + PDF + vistas
"""
import argparse
import json
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # con «python -I» no entra sola
import terreno  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
AQUI = pathlib.Path(__file__).resolve().parent
TRAB = terreno.DESC / "trabajo"
FUENTES = terreno.DESC / "fuentes"
SALIDA = AQUI / "salida" / "relieve-esculpido"

LIENZO_MM = 700.0
PLACA_MM = 612.0                      # ancho de la placa dentro del lienzo
LON_C, LAT_C, ANCHO_GRADOS, PROP = -90.46, -0.38, 2.95, 0.84     # islas centrales; Darwin y Wolf quedan fuera
EX_TIERRA = 9.5                      # exageración vertical de la tierra
EX_MAR = 4.6                          # y del fondo marino
LOSA_KM = 1.4                         # escalón de la costa: la tierra es una losa pegada encima
PASO_TERRAZA = 200.0                  # m de profundidad entre terrazas talladas


REF = None      # (filas, columnas) de la versión aprobada: con ella, otro tamaño sale con las mismas manchas


def suave(a, s):
    return ndi.gaussian_filter(a, s) if s > 0.05 else a


def ruido(g, shape, escala, octavas=1):
    """Ruido suave ≈ N(0,1) con manchas de `escala` px."""
    ny, nx = shape
    tot = np.zeros(shape, np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octavas):
        e = max(1.5, escala / 2 ** o)
        h, w = int(ny / e) + 3, int(nx / e) + 3
        if REF:
            er = max(1.5, escala * REF[1] / nx / 2 ** o)
            h, w = int(REF[0] / er) + 3, int(REF[1] / er) + 3
        r = g.standard_normal((h, w)).astype(np.float32)
        r = ndi.zoom(r, (ny / (h - 2), nx / (w - 2)), order=3)[:ny, :nx]
        tot += amp * r
        norm += amp * amp
        amp *= 0.55
    return tot / np.sqrt(norm)


def grano(g, shape):
    """Ruido blanco. Con REF gasta los mismos números que la versión aprobada, para que lo demás coincida."""
    if REF and tuple(shape) != tuple(REF):
        semilla = int(abs(g.standard_normal(REF)[0, 0]) * 1e9)
        g = np.random.default_rng(semilla)
    return g.standard_normal(shape).astype(np.float32)


def pinceladas(g, shape, largo, ancho, curva):
    """Trazos de pincel: ruido estirado en dos direcciones, deformado y mezclado por zonas. ≈ N(0,1)."""
    ny, nx = shape
    yy, xx = np.mgrid[0:ny, 0:nx].astype(np.float32)
    dx = ruido(g, shape, curva * 6) * curva
    dy = ruido(g, shape, curva * 6) * curva
    res = np.zeros(shape, np.float32)
    zona = ruido(g, shape, curva * 9)
    pesos = [np.clip(0.5 + zona * 1.5, 0, 1), None]
    pesos[1] = 1 - pesos[0]
    for k, sig in enumerate(((ancho, largo), (largo, ancho))):
        r = ndi.gaussian_filter(grano(g, shape), sig)
        r /= r.std() + 1e-9
        r = ndi.map_coordinates(r, [yy + dy * (1 if k else -1), xx + dx], order=1, mode="reflect")
        res += r * pesos[k]
    return res


def mezcla(a, b, t):
    return a + (b - a) * t[..., None]


def color(rgb):
    c = np.asarray(rgb, np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def rampa(v, paradas):
    """Interpola colores lineales a lo largo de `paradas` [(valor, rgb)]."""
    xs = np.array([p[0] for p in paradas], np.float32)
    cs = np.stack([color(p[1]) for p in paradas])
    return np.stack([np.interp(v, xs, cs[:, k]) for k in range(3)], axis=-1).astype(np.float32)


def sello(shape, px_mm, g):
    """Máscara 0–1 del sello «ART GALÁPAGOS» (óvalo con el nombre), para hundirlo en la pasta."""
    ny, nx = shape
    w, h = int(96 * px_mm), int(34 * px_mm)
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    gro = max(1, int(0.8 * px_mm))
    d.rounded_rectangle([gro, gro, w - gro - 1, h - gro - 1], radius=h // 2, outline=255, width=gro)
    f1 = ImageFont.truetype(str(FUENTES / "OldStandard-Bold.ttf"), int(9.8 * px_mm))
    f2 = ImageFont.truetype(str(FUENTES / "OldStandard-Regular.ttf"), int(4.3 * px_mm))
    d.text((w / 2, h * 0.44), "ART GALÁPAGOS", font=f1, fill=255, anchor="mm")
    d.text((w / 2, h * 0.76), "·  M M X X V I  ·", font=f2, fill=255, anchor="mm")
    m = np.asarray(im, np.float32) / 255.0
    lleno = np.zeros(shape, np.float32)
    # esquina inferior derecha de la placa
    x0, y0 = int(nx * 0.065), int(ny * 0.925) - h      # esquina suroeste: mar hondo, sin islas
    lleno[y0:y0 + h, x0:x0 + w] = m
    return lleno, (x0, y0, w, h)


def esculpir(n, etiqueta, partes=False):
    """Prepara alturas, color, brillo y máscara. Devuelve los parámetros para Blender.

    Con `partes` guarda además la forma por separado (relieve, pinceladas, borde) y no pinta: es lo que
    usa `esculpido_stl.py` para sacar la pieza en yeso.
    """
    TRAB.mkdir(parents=True, exist_ok=True)
    g = np.random.default_rng(11)
    marco = terreno.Marco(LON_C, LAT_C, ANCHO_GRADOS, PROP, n)
    z, tierra = terreno.rejilla(marco, cache=TRAB / f"esc_terreno_{etiqueta}.npz")
    ny, nx = z.shape
    px_km = marco.ancho_km / nx
    e = nx / 7200.0                                   # escala de los detalles respecto al tamaño final
    es_tierra = tierra >= 0.5
    px_mm = nx / PLACA_MM

    # ── placa: rectángulo redondeado de borde irregular ──
    yy, xx = np.mgrid[0:ny, 0:nx].astype(np.float32)
    u, v = (xx / nx - 0.5) * 2, (yy / ny - 0.5) * 2 * (ny / nx)
    lim_x, lim_y, r = 0.958, 0.958 * ny / nx, 0.11
    qx, qy = np.abs(u) - (lim_x - r), np.abs(v) - (lim_y - r)
    sd = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r   # <0 dentro
    sd += ruido(g, z.shape, 520 * e, 2) * 0.013 + ruido(g, z.shape, 120 * e) * 0.004
    dentro_km = -sd * (nx / 2) * px_km                # km hacia dentro desde el borde
    alfa = np.clip(-sd * (nx / 2) / 1.2 + 0.5, 0, 1).astype(np.float32)
    del u, v, qx, qy, sd, xx, yy

    # ── alturas (km de maqueta) ──
    prof = np.maximum(-z, 0)
    # fondo: terrazas que siguen la profundidad real, con el pulso de la mano
    q = (prof + ruido(g, z.shape, 260 * e, 2) * 38.0) / PASO_TERRAZA
    fr = q - np.floor(q)
    esc = np.clip((fr - 0.30) / 0.40, 0, 1)
    esc = esc * esc * (3 - 2 * esc)
    terr = (np.floor(q) + esc) * PASO_TERRAZA
    prof_t = 0.28 * prof + 0.72 * terr
    h_mar = -EX_MAR * prof_t / 1000.0
    # tierra: una losa pegada encima, y sobre ella el relieve
    d_costa = ndi.distance_transform_edt(es_tierra) * px_km
    losa = LOSA_KM * (1 - np.exp(-d_costa / 0.55))
    h_tie = losa + EX_TIERRA * np.maximum(z, 0) / 1000.0
    h = np.where(es_tierra, h_tie, h_mar).astype(np.float32)
    del terr, q, fr, esc, prof_t, h_mar, h_tie, losa
    h = suave(h, 1.6 * e)

    # huella de la herramienta: grumos de la pasta y surcos del pincel (pequeños frente al relieve)
    grumos = ruido(g, z.shape, 46 * e, 3)
    trazos = pinceladas(g, z.shape, 34 * e, 2.2 * e, 26 * e)
    if partes:
        relieve = h + 0.10 * grumos
    h += 0.10 * grumos + 0.045 * trazos * np.where(es_tierra, 1.25, 1.0)

    # sello hundido
    ms, caja = sello(z.shape, px_mm, g)
    h -= suave(ms, 1.2 * e) * 0.9

    # borde de la placa: cae redondeado hasta la base
    base = float(h.min()) - 3.0
    rb = 7.0
    t = np.clip(dentro_km / rb, 0, 1)
    canto = np.sqrt(1 - (1 - t) ** 2)
    h = base + (h - base) * canto
    h = h.astype(np.float32)
    if partes:
        np.savez(TRAB / f"esc_{etiqueta}_partes.npz", h=h, relieve=relieve, dentro_km=dentro_km, tierra=tierra, z=z,
                 trazos=0.045 * trazos * np.where(es_tierra, 1.25, 1.0), base=base, ancho_km=marco.ancho_km,
                 caja=np.array(caja))
        return

    # ── pintura ──
    hs = suave(h, 2.5 * e)
    huecos = suave(hs, 7 * e) - hs                    # >0 en los huecos, <0 en las aristas
    huecos2 = suave(hs, 28 * e) - hs
    huecos = huecos / 0.12 + huecos2 / 0.5
    del hs, huecos2
    tr2 = pinceladas(g, z.shape, 60 * e, 4.0 * e, 40 * e)
    man = ruido(g, z.shape, 700 * e, 2)

    mar = rampa(prof, [(0, (150, 214, 226)), (150, (98, 186, 214)), (700, (64, 152, 204)), (1800, (46, 126, 190)),
                       (3000, (36, 104, 172)), (3800, (30, 88, 154))])
    mar = mezcla(mar, color((30, 150, 170)), np.clip(man * 0.16 + 0.04, 0, 0.3))          # zonas más verdosas
    mar *= (1 + 0.06 * tr2 + 0.03 * trazos + 0.07 * ruido(g, z.shape, 90 * e, 2))[..., None]
    mar = mezcla(mar, color((14, 44, 104)), np.clip(huecos * 0.85, 0, 0.88))              # pintura en los huecos
    seco = np.clip(-huecos * 0.55 - 0.25 + 0.22 * tr2, 0, 0.75)                          # pincel seco en las aristas
    mar = mezcla(mar, color((168, 214, 232)), seco)

    # tierra: ocres abajo, verdes en la parte húmeda (más al sur y al este), ocre tostado en las cumbres
    gy, gx = np.gradient(suave(z, 12 * e))
    barlovento = np.clip(0.5 + (gy - 0.35 * gx) / (np.hypot(gx, gy) + 1e-3) * 0.5, 0, 1)   # mira al sur-sureste
    del gx, gy
    alt = np.maximum(z, 0)
    humedo = np.clip((alt - 90) / 200, 0, 1) * np.clip((1250 - alt) / 350, 0, 1)
    humedo *= np.clip(0.42 + 0.75 * barlovento + 0.25 * ruido(g, z.shape, 150 * e, 2), 0, 1)
    tie = rampa(alt, [(0, (238, 212, 150)), (60, (226, 184, 104)), (300, (214, 160, 80)), (800, (196, 134, 66)),
                      (1300, (168, 106, 58)), (1700, (146, 90, 54))])
    verde = rampa(alt, [(100, (158, 178, 64)), (450, (98, 154, 52)), (1000, (58, 120, 48))])
    tie = mezcla(tie, verde, np.clip(humedo * 1.15, 0, 0.94))
    tie *= (1 + 0.08 * tr2 + 0.04 * trazos + 0.08 * ruido(g, z.shape, 70 * e, 2))[..., None]
    tie = mezcla(tie, color((104, 66, 34)), np.clip(huecos * 0.3, 0, 0.26))
    seco_t = np.clip(-huecos * 0.5 - 0.2 + 0.25 * tr2, 0, 0.7)
    tie = mezcla(tie, color((246, 232, 190)), seco_t)

    # el fondo de las calderas se aclara (ceniza clara), para que no queden como agujeros negros
    hoyo = np.clip((suave(alt, 40 * e) - alt - 60) / 160, 0, 1) * (alt > 500)
    tie = mezcla(tie, color((226, 204, 160)), suave(hoyo.astype(np.float32), 2 * e) * 0.6)
    borde_costa = np.clip(tierra, 0, 1)
    pint = mezcla(mar, tie, borde_costa)
    del mar, tie, verde
    # canto de la placa: el azul se gasta y asoma el yeso
    gasto = np.clip(1 - dentro_km / 3.2, 0, 1) * np.clip(0.55 + 0.5 * tr2, 0, 1)
    pint = mezcla(pint, color((226, 224, 212)), gasto * 0.8)
    # sello: pintura oscura dentro de la marca
    pint = mezcla(pint, color((14, 40, 92)), np.clip(suave(ms, 0.8 * e) * 0.92, 0, 1))
    pint = np.clip(pint, 0, 1)
    srgb = np.where(pint <= 0.0031308, pint * 12.92, 1.055 * np.power(pint, 1 / 2.4) - 0.055)
    Image.fromarray((srgb * 255 + 0.5).astype(np.uint8)).save(TRAB / f"esc_{etiqueta}_color.png")
    del pint, srgb

    # brillo: satinado, más mate en el pincel seco y más brillante donde la pintura es gruesa
    rug = np.clip(0.36 + 0.10 * tr2 + 0.16 * np.where(es_tierra, seco_t, seco) - 0.10 * np.clip(huecos, 0, 1), 0.18, 0.7)
    Image.fromarray((rug * 255).astype(np.uint8)).save(TRAB / f"esc_{etiqueta}_rugosidad.png")
    # relieve fino para el «bump»: grano de la pasta y pelos del pincel
    fino = ruido(g, z.shape, 5 * e, 2) * 0.5 + pinceladas(g, z.shape, 22 * e, 1.0 * e, 14 * e)
    fino = np.clip(fino * 0.16 + 0.5, 0, 1)
    Image.fromarray((fino * 65535).astype(np.uint16)).save(TRAB / f"esc_{etiqueta}_fino.png")
    Image.fromarray((alfa * 255 + 0.5).astype(np.uint8)).save(TRAB / f"esc_{etiqueta}_alfa.png")
    np.save(TRAB / f"esc_{etiqueta}_h.npy", h)
    return dict(base=base, ancho_km=marco.ancho_km, nx=nx, ny=ny, marco=marco)


def renderizar(info, etiqueta, px, muestras, malla_max, vista, salida, tif16=None):
    h = np.load(TRAB / f"esc_{etiqueta}_h.npy")
    alfa = np.asarray(Image.open(TRAB / f"esc_{etiqueta}_alfa.png"), np.float32) / 255
    f = max(1.0, h.shape[1] / malla_max)
    if f > 1:
        h = ndi.zoom(suave(h, 0.3 * f), 1 / f, order=1)
        alfa = ndi.zoom(alfa, 1 / f, order=1)
    np.save(TRAB / f"esc_{etiqueta}_malla.npy", h.astype(np.float32))
    np.save(TRAB / f"esc_{etiqueta}_malla_alfa.npy", (alfa > 0.02))
    par = dict(h=str(TRAB / f"esc_{etiqueta}_malla.npy"), dentro=str(TRAB / f"esc_{etiqueta}_malla_alfa.npy"),
               color=str(TRAB / f"esc_{etiqueta}_color.png"), rugosidad=str(TRAB / f"esc_{etiqueta}_rugosidad.png"),
               fino=str(TRAB / f"esc_{etiqueta}_fino.png"), alfa=str(TRAB / f"esc_{etiqueta}_alfa.png"),
               ancho_km=info["ancho_km"], base=info["base"], lienzo=LIENZO_MM / PLACA_MM, px=px,
               muestras=muestras, vista=vista, salida=str(salida))
    if tif16:
        par["tif16"] = str(tif16)
    terreno.blender(AQUI / "esculpido_blender.py", par)


def pdf_con_transparencia(png, pdf, lado_mm):
    """PDF de una página con la imagen y su transparencia (máscara suave)."""
    import io
    import pymupdf
    im = Image.open(png).convert("RGBA")
    rgb, a = io.BytesIO(), io.BytesIO()
    im.convert("RGB").save(rgb, "JPEG", quality=96, subsampling=0)
    Image.frombytes("L", im.size, im.getchannel("A").tobytes()).save(a, "PNG")    # sin perfil: es una máscara
    lado = lado_mm * 72 / 25.4
    doc = pymupdf.open()
    pag = doc.new_page(width=lado, height=lado)
    pag.insert_image(pag.rect, stream=rgb.getvalue(), mask=a.getvalue())
    doc.set_metadata({"title": "Galápagos · relieve esculpido", "author": "Art Galápagos"})
    doc.save(pdf, deflate=True)


SERIE_A = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420)}


def formatos(png, sal, base, tif16=None):
    """De la cenital terminada salen los archivos de imprenta: el lienzo cuadrado con transparencia
    (PNG, TIFF, JPEG sobre blanco, PDF) y la serie A en vertical, con la placa centrada sobre blanco
    (TIFF, JPEG y un PDF que envuelve el JPEG sin recomprimirlo). El A0 se amplía; los demás se reducen."""
    import pymupdf
    im = Image.open(png).convert("RGBA")
    ppp = round(im.width / LIENZO_MM * 25.4)
    tam = f"{LIENZO_MM:g}x{LIENZO_MM:g}mm"
    nat = sal / f"{base}_{tam}_{ppp}ppp"
    im.save(f"{nat}.png", dpi=(ppp, ppp))
    terreno.guardar_master(im, nat, ppp)
    pdf_con_transparencia(f"{nat}.png", sal / f"{base}_{tam}.pdf", LIENZO_MM)
    if tif16 and pathlib.Path(tif16).exists():        # el de Blender, con su resolución y su perfil escritos
        import tifffile
        from PIL import ImageCms
        with tifffile.TiffFile(tif16) as t:
            a, extra = t.asarray(), t.pages[0].extrasamples
        tifffile.imwrite(f"{nat}_16bits.tif", a, photometric="rgb", compression="zlib", predictor=True,
                         extrasamples=extra, resolution=(ppp, ppp), resolutionunit="INCH",
                         iccprofile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
        del a
    blanco = Image.new("RGB", im.size, (255, 255, 255))
    blanco.paste(im, mask=im.getchannel("A"))
    del im
    MM = 72 / 25.4
    for nombre, (w, h) in SERIE_A.items():
        lado, alto = round(w / 25.4 * 300), round(h / 25.4 * 300)
        pag = Image.new("RGB", (lado, alto), (255, 255, 255))
        pag.paste(blanco.resize((lado, lado), Image.LANCZOS), (0, (alto - lado) // 2))
        terreno.guardar_master(pag, sal / f"{base}_{nombre}_300ppp", 300)
        del pag
        doc = pymupdf.open()
        hoja = doc.new_page(width=w * MM, height=h * MM)
        hoja.insert_image(hoja.rect, filename=str(sal / f"{base}_{nombre}_300ppp.jpg"))
        doc.set_metadata({"title": "Galápagos · relieve esculpido", "author": "Art Galápagos"})
        doc.save(sal / f"{base}_{nombre}.pdf")
        print("   ", nombre, lado, alto, f"{ppp * LIENZO_MM / w:.0f} ppp de render")
    (sal / "vistas").mkdir(exist_ok=True)
    (sal / "recortes").mkdir(exist_ok=True)
    blanco.resize((2400, 2400), Image.LANCZOS).save(sal / "vistas" / f"{base}-vista.png")
    for nom, (fx, fy) in {"recorte-1-isabela": (0.27, 0.50), "recorte-2-santa-cruz": (0.60, 0.56),
                          "recorte-3-sello": (0.20, 0.72)}.items():
        x, y = int(fx * blanco.width), int(fy * blanco.height)
        blanco.crop((x - 1000, y - 700, x + 1000, y + 700)).save(sal / "recortes" / f"{base}_{tam}_{nom}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--px", type=int, default=1600, help="lado de la imagen cenital")
    ap.add_argument("--muestras", type=int, default=96)
    ap.add_argument("--malla", type=int, default=3000)
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--solo", default=None, help="cenital | trescuartos | formatos (solo rehace los archivos de imprenta)")
    ap.add_argument("--salida", default=str(SALIDA))
    a = ap.parse_args()
    sal = pathlib.Path(a.salida)
    sal.mkdir(parents=True, exist_ok=True)
    nombre = "galapagos-relieve-esculpido" + ("" if a.final else f"-borrador{a.px}")
    crudo = TRAB / f"esc_{a.px}_cenital.png" if a.final else sal / f"{nombre}.png"
    crudo16 = str(crudo).replace(".png", "_16bits.tif")
    if a.solo == "formatos":
        formatos(crudo, sal, nombre, crudo16)
        print("LISTO", sal)
        return
    n = int(round(a.px * PLACA_MM / LIENZO_MM))            # la textura, al tamaño al que se verá
    etiqueta = str(a.px)
    info = esculpir(n, etiqueta)
    if a.solo in (None, "cenital"):
        renderizar(info, etiqueta, a.px, a.muestras, a.malla, "cenital", crudo, crudo16 if a.final else None)
        if a.final:
            formatos(crudo, sal, nombre, crudo16)
        else:
            im = Image.open(crudo)
            blanco = Image.new("RGB", im.size, (255, 255, 255))
            blanco.paste(im, mask=im.getchannel("A"))
            blanco.resize((2400, 2400), Image.LANCZOS).save(sal / f"{nombre}-vista.png")
    if a.solo in (None, "trescuartos"):
        renderizar(info, etiqueta, max(1200, a.px // 2), a.muestras, a.malla, "trescuartos",
                   sal / f"{nombre}-tres-cuartos.png")
    print("LISTO", sal)


if __name__ == "__main__":
    main()
