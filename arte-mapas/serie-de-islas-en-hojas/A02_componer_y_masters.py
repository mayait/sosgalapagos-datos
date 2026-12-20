# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Serie A · paso 2: componer el relieve sobre los 4 planos reales de 1953 y exportar másters A3.

Para cada uno de los 4 planos 1:36 000 de Admiralty Chart No. 1375 (1953, dominio público):
  - Multiplica los pases de luz de Blender Cycles (_sol.png y _cielo.png) sobre el escaneo
    histórico original SIN deformar su tinta, protegiendo las letras, el marco graduado,
    la cartela de título, la rosa de los vientos y las barras de escala originales.
  - En el mar plano (y bajíos celadón originales) solo actúan las sombras arrojadas desde
    la costa.
  - Monta cada plano entero (con su marco original intacto) sobre una hoja A3 vertical
    (297 × 420 mm a 300 ppp = 3 508 × 4 961 px) con papel de archivo de 1953, emblema
    de Art Galápagos y atribución legal.
  - Exporta por hoja:
      * Máster TIFF sin pérdida (8 bits LZW con perfil sRGB incrustado y 300 ppp; y además
        TIFF de 16 bits para la hoja principal)
      * JPEG de muy alta calidad (calidad 96, 4:4:4, línea base, sRGB y 300 ppp)
      * Vista previa de 2000 px en avances/
  - Genera los montajes 2 × 2 y en fila a 2000 px y tres recortes de 1500 × 1000 px al
    100 % real de A3 (300 ppp) para inspección de tinta fina, relieve y texto pequeño.

Uso:
  nice -n 10 python -I A02_componer_y_masters.py --entrega <carpeta_entrega>
