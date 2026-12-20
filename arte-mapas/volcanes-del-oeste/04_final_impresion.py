# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Volcanes del oeste · paso 4 (impresión): másteres 16 bits, TIFF, JPEG 4:4:4, PDF y verificación.

Ensambla las teselas 1:1 de Blender (`trabajo/teselas_final/`), aplica la curva de luz natural
(sombras arrojadas sobre el mar anchas y translúcidas, grano original del papel de 1953 intacto)
y genera en `final/` los archivos de imprenta para TODAS las versiones entregadas:

  - volcanes-del-oeste-violaceo       → A3 vertical (297 × 420 mm, 300 ppp, mapa 1:1 = 3100 × 4384 px)
  - volcanes-del-oeste-calido         → A3 vertical (297 × 420 mm, 300 ppp, mapa 1:1 = 3100 × 4384 px)
  - volcanes-del-oeste-calderas-norte → A4 vertical (210 × 297 mm, 300 ppp, mapa 1:1 = 2080 × 2942 px)

Para cada versión guarda (según FORMATOS.md):
  - *_300ppp_16bit.tif  Máster RGB 16 bits/canal sin pérdida (Deflate), perfil sRGB ICC, 300 ppp
  - *_300ppp.tif        RGB 8 bits sin pérdida (Deflate), perfil sRGB ICC, 300 ppp
  - *_300ppp.jpg        JPEG calidad 97, 4:4:4 (subsampling=0), línea base, sRGB ICC, 300 ppp (desde el TIFF)
  - *_<A>.pdf           PDF de imprenta con página exacta en mm envolviendo la imagen sin recomprimir

Y saca los 3 recortes de verificación de 1500 × 1000 px al 100 % y al 300 % del archivo final.

Uso (detrás del candado de memoria si convive con otros procesos grandes):
  /usr/bin/lockf -k /tmp/art-galapagos-memoria.lock nice -n 10 \
    /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I \
    arte-mapas/volcanes-del-oeste/04_final_impresion.py