"""
import argparse
import io
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageCms, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DATA_A = BASE / "datos" / "serie_A"
HIST_DIR = BASE / "datos" / "fuentes_historicas"
RENDER_A = BASE / "render" / "serie_A"
FONT_DIR = BASE / "datos" / "fuentes"
ENTREGAS_DIR = Path(os.environ.get("ENTREGAS", "entregas"))
EMBLEMA_SVG = Path(os.environ.get("EMBLEMA_SVG", str(ENTREGAS_DIR / "carta-galapagos" / "emblema-art-galapagos.svg")))

SRGB_ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def cargar_fuente(nombre, tam):
    p = FONT_DIR / nombre
    if p.exists():
        return ImageFont.truetype(str(p), max(8, int(round(tam))))
    return ImageFont.load_default(size=max(8, int(round(tam))))


def texto_espaciado(draw, xy, texto, font, fill, tracking=0, anchor="mm"):
    if tracking <= 0:
        draw.text(xy, texto, font=font, fill=fill, anchor=anchor)
        return
    chars = list(texto)
    ws = [draw.textlength(c, font=font) for c in chars]
    tw = sum(ws) + tracking * max(0, len(chars) - 1)
    x, y = xy
    cx = x - tw / 2.0 if anchor[0] == "m" else (x - tw if anchor[0] == "r" else x)
    va = anchor[1] if len(anchor) > 1 else "m"
    for c, cw in zip(chars, ws):
        draw.text((cx, y), c, font=font, fill=fill, anchor="l" + va)
        cx += cw + tracking


def teselar_papel(w, h, tono=(244, 239, 226), fuerza=0.80):
    tile = np.asarray(Image.open(HIST_DIR / "papel_1953_tile.png").convert("RGB"), np.float32)
    media = tile.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
    grano = (tile - media) * fuerza
    th, tw = grano.shape[:2]
    tiled = np.tile(grano, (int(np.ceil(h / th)), int(np.ceil(w / tw)), 1))[:h, :w]
    return np.clip((np.array(tono, np.float32)[None, None, :] + tiled) / 255.0, 0.0, 1.0)


def rasterizar_emblema(tam_px, tinta=(44, 38, 32)):
    png = subprocess.check_output(["rsvg-convert", "-w", str(tam_px), "-h", str(tam_px), str(EMBLEMA_SVG)])
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    arr = np.asarray(im, np.uint8).copy()
    arr[..., 0], arr[..., 1], arr[..., 2] = tinta
    return Image.fromarray(arr, "RGBA")


def guardar_tiff_y_jpeg(arr_f32, ruta_base, dpi=300, guardar_16bits=False):
    """Guarda TIFF sin pérdida (8 bits LZW + sRGB + DPI), opcional 16 bits, y JPEG q=96 4:4:4."""
    ruta_base = Path(ruta_base)
    ruta_base.parent.mkdir(parents=True, exist_ok=True)
    arr_clip = np.clip(arr_f32, 0.0, 1.0)
    u8 = np.round(arr_clip * 255.0).astype(np.uint8)
    im8 = Image.fromarray(u8, "RGB")

    p_tif = ruta_base.with_suffix(".tif")
    im8.save(p_tif, format="TIFF", compression="tiff_lzw", dpi=(dpi, dpi), icc_profile=SRGB_ICC)

    if guardar_16bits:
        p_tif16 = ruta_base.parent / (ruta_base.name + "_16bit.tif")
        u16 = np.round(arr_clip * 65535.0).astype(np.uint16)
        tifffile.imwrite(
            str(p_tif16), u16, photometric="rgb", compression="deflate",
            resolution=(dpi, dpi), resolutionunit="INCH",
            extratags=[(34675, "B", len(SRGB_ICC), SRGB_ICC, False)],
        )

    p_jpg = ruta_base.with_suffix(".jpg")
    im8.save(
        p_jpg, format="JPEG", quality=96, subsampling=0, progressive=False,
        optimize=True, dpi=(dpi, dpi), icc_profile=SRGB_ICC,
    )
    return im8, p_tif, p_jpg


def componer_plano(nombre, pc, cfg_a):
    """Aplica el relieve de Blender al escaneo original de 1953 y lo monta en hoja A3 a 300 ppp."""
    meta = json.loads((DATA_A / f"{nombre}_meta.json").read_text(encoding="utf-8"))
    scan = np.asarray(Image.open(DATA_A / f"{nombre}_scan.png").convert("RGB"), np.float32) / 255.0
    H, W = scan.shape[:2]

    sol = np.asarray(Image.open(RENDER_A / f"{nombre}_sol.png"), np.float32)
    cie = np.asarray(Image.open(RENDER_A / f"{nombre}_cielo.png"), np.float32)
    if sol.shape != (H, W):
        sol = np.asarray(Image.fromarray(sol).resize((W, H), Image.BILINEAR), np.float32)
        cie = np.asarray(Image.fromarray(cie).resize((W, H), Image.BILINEAR), np.float32)

    # Máscara de tierra real desde el DEM alineado (recortado del padding 10 %)
    dem_pad = np.load(DATA_A / f"{nombre}_dem.npy")
    ph, pw = dem_pad.shape
    m = meta["margen_dem"]
    f0, f1 = m / (1.0 + 2.0 * m), (1.0 + m) / (1.0 + 2.0 * m)
    z_in = dem_pad[int(round(ph * f0)):int(round(ph * f1)), int(round(pw * f0)):int(round(pw * f1))]
    ys = np.linspace(0, z_in.shape[0] - 1, H)
    xs = np.linspace(0, z_in.shape[1] - 1, W)
    z_map = ndi.map_coordinates(z_in, np.meshgrid(ys, xs, indexing="ij"), order=1, mode="nearest")
    tierra = z_map > 0.6

    # Excluir el marco graduado exterior de cualquier sombreado (el marco queda 100 % plano e intacto)
    ml, mt, mr, mb = meta["margen_borde_px"]
    interior = np.zeros((H, W), np.float32)
    interior[mt:H - mb, ml:W - mr] = 1.0
    interior = ndi.gaussian_filter(interior, sigma=2.0)

    # Receta tonal Art Galápagos (sombra sepia cálida sobre litografía 1953)
    ps = 0.42
    tierra_in = tierra & (interior > 0.5)
    med_sol = float(np.median(sol[tierra_in]))
    med_cie = float(np.median(cie[tierra_in]))
    L = (1.0 - ps) * (sol / max(med_sol, 1e-6)) + ps * (cie / max(med_cie, 1e-6))
    p5, p50, p95 = np.percentile(L[tierra_in], [5, 50, 95])
    o5, o50, o95 = 0.22, 0.72, 1.06
    T_tierra = np.where(
        L < p50,
        o5 + (L - p5) * (o50 - o5) / max(p50 - p5, 1e-4),
        o50 + (L - p50) * (o95 - o50) / max(p95 - p50, 1e-4),
    )

    mar_libre = (~ndi.binary_dilation(tierra, iterations=35)) & (interior > 0.5)
    med_mar = float(np.median(L[mar_libre])) if mar_libre.any() else 1.0
    T_mar = np.clip(L / max(med_mar, 1e-6), 0.0, 1.0)
    T_mar = 1.0 - (1.0 - T_mar) * 0.72

    w_t = np.clip(ndi.gaussian_filter(tierra.astype(np.float32), 2.5) * 1.5, 0.0, 1.0)
    T = w_t * T_tierra + (1.0 - w_t) * T_mar
    # Fuera del marco graduado -> T = 1.0 (papel y marco intactos)
    T = interior * T + (1.0 - interior) * 1.0

    # Protección suave de tinta grabada (título, escalas, cotas, rosa de los vientos)
    lum = 0.30 * scan[..., 0] + 0.59 * scan[..., 1] + 0.11 * scan[..., 2]
    tinta = np.clip((0.68 - lum) / 0.38, 0.0, 1.0)

    tinte = np.array([0.30, 0.23, 0.16], np.float32)
    sh = np.clip(T, 0.0, 1.0)[..., None]
    res = scan * (tinte + (1.0 - tinte) * sh)
    papel_sol = np.array([0.99, 0.96, 0.89], np.float32)
    hl = np.clip((T - 1.0) * 0.50 * 3.8, 0.0, 0.38)[..., None] * (1.0 - 0.85 * tinta[..., None])
    res = res + (papel_sol - res) * hl
    # Devolver nitidez a la tinta grabada incluso en las sombras
    res = res * (1.0 - 0.36 * tinta[..., None]) + scan * (0.36 * tinta[..., None])
    res = np.clip(res, 0.0, 1.0)

    # --- Montaje en hoja A3 vertical (3508 × 4961 px a 300 ppp) ---
    W3, H3 = cfg_a["formato_a3_px"]
    hoja = teselar_papel(W3, H3, tono=(244, 239, 226), fuerza=0.75)

    # Área disponible para el plano (centrado con márgenes equilibrados de galería)
    mx = int(round(W3 * 0.068))          # ~20 mm a cada lado
    y_top_area = int(round(H3 * 0.092))  # ~39 mm cabecera editorial sutil
    y_bot_area = int(round(H3 * 0.875))  # ~52 mm pie editorial con emblema y atribución
    max_pw = W3 - 2 * mx
    max_ph = y_bot_area - y_top_area

    escala_fit = min(max_pw / float(W), max_ph / float(H))
    pw_fit = int(round(W * escala_fit))
    ph_fit = int(round(H * escala_fit))
    px0 = (W3 - pw_fit) // 2
    py0 = y_top_area + (max_ph - ph_fit) // 2

    # Redimensionar en float32 con Lanczos sin pérdida de precisión (nunca amplía >1.0x!)
    plano_pil = Image.fromarray(np.round(res * 255.0).astype(np.uint8), "RGB")
    if (pw_fit, ph_fit) != (W, H):
        plano_pil = plano_pil.resize((pw_fit, ph_fit), Image.LANCZOS)
    plano_arr = np.asarray(plano_pil, np.float32) / 255.0

    # Pegar en la hoja A3
    hoja[py0:py0 + ph_fit, px0:px0 + pw_fit] = plano_arr

    # Dibujar cabecera sutil, filete de plancha y pie con emblema Art Galápagos
    hoja_pil = Image.fromarray(np.round(hoja * 255.0).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(hoja_pil, "RGBA")
    tinta_c = (44, 38, 32, 255)
    tinta_s = (86, 78, 68, 240)
    s = H3 / 4961.0  # 1.0 a 300 ppp en A3

    # Filete de huella de plancha (1 px elegante rodeando el plano original)
    d.rectangle([px0 - 2, py0 - 2, px0 + pw_fit + 1, py0 + ph_fit + 1], outline=(110, 100, 88, 170), width=2)

    # Cabecera superior discreta (no compite con el título grabado del plano de 1953)
    f_k = cargar_fuente("Jost-500-Medium.ttf", 28 * s)
    f_t = cargar_fuente("OldStandard-Bold.ttf", 46 * s)
    f_sub = cargar_fuente("CormorantGaramond-Medium.ttf", 34 * s)

    yc_top = int(round(y_top_area * 0.50))
    texto_espaciado(d, (mx, yc_top - 10 * s), "GALAPAGOS ARCHIPELAGO", f_k, tinta_s, tracking=4.5 * s, anchor="lm")
    d.text((mx, yc_top + 28 * s), "Hydrographic Plans · Natural Scale 1 : 36,000", font=f_sub, fill=tinta_s, anchor="lm")

    texto_espaciado(d, (W3 / 2.0, yc_top - 14 * s), pc["titulo"], f_t, tinta_c, tracking=6.0 * s, anchor="mm")
    texto_espaciado(d, (W3 / 2.0, yc_top + 32 * s), f"{pc['isla']}  ·  {pc['hoja']}", f_sub, tinta_s, tracking=3.5 * s, anchor="mm")

    texto_espaciado(d, (W3 - mx, yc_top - 10 * s), "ADMIRALTY CHART NO. 1375", f_k, tinta_s, tracking=4.0 * s, anchor="rm")
    d.text((W3 - mx, yc_top + 28 * s), "1953 Edition · From U.S. Surveys to 1946", font=f_sub, fill=tinta_s, anchor="rm")

    # Pie editorial (emblema a la izquierda + atribución completa a la derecha)
    y_pie_top = y_bot_area + int(round(46 * s))
    pie_h = H3 - y_pie_top - int(round(75 * s))
    emb_sz = int(round(pie_h * 0.88))
    emb = rasterizar_emblema(emb_sz, tinta=(44, 38, 32))
    ey0 = y_pie_top + (pie_h - emb_sz) // 2
    hoja_pil.paste(emb, (mx, ey0), emb)

    f_b = cargar_fuente("Jost-500-Medium.ttf", 30 * s)
    f_leg = cargar_fuente("CormorantGaramond-Medium.ttf", 31 * s)
    f_leg2 = cargar_fuente("CormorantGaramond-Regular.ttf", 28 * s)

    tx = mx + emb_sz + int(round(42 * s))
    ym_pie = ey0 + emb_sz // 2
    texto_espaciado(d, (tx, ym_pie - 52 * s), "ART GALAPAGOS", f_b, tinta_c, tracking=5.5 * s, anchor="lm")
    d.text(
        (tx, ym_pie - 8 * s),
        f"{pc['isla'].title()} · {pc['titulo'].title()} — {pc['descripcion']}",
        font=f_leg, fill=tinta_c, anchor="lm"
    )
    d.text(
        (tx, ym_pie + 30 * s),
        "Original historical scan: British Admiralty Chart No. 1375 (1953, from U.S. Government charts to 1946, Public Domain)",
        font=f_leg2, fill=tinta_s, anchor="lm"
    )
    d.text(
        (tx, ym_pie + 64 * s),
        "Shaded relief: Copernicus DEM GLO-30 (© DLR e.V. / © Airbus, provided under COPERNICUS by the EU and ESA)",
        font=f_leg2, fill=tinta_s, anchor="lm"
    )

    ppp_real = round(W / (pw_fit / 300.0), 1)
    hoja_final = np.asarray(hoja_pil, np.float32) / 255.0
    info = {
        "nombre": nombre, "scan_px": [W, H], "montado_px": [pw_fit, ph_fit],
        "ppp_nativo_en_a3": ppp_real, "pos_plano": [px0, py0, pw_fit, ph_fit],
    }
    return hoja_final, info


def pegar_con_sombra(lienzo, im, x, y, r=14, dx=5, dy=9, a=88):
    W, H = lienzo.size
    w, h = im.size
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rectangle([x + dx, y + dy, x + w + dx, y + h + dy], fill=a)
    m = m.filter(ImageFilter.GaussianBlur(r))
    lienzo.paste(Image.new("RGB", (W, H), (88, 82, 74)), (0, 0), m)
    lienzo.paste(im, (x, y))
    ImageDraw.Draw(lienzo).rectangle([x, y, x + w - 1, y + h - 1], outline=(206, 200, 188), width=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entrega", required=True)
    args = ap.parse_args()

    cfg_a = json.loads((BASE / "serie_A_planos_1953.json").read_text(encoding="utf-8"))
    entrega = Path(args.entrega)
    dir_av = entrega / "serie-A-planos-1953" / "avances"
    dir_m = entrega / "serie-A-planos-1953" / "masters-A3"
    dir_av.mkdir(parents=True, exist_ok=True)
    dir_m.mkdir(parents=True, exist_ok=True)

    orden = ["bahia_academy", "bahia_stephens", "villamil", "bahia_elizabeth"]
    previews = []
    infos = {}
    hoja_destacada_im = None

    for idx, nombre in enumerate(orden, 1):
        pc = cfg_a["planos"][nombre]
        hoja_f32, info = componer_plano(nombre, pc, cfg_a)
        infos[nombre] = info
        es_destacada = (nombre == "bahia_stephens")
        base_m = dir_m / f"{idx:02d}-{nombre}_A3_300ppp"
        im8, p_tif, p_jpg = guardar_tiff_y_jpeg(hoja_f32, base_m, dpi=300, guardar_16bits=es_destacada)

        # Vista previa 2000 px
        prev = im8.copy()
        prev.thumbnail((2000, 2000), Image.LANCZOS)
        p_prev = dir_av / f"A{idx:02d}-{nombre}-1953.png"
        prev.save(p_prev)
        previews.append(prev)
        if es_destacada:
            hoja_destacada_im = im8
        print(f"Serie A [{idx}/4] {nombre}: {info['ppp_nativo_en_a3']} ppp nativos en A3 -> {p_tif.name}, {p_jpg.name}, {p_prev.name}")

    (entrega / "serie-A-planos-1953" / "resumen_masters.json").write_text(
        json.dumps(infos, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Montaje 2 × 2 y en fila a 2000 px
    pared = (232, 228, 221)
    tinta = (78, 72, 64)
    H2, gap, mt, mb, mx = 2000, 56, 86, 92, 90
    ch = (H2 - mt - mb - gap) // 2
    cw = int(round(ch * (previews[0].width / previews[0].height)))
    W2 = 2 * mx + 2 * cw + gap
    l2 = Image.new("RGB", (W2, H2), pared)
    for im, (cx, cy) in zip(previews, [(mx, mt), (mx + cw + gap, mt), (mx, mt + ch + gap), (mx + cw + gap, mt + ch + gap)]):
        pegar_con_sombra(l2, im.resize((cw, ch), Image.LANCZOS), cx, cy)
    d2 = ImageDraw.Draw(l2)
    d2.text((W2 / 2, 42), "A R T   G A L A P A G O S   ·   S E R I E S   A   ·   1 9 5 3   H Y D R O G R A P H I C   P L A N S", font=cargar_fuente("Jost-500-Medium.ttf", 20), fill=tinta, anchor="mm")
    d2.text((W2 / 2, H2 - 42), "Academy Bay · Stephens Bay · Villamil · Elizabeth Bay   |   Original 1953 1:36,000 Scan in A3", font=cargar_fuente("CormorantGaramond-Medium.ttf", 21), fill=(102, 95, 86), anchor="mm")
    l2.save(dir_av / "A05-montaje-serie-A-2x2.png")

    Wf, gap_f, mx_f, mt_f, mb_f = 2000, 34, 56, 78, 76
    cw_f = (Wf - 2 * mx_f - 3 * gap_f) // 4
    ch_f = int(round(cw_f * (previews[0].height / previews[0].width)))
    Hf = mt_f + ch_f + mb_f
    lf = Image.new("RGB", (Wf, Hf), pared)
    for k, im in enumerate(previews):
        pegar_con_sombra(lf, im.resize((cw_f, ch_f), Image.LANCZOS), mx_f + k * (cw_f + gap_f), mt_f, r=11, dx=4, dy=7, a=82)
    df = ImageDraw.Draw(lf)
    df.text((Wf / 2, 38), "A R T   G A L A P A G O S   ·   S E R I E S   A   ·   1 9 5 3   H Y D R O G R A P H I C   P L A N S", font=cargar_fuente("Jost-500-Medium.ttf", 18), fill=tinta, anchor="mm")
    df.text((Wf / 2, Hf - 36), "Sheet I: Academy Bay · Sheet II: Stephens Bay · Sheet III: Villamil · Sheet IV: Elizabeth Bay (A3, 300 dpi)", font=cargar_fuente("CormorantGaramond-Medium.ttf", 20), fill=(102, 95, 86), anchor="mm")
    lf.save(dir_av / "A06-montaje-serie-A-fila.png")

    # Tres recortes de 1500 × 1000 px al 100 % real de A3 (3508 × 4961 px) sobre Bahía Stephens
    px0, py0, pw_fit, ph_fit = infos["bahia_stephens"]["pos_plano"]
    W3, H3 = hoja_destacada_im.size
    recortes = {
        # 1) Tinta fina: Roca Kicker (León Dormido) + borde de la rosa de los vientos + sondeos grabados
        "recorte-100-tinta-fina.png": (px0 + int(pw_fit * 0.04), py0 + int(ph_fit * 0.06)),
        # 2) Relieve: costa volcánica oriental y título grabado «BAHIA STEPHENS» sobre tierra con relieve
        "recorte-100-relieve.png": (px0 + int(pw_fit * 0.50), py0 + int(ph_fit * 0.48)),
        # 3) Texto pequeño: escalas grabadas del original + pie editorial + emblema Art Galápagos
        "recorte-100-texto-pequeno.png": (int(W3 * 0.05), H3 - 1080),
    }
    for fname, (rx0, ry0) in recortes.items():
        rx0 = max(0, min(rx0, W3 - 1500))
        ry0 = max(0, min(ry0, H3 - 1000))
        hoja_destacada_im.crop((rx0, ry0, rx0 + 1500, ry0 + 1000)).save(dir_av / fname)
        print("Recorte 100 % A3:", dir_av / fname)


if __name__ == "__main__":
    main()