"""
import io
import json
import os
import subprocess
import tempfile
import zlib
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageCms, ImageDraw, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
TRABAJO = AQUI / "trabajo"
TESELAS = TRABAJO / "teselas_final"
FUENTES = AQUI / "descargas" / "fuentes"
EMBLEMA_SVG = Path(os.environ.get(
    "EMBLEMA_SVG",
    "/Users/julian/.orca/bots/sosgalapagos/entregas/carta-galapagos/emblema-art-galapagos.svg",
))
ENTREGA = Path("/Users/julian/.orca/bots/sosgalapagos/entregas/relieve-sobre-carta/volcanes-del-oeste")
FINAL_DIR = ENTREGA / "final"
AVANCES_DIR = ENTREGA / "avances"
VERIF_DIR = FINAL_DIR / "verificacion"

# Perfil sRGB oficial (IEC 61966-2.1)
SRGB_PATH = Path("/System/Library/ColorSync/Profiles/sRGB Profile.icc")
if SRGB_PATH.exists():
    SRGB_ICC = SRGB_PATH.read_bytes()
else:
    SRGB_ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()

PALETAS = {
    "violaceo": {
        "papel": np.array([0.815, 0.768, 0.815], np.float32),
        "luz_alta": np.array([0.968, 0.922, 0.858], np.float32),
        "sombra": np.array([0.35, 0.27, 0.33], np.float32),
        "tinta_tinte": np.array([0.19, 0.15, 0.19], np.float32),
        "margen_f": np.array([0.805, 0.758, 0.805], np.float32),
        "marco_rgb": (74, 62, 74),
        "texto_rgb": (58, 48, 60),
        "texto2_rgb": (94, 82, 96),
        "peso_cielo": 0.42,
        "fuerza_sombra_tierra": 0.96,
        "fuerza_sombra_mar": 0.48,
        "fuerza_luz": 0.68,
        "saturacion_orig": 0.14,
    },
    "calido": {
        "papel": np.array([0.892, 0.845, 0.778], np.float32),
        "luz_alta": np.array([0.985, 0.958, 0.902], np.float32),
        "sombra": np.array([0.37, 0.31, 0.26], np.float32),
        "tinta_tinte": np.array([0.19, 0.16, 0.13], np.float32),
        "margen_f": np.array([0.882, 0.835, 0.768], np.float32),
        "marco_rgb": (76, 65, 55),
        "texto_rgb": (60, 50, 42),
        "texto2_rgb": (100, 88, 76),
        "peso_cielo": 0.42,
        "fuerza_sombra_tierra": 0.96,
        "fuerza_sombra_mar": 0.48,
        "fuerza_luz": 0.64,
        "saturacion_orig": 0.18,
    },
}


def cargar_fuente(nombre, tam):
    p = FUENTES / nombre
    if p.exists():
        return ImageFont.truetype(str(p), tam)
    return ImageFont.load_default(size=tam)


def rasterizar_emblema(tam_px, color_rgb):
    if not EMBLEMA_SVG.exists():
        return None
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        tmp = tf.name
    try:
        subprocess.run(
            ["rsvg-convert", "-w", str(tam_px), "-h", str(tam_px), str(EMBLEMA_SVG), "-o", tmp],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        em = Image.open(tmp).convert("RGBA")
        arr = np.asarray(em, dtype=np.uint8).copy()
        arr[..., 0] = color_rgb[0]
        arr[..., 1] = color_rgb[1]
        arr[..., 2] = color_rgb[2]
        return Image.fromarray(arr, "RGBA")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def ensamblar_teselas():
    meta = json.loads((TESELAS / "teselas.json").read_text())
    Rx, Ry, T = int(meta["ancho"]), int(meta["alto"]), int(meta["tesela"])
    sol = np.empty((Ry, Rx), dtype=np.float32)
    cielo = np.empty((Ry, Rx), dtype=np.float32)

    # Primero lee (0, 0) para obtener la referencia exacta de mar libre plano
    d0 = np.load(TESELAS / "t_00_00.npz")
    sol_ref = float(np.median(d0["sol"][20:220, 20:220]))
    cielo_ref = float(np.median(d0["cielo"][20:220, 20:220]))
    print(f"Teselas {Rx}×{Ry} (T={T}) · mar libre exacto: sol={sol_ref:.5f}, cielo={cielo_ref:.5f}", flush=True)

    filas = list(range(0, Ry, T))
    cols = list(range(0, Rx, T))
    for r_idx, j in enumerate(filas):
        for c_idx, i in enumerate(cols):
            j1, i1 = min(Ry, j + T), min(Rx, i + T)
            d = np.load(TESELAS / f"t_{r_idx:02d}_{c_idx:02d}.npz")
            if "mar_abierto" in d:
                sol[j:j1, i:i1] = sol_ref
                cielo[j:j1, i:i1] = cielo_ref
            else:
                sol[j:j1, i:i1] = d["sol"].astype(np.float32)
                cielo[j:j1, i:i1] = d["cielo"].astype(np.float32)

    # Comprueba continuidad en las uniones de teselas
    max_salto = 0.0
    for j in filas[1:]:
        salto = float(np.percentile(np.abs(sol[j, :] - sol[j - 1, :]), 99))
        max_salto = max(max_salto, salto)
    for i in cols[1:]:
        salto = float(np.percentile(np.abs(sol[:, i] - sol[:, i - 1]), 99))
        max_salto = max(max_salto, salto)
    print(f"Continuidad entre teselas (p99 salto en sol): {max_salto:.5f}", flush=True)
    return sol, cielo, sol_ref, cielo_ref


def componer_mapa_float(carta_u8, sol, cielo, z_rec, pal, sol_ref, cielo_ref):
    """Composición en float32 [0, 1] con grano del papel conservado y sombras marinas translúcidas."""
    rgb = carta_u8.astype(np.float32) / 255.0
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]

    # Conserva todos los grises antialias de la tinta y el grano real del papel de 1953 (sin recortar altas luces)
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    sat_w = pal["saturacion_orig"] * np.clip(1.0 - (chroma - 0.18) * 3.0, 0.0, 1.0)
    base_desat = lum[..., None] * (1.0 - sat_w[..., None]) + rgb * sat_w[..., None]

    # Sin dividir por < 1: preserva el grano fino de la fibra del papel en toda la hoja
    t = np.clip(base_desat, 0.0, 1.0)
    piel = pal["tinta_tinte"] + (pal["papel"] - pal["tinta_tinte"]) * t

    # Luz física normalizada al mar abierto plano = 1.0
    ls = sol / max(sol_ref, 1e-5)
    lc = cielo / max(cielo_ref, 1e-5)
    ps = pal["peso_cielo"]
    L_raw = (1.0 - ps) * ls + ps * lc

    # Transición suave tierra/mar (σ = 6 px) para que las sombras sobre el mar sean anchas,
    # suaves y translúcidas (como papel fotografiado) sin ninguna costura en la línea de costa.
    tierra_m = (z_rec > 0.5).astype(np.float32)
    w_tierra = np.clip(ndi.gaussian_filter(tierra_m, sigma=6.0) * 1.35, 0.0, 1.0)

    # En tierra: contraste escultórico suave pero profundo en las calderas
    s_tierra = np.clip(L_raw, 0.0, 1.0) ** 0.90
    s_tierra = 1.0 - (1.0 - s_tierra) * pal["fuerza_sombra_tierra"]

    # En mar: penumbra suavizada (σ = 3,5 px) y translúcida para leer sondas y rótulos con claridad
    L_mar_suave = ndi.gaussian_filter(np.clip(L_raw, 0.0, 1.0), sigma=3.5)
    s_mar = 1.0 - (1.0 - L_mar_suave ** 0.85) * pal["fuerza_sombra_mar"]

    s_comb = w_tierra * s_tierra + (1.0 - w_tierra) * s_mar
    mult_sombra = pal["sombra"] + (1.0 - pal["sombra"]) * s_comb[..., None]
    res = piel * mult_sombra

    # Luces altas cálidas en laderas orientadas al NO y paredes internas SE de las calderas
    # (la tinta oscura no se aclara; el grano del papel sigue visible)
    exceso = np.clip((L_raw - 1.0) / 0.88, 0.0, 1.0)
    exceso = (1.0 - np.exp(-2.1 * exceso)) / (1.0 - np.exp(-2.1))
    peso_papel = np.clip((lum - 0.35) / 0.48, 0.0, 1.0) * w_tierra
    k_luz = (exceso * pal["fuerza_luz"] * peso_papel)[..., None]
    res = res + (pal["luz_alta"] - res) * k_luz

    return np.clip(res, 0.0, 1.0)


def grano_papel_margen(h, w, base_rgb_f, semilla=1953):
    """Genera textura orgánica sutil de papel de algodón para el margen, a juego con el escaneo."""
    rng = np.random.default_rng(semilla)
    ruido = rng.normal(0.0, 0.0085, (h, w)).astype(np.float32)
    # Mezcla grano fino + leve fibra suave (como papel escaneado a 300 ppp)
    fibra = ndi.gaussian_filter(ruido, sigma=1.1) * 0.75 + ruido * 0.25
    out = np.empty((h, w, 3), dtype=np.float32)
    out[..., 0] = base_rgb_f[0] + fibra
    out[..., 1] = base_rgb_f[1] + fibra * 0.96
    out[..., 2] = base_rgb_f[2] + fibra * 0.92
    return np.clip(out, 0.0, 1.0)


def montar_lamina_float(mapa_f, pal_k, hoja_px, recorte_orig, subtitulo_extra="", mostrar_red=True):
    """Monta el mapa 1:1 dentro de la hoja A exacta a 300 ppp, devolviendo float32 [0, 1]."""
    pal = PALETAS[pal_k]
    mh, mw = mapa_f.shape[:2]
    lw, lh = hoja_px
    x0 = (lw - mw) // 2
    y0 = x0  # margen superior igual al lateral (17 mm en A3 / A4)
    x1 = x0 + mw - 1
    y1 = y0 + mh - 1
    margen_inf = lh - y0 - mh

    # Hoja en float32 con grano sutil de papel de algodón en los márgenes
    hoja_f = grano_papel_margen(lh, lw, pal["margen_f"])
    hoja_f[y0:y0 + mh, x0:x0 + mw] = mapa_f

    # Capa vectorial/tipográfica (marco fino, coordenadas, emblema y pie) sobre canal alfa limpio
    overlay = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    sep = max(6, int(round(mw * 0.0042)))
    g_ext = max(2, int(round(mw / 900.0)))
    g_int = max(1, int(round(mw / 1500.0)))
    d.rectangle([x0, y0, x1, y1], outline=pal["marco_rgb"] + (255,), width=g_ext)
    d.rectangle([x0 - sep, y0 - sep, x1 + sep, y1 + sep], outline=pal["marco_rgb"] + (225,), width=g_int)

    if mostrar_red:
        rx0, ry0, rx1, ry1 = recorte_orig
        f_coord = cargar_fuente("Jost-400-Book.ttf", max(24, int(round(mw * 0.0115))))
        for label, y_orig in [("0°", 4960), ("1° S", 7310)]:
            if ry0 + 60 < y_orig < ry1 - 60:
                yp = y0 + (y_orig - ry0)
                tw = d.textlength(label, font=f_coord)
                d.text((x0 - sep - tw - 14, yp - f_coord.size * 0.6), label, font=f_coord, fill=pal["texto2_rgb"] + (255,))
                d.text((x1 + sep + 14, yp - f_coord.size * 0.6), label, font=f_coord, fill=pal["texto2_rgb"] + (255,))
        for label, x_orig in [("92° O", 1198), ("91° O", 3530)]:
            if rx0 + 40 < x_orig < rx1 - 60:
                xp = x0 + (x_orig - rx0)
                tw = d.textlength(label, font=f_coord)
                d.text((xp - tw / 2, y0 - sep - f_coord.size - 12), label, font=f_coord, fill=pal["texto2_rgb"] + (255,))

    pie_centro_y = y1 + sep + int(round((lh - (y1 + sep)) * 0.49))
    em_tam = int(round(margen_inf * 0.56))
    emblema = rasterizar_emblema(em_tam, pal["texto_rgb"])
    tx_izq = x0
    if emblema is not None:
        overlay.paste(emblema, (x0, pie_centro_y - em_tam // 2), emblema)
        tx_izq = x0 + em_tam + int(round(mw * 0.018))

    # Tipografía ≥ 7 pt a 300 ppp (1 pt = 4,167 px → 29+ px para créditos)
    f_tit = cargar_fuente("Jost-500-Medium.ttf", max(44, int(round(mw * 0.0195))))
    f_sub = cargar_fuente("CormorantGaramond-Regular.ttf", max(38, int(round(mw * 0.0175))))
    f_cre = cargar_fuente("CormorantGaramond-Regular.ttf", max(29, int(round(mw * 0.0120))))

    titulo = "V O L C A N E S   D E L   O E S T E"
    sub = "Isla Fernandina · Isla Isabela · Canal Bolívar" + (f"  —  {subtitulo_extra}" if subtitulo_extra else "")
    cred1 = "Carta n.º 1375 del Almirantazgo británico (1953, de cartas EE. UU. 1942–1948), dominio público (Wikimedia Commons)."
    cred2 = "Relieve: Copernicus DEM GLO-30 © DLR / Airbus (UE / ESA) · Carta histórica con relieve moderno: no sirve para navegar."

    top_txt = pie_centro_y - em_tam // 2
    d.text((tx_izq, top_txt), titulo, font=f_tit, fill=pal["texto_rgb"] + (255,))
    d.text((tx_izq, top_txt + int(f_tit.size * 1.24)), sub, font=f_sub, fill=pal["texto2_rgb"] + (255,))
    y_cred = top_txt + int(f_tit.size * 1.24) + int(f_sub.size * 1.30)
    d.text((tx_izq, y_cred), cred1, font=f_cre, fill=pal["texto2_rgb"] + (255,))
    d.text((tx_izq, y_cred + int(f_cre.size * 1.22)), cred2, font=f_cre, fill=pal["texto2_rgb"] + (255,))

    ov = np.asarray(overlay, dtype=np.float32) / 255.0
    a = ov[..., 3:4]
    hoja_f = hoja_f * (1.0 - a) + ov[..., :3] * a
    return np.clip(hoja_f, 0.0, 1.0), (x0, y0)


def escribir_pdf_sin_recompresion(rgb_u8, mm_w, mm_h, icc_bytes, out_pdf):
    """Envuelve la imagen RGB 8 bits sin recompresión con pérdida (FlateDecode + ICC sRGB) en página exacta mm."""
    h, w = rgb_u8.shape[:2]
    pt_w = mm_w * 72.0 / 25.4
    pt_h = mm_h * 72.0 / 25.4
    img_z = zlib.compress(rgb_u8.tobytes(), level=6)
    icc_z = zlib.compress(icc_bytes, level=6)
    content = f"q {pt_w:.4f} 0 0 {pt_h:.4f} 0 0 cm /Im0 Do Q\n".encode("ascii")

    objs = []
    # 1: Catalog
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    # 2: Pages
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    # 3: Page
    objs.append(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pt_w:.4f} {pt_h:.4f}] "
        f"/Resources << /XObject << /Im0 5 0 R >> >> /Contents 4 0 R >>".encode("ascii")
    )
    # 4: Contents
    objs.append(
        f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream"
    )
    # 5: Image XObject (FlateDecode lossless RGB with sRGB ICCBased)
    objs.append(
        f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} "
        f"/ColorSpace [/ICCBased 6 0 R] /BitsPerComponent 8 /Filter /FlateDecode "
        f"/Length {len(img_z)} >>\nstream\n".encode("ascii") + img_z + b"\nendstream"
    )
    # 6: ICC profile stream
    objs.append(
        f"<< /N 3 /Alternate /DeviceRGB /Filter /FlateDecode /Length {len(icc_z)} >>\nstream\n".encode("ascii")
        + icc_z + b"\nendstream"
    )

    buf = io.BytesIO()
    buf.write(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, body in enumerate(objs, start=1):
        offsets.append(buf.tell())
        buf.write(f"{idx} 0 obj\n".encode("ascii"))
        buf.write(body)
        buf.write(b"\nendobj\n")
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    out_pdf.write_bytes(buf.getvalue())


def exportar_version(hoja_f, prefijo, tam_a, mm_size, dpi=300):
    """Guarda TIFF 16 bits, TIFF 8 bits, JPEG 97 4:4:4 baseline y PDF lossless en final/."""
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    mm_w, mm_h = mm_size

    # 1. Máster TIFF 16 bits por canal (sin pérdida Deflate + sRGB ICC + 300 ppp)
    u16 = np.clip(hoja_f * 65535.0 + 0.5, 0, 65535).astype(np.uint16)
    p_t16 = FINAL_DIR / f"{prefijo}_{tam_a}_{dpi}ppp_16bit.tif"
    tifffile.imwrite(
        str(p_t16), u16,
        photometric="rgb",
        compression="adobe_deflate",
        resolution=(dpi, dpi),
        resolutionunit="INCH",
        extratags=[(34675, "B", len(SRGB_ICC), SRGB_ICC, True)],
    )
    print(f"  TIFF 16b: {p_t16.name} ({u16.shape[1]}×{u16.shape[0]}, {p_t16.stat().st_size / 1e6:.1f} MB)", flush=True)

    # 2. TIFF 8 bits sin pérdida (Deflate + sRGB ICC + 300 ppp)
    u8 = np.clip(hoja_f * 255.0 + 0.5, 0, 255).astype(np.uint8)
    p_t8 = FINAL_DIR / f"{prefijo}_{tam_a}_{dpi}ppp.tif"
    tifffile.imwrite(
        str(p_t8), u8,
        photometric="rgb",
        compression="adobe_deflate",
        resolution=(dpi, dpi),
        resolutionunit="INCH",
        extratags=[(34675, "B", len(SRGB_ICC), SRGB_ICC, True)],
    )
    print(f"  TIFF  8b: {p_t8.name} ({p_t8.stat().st_size / 1e6:.1f} MB)", flush=True)

    # 3. JPEG calidad 97, 4:4:4 (subsampling=0), baseline (progressive=False), sRGB ICC, 300 ppp
    #    Sale directamente del TIFF 8 bits del mismo tamaño.
    im_t8 = Image.open(p_t8)
    p_jpg = FINAL_DIR / f"{prefijo}_{tam_a}_{dpi}ppp.jpg"
    im_t8.save(
        p_jpg,
        format="JPEG",
        quality=97,
        subsampling=0,
        progressive=False,
        optimize=True,
        dpi=(dpi, dpi),
        icc_profile=SRGB_ICC,
    )
    print(f"  JPEG  97: {p_jpg.name} ({p_jpg.stat().st_size / 1e6:.1f} MB)", flush=True)

    # 4. PDF de imprenta con página exacta en mm envolviendo la imagen sin recompresión con pérdida
    p_pdf = FINAL_DIR / f"{prefijo}_{tam_a}.pdf"
    escribir_pdf_sin_recompresion(u8, mm_w, mm_h, SRGB_ICC, p_pdf)
    print(f"  PDF  mm : {p_pdf.name} ({mm_w}×{mm_h} mm, {p_pdf.stat().st_size / 1e6:.1f} MB)", flush=True)

    return p_t8, p_jpg, u8


def generar_verificacion(p_t8, p_jpg, offset_mapa):
    """Extrae 3 recortes 1500×1000 al 100 % y los mismos al 300 % desde el TIFF final + chequeo JPEG."""
    VERIF_DIR.mkdir(parents=True, exist_ok=True)
    im_t = Image.open(p_t8).convert("RGB")
    im_j = Image.open(p_jpg).convert("RGB")

    # Comprueba diferencia TIFF vs JPEG (calidad 97, 4:4:4)
    diff = np.abs(np.asarray(im_t, np.int16) - np.asarray(im_j, np.int16))
    print(f"Verificación TIFF vs JPEG 97 (4:4:4): RMS={float(np.sqrt((diff**2).mean())):.2f}, p99={float(np.percentile(diff, 99)):.1f}, máx={int(diff.max())}", flush=True)

    ox, oy = offset_mapa
    # Tres zonas clave (1500 × 1000 px en coordenadas del archivo final A3):
    # 1. Tinta fina: Canal Bolívar, Caleta Tagus, costas y curvas de Darwin + Fernandina
    # 2. Relieve + sombras sobre el mar: Volcán Wolf, Cabo Berkeley, B. Banks y Volcán Darwin
    # 3. Texto pequeño: Bahía Elizabeth, Istmo Perry, Sierra Negra (sondas y avisos)
    zonas = [
        ("tinta-fina",       (ox + 730,  oy + 1280, ox + 2230, oy + 2280)),
        ("relieve-calderas", (ox + 900,  oy + 480,  ox + 2400, oy + 1480)),
        ("texto-pequeno",    (ox + 1320, oy + 1980, ox + 2820, oy + 2980)),
    ]
    for nom, caja in zonas:
        c100 = im_t.crop(caja)
        p100 = VERIF_DIR / f"recorte-100-{nom}.png"
        c100.save(p100, optimize=True)
        # Actualiza también avances/ para que coincidan con el render final de luz suave
        c100.save(AVANCES_DIR / f"recorte-100-{nom}.png", optimize=True)

        # Mismo centro al 300 % (500 × 333 px ampliados 3× por vecino más cercano → 1500 × 999 px)
        cx, cy = c100.width // 2, c100.height // 2
        c300 = c100.crop((cx - 250, cy - 167, cx + 250, cy + 166)).resize((1500, 999), Image.NEAREST)
        p300 = VERIF_DIR / f"recorte-300-{nom}.png"
        c300.save(p300, optimize=True)
        print(f"  Verificación {nom}: 100 % ({c100.size}) y 300 % ({c300.size})", flush=True)

    # Recorte comparativo TIFF vs JPEG al 300 % (mitad izquierda TIFF, mitad derecha JPEG)
    c_t = im_t.crop((ox + 1230, oy + 1613, ox + 1480, oy + 1946)).resize((750, 999), Image.NEAREST)
    c_j = im_j.crop((ox + 1480, oy + 1613, ox + 1730, oy + 1946)).resize((750, 999), Image.NEAREST)
    comp = Image.new("RGB", (1500, 999))
    comp.paste(c_t, (0, 0))
    comp.paste(c_j, (750, 0))
    comp.save(TRABAJO / "comp_tiff_vs_jpeg_300.png")


def main():
    aj = json.loads((TRABAJO / "ajuste.json").read_text())
    recorte_orig = aj["recorte"]
    margen = int(aj["margen"])
    Rx, Ry = int(aj["tamano_recorte"][0]), int(aj["tamano_recorte"][1])

    sol, cielo, sol_ref, cielo_ref = ensamblar_teselas()
    z_full = np.load(TRABAJO / "z_oeste.npy").astype(np.float32)
    z_rec = z_full[margen:margen + Ry, margen:margen + Rx]
    carta_u8 = np.asarray(Image.open(TRABAJO / "carta_recorte.png").convert("RGB"))
    assert carta_u8.shape[:2] == sol.shape == z_rec.shape

    # --- Versión 1: Violáceo volcánico · A3 vertical (297 × 420 mm = 3508 × 4961 px a 300 ppp) ---
    print("\n=== 1. Volcanes del oeste · Violáceo volcánico (A3 300 ppp) ===", flush=True)
    mapa_v = componer_mapa_float(carta_u8, sol, cielo, z_rec, PALETAS["violaceo"], sol_ref, cielo_ref)
    hoja_v, off_v = montar_lamina_float(mapa_v, "violaceo", (3508, 4961), recorte_orig)
    p_t8_v, p_jpg_v, u8_v = exportar_version(hoja_v, "volcanes-del-oeste-violaceo", "A3", (297.0, 420.0), dpi=300)
    # Actualiza vista 2000 px en avances/
    v_prev = Image.fromarray(u8_v, "RGB")
    v_prev.thumbnail((2000, 2000), Image.LANCZOS)
    v_prev.save(AVANCES_DIR / "01-volcanes-violaceo.png", optimize=True)
    generar_verificacion(p_t8_v, p_jpg_v, off_v)

    # --- Versión 2: Basalto y papel cálido · A3 vertical (297 × 420 mm = 3508 × 4961 px a 300 ppp) ---
    print("\n=== 2. Volcanes del oeste · Basalto y papel cálido (A3 300 ppp) ===", flush=True)
    mapa_c = componer_mapa_float(carta_u8, sol, cielo, z_rec, PALETAS["calido"], sol_ref, cielo_ref)
    hoja_c, _ = montar_lamina_float(mapa_c, "calido", (3508, 4961), recorte_orig)
    _, _, u8_c = exportar_version(hoja_c, "volcanes-del-oeste-calido", "A3", (297.0, 420.0), dpi=300)
    c_prev = Image.fromarray(u8_c, "RGB")
    c_prev.thumbnail((2000, 2000), Image.LANCZOS)
    c_prev.save(AVANCES_DIR / "02-volcanes-sepia-calido.png", optimize=True)

    # --- Versión 3: Encuadre cerrado (5 calderas) · A4 vertical (210 × 297 mm = 2480 × 3508 px a 300 ppp) ---
    # Recorte 1:1 = (540, 240, 2620, 3182) → 2080 × 2942 px nativos (300,0 ppp reales en A4)
    print("\n=== 3. Volcanes del oeste · Encuadre cerrado (A4 300 ppp) ===", flush=True)
    mapa_n = mapa_v[240:3182, 540:2620]
    hoja_n, _ = montar_lamina_float(
        mapa_n, "violaceo", (2480, 3508), recorte_orig,
        subtitulo_extra="Encuadre cerrado: las cinco calderas centrales",
        mostrar_red=False,
    )
    _, _, u8_n = exportar_version(hoja_n, "volcanes-del-oeste-calderas-norte", "A4", (210.0, 297.0), dpi=300)
    n_prev = Image.fromarray(u8_n, "RGB")
    n_prev.thumbnail((2000, 2000), Image.LANCZOS)
    n_prev.save(AVANCES_DIR / "03-calderas-norte-violaceo.png", optimize=True)

    print("\n¡Todos los archivos finales de impresión generados en:", FINAL_DIR, flush=True)


if __name__ == "__main__":
    main()
