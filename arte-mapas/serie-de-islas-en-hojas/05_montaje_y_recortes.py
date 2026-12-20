# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Paso 5: generar montajes de la serie completa (2×2 y en fila) y recortes al 100 % en A2.

Salidas en la carpeta de entrega (--entrega):
  avances/03-montaje-cuatro-hojas-2x2.png   montaje de galería 2 × 2 (≤ 2000 px)
  avances/04-montaje-cuatro-hojas-fila.png  montaje de galería en fila (≤ 2000 px)
  avances/recorte-100-tinta-fina.png        1500 × 1000 px al 100 % de A2 (300 ppp)
  avances/recorte-100-relieve.png           1500 × 1000 px al 100 % de A2 (300 ppp)
  avances/recorte-100-texto-pequeno.png     1500 × 1000 px al 100 % de A2 (300 ppp)
"""
import argparse
import importlib.util
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DEM_DIR = BASE / "datos" / "dem"
RENDER_DIR = BASE / "render"
SALIDA_DIR = BASE / "salida"
FONT_DIR = BASE / "datos" / "fuentes"
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
LOCK_BLENDER = "/tmp/art-galapagos-blender.lock"

# Importar funciones de tono desde 04_componer.py
_spec = importlib.util.spec_from_file_location("componer", BASE / "04_componer.py")
componer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(componer)


def cargar_fuente(nombre, tam):
    p = FONT_DIR / nombre
    if p.exists():
        return ImageFont.truetype(str(p), max(8, int(round(tam))))
    return ImageFont.load_default(size=max(8, int(round(tam))))


def pegar_con_sombra(lienzo, im, x, y, sombra_r=14, sombra_dx=6, sombra_dy=10, sombra_a=95):
    W, H = lienzo.size
    w, h = im.size
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rectangle([x + sombra_dx, y + sombra_dy, x + w + sombra_dx, y + h + sombra_dy], fill=sombra_a)
    m = m.filter(ImageFilter.GaussianBlur(sombra_r))
    lienzo.paste(Image.new("RGB", (W, H), (88, 82, 74)), (0, 0), m)
    lienzo.paste(im, (x, y))
    # Borde sutil del papel
    ImageDraw.Draw(lienzo).rectangle([x, y, x + w - 1, y + h - 1], outline=(206, 200, 188), width=1)


def crear_montajes(modo, out_dir):
    islas = ["santa_cruz", "san_cristobal", "floreana", "santiago"]
    imgs = [Image.open(SALIDA_DIR / f"{i}_2000_{modo}.png").convert("RGB") for i in islas]
    pared = (232, 228, 221)
    tinta = (78, 72, 64)

    # 1. Montaje 2 × 2 (alto = 2000 px, ancho ≈ 1520 px)
    H2 = 2000
    gap = 56
    marg_top = 86
    marg_bot = 92
    card_h = (H2 - marg_top - marg_bot - gap) // 2
    card_w = int(round(card_h * (imgs[0].width / imgs[0].height)))
    marg_x = 90
    W2 = 2 * marg_x + 2 * card_w + gap
    lienzo = Image.new("RGB", (W2, H2), pared)

    coords = [
        (marg_x, marg_top),
        (marg_x + card_w + gap, marg_top),
        (marg_x, marg_top + card_h + gap),
        (marg_x + card_w + gap, marg_top + card_h + gap),
    ]
    for im, (cx, cy) in zip(imgs, coords):
        pegar_con_sombra(lienzo, im.resize((card_w, card_h), Image.LANCZOS), cx, cy, sombra_r=14, sombra_dx=5, sombra_dy=9, sombra_a=88)

    d = ImageDraw.Draw(lienzo)
    f_tit = cargar_fuente("Jost-500-Medium.ttf", 20)
    f_sub = cargar_fuente("CormorantGaramond-Medium.ttf", 22)
    d.text((W2 / 2, 42), "A R T   G A L Á P A G O S   ·   S E R I E   D E   I S L A S   E N   H O J A S", font=f_tit, fill=tinta, anchor="mm")
    d.text((W2 / 2, H2 - 42), "Santa Cruz · San Cristóbal · Floreana · Santiago   |   Composición 2 × 2 (cuatro hojas del mismo tamaño)", font=f_sub, fill=(102, 95, 86), anchor="mm")
    p_2x2 = out_dir / "03-montaje-cuatro-hojas-2x2.png"
    lienzo.save(p_2x2)
    print("Montaje 2x2:", p_2x2, lienzo.size)

    # 2. Montaje en fila (ancho = 2000 px)
    Wf = 2000
    gap_f = 34
    mx_f = 56
    cw_f = (Wf - 2 * mx_f - 3 * gap_f) // 4
    ch_f = int(round(cw_f * (imgs[0].height / imgs[0].width)))
    mt_f, mb_f = 78, 76
    Hf = mt_f + ch_f + mb_f
    lienzo_f = Image.new("RGB", (Wf, Hf), pared)
    for k, im in enumerate(imgs):
        cx = mx_f + k * (cw_f + gap_f)
        pegar_con_sombra(lienzo_f, im.resize((cw_f, ch_f), Image.LANCZOS), cx, mt_f, sombra_r=11, sombra_dx=4, sombra_dy=7, sombra_a=82)
    df = ImageDraw.Draw(lienzo_f)
    df.text((Wf / 2, 38), "A R T   G A L Á P A G O S   ·   S E R I E   D E   I S L A S   E N   H O J A S", font=cargar_fuente("Jost-500-Medium.ttf", 18), fill=tinta, anchor="mm")
    df.text((Wf / 2, Hf - 36), "Hoja I: Santa Cruz  ·  Hoja II: San Cristóbal  ·  Hoja III: Floreana  ·  Hoja IV: Santiago   |   Composición en fila", font=cargar_fuente("CormorantGaramond-Medium.ttf", 20), fill=(102, 95, 86), anchor="mm")
    p_fila = out_dir / "04-montaje-cuatro-hojas-fila.png"
    lienzo_f.save(p_fila)
    print("Montaje en fila:", p_fila, lienzo_f.size)


def aplicar_luz_con_stats(mapa_rgb, sol, cie, tierra, tinta_mask, preset, stats):
    """Aplica la misma calibración tonal exacta que la hoja completa sobre un recorte 100 %."""
    ps = preset["cielo_peso"]
    L = (1.0 - ps) * (sol / max(stats["med_sol"], 1e-6)) + ps * (cie / max(stats["med_cie"], 1e-6))
    p5, p50, p95 = stats["p5"], stats["p50"], stats["p95"]
    o5, o50, o95 = preset["tono"]
    T_tierra = np.where(
        L < p50,
        o5 + (L - p5) * (o50 - o5) / max(p50 - p5, 1e-4),
        o50 + (L - p50) * (o95 - o50) / max(p95 - p50, 1e-4),
    )
    T_mar = np.clip(L / max(stats["med_mar"], 1e-6), 0.0, 1.0)
    T_mar = 1.0 - (1.0 - T_mar) * preset["sombra_mar"]
    w = np.clip(ndi.gaussian_filter(tierra.astype(np.float32), 2.0) * 1.5, 0.0, 1.0)
    T = w * T_tierra + (1.0 - w) * T_mar
    return componer.aplicar_luz(mapa_rgb, T, tinta_mask, preset)


def crear_recortes_100(isla, modo, out_dir, alto_a2=7016):
    """Genera 3 recortes de 1500 × 1000 px al 100 % del tamaño A2 (4961 × 7016 px a 300 ppp)."""
    preset = componer.PRESETS[modo]
    cfg = json.loads((BASE / "islas.json").read_text(encoding="utf-8"))
    ic = cfg["islas"][isla]
    meta = json.loads((DEM_DIR / f"{isla}_meta.json").read_text(encoding="utf-8"))
    stats = json.loads((RENDER_DIR / f"{isla}_stats_{modo}.json").read_text(encoding="utf-8"))

    piel_p = RENDER_DIR / f"{isla}_piel_{alto_a2}.png"
    tinta_p = RENDER_DIR / f"{isla}_tinta_{alto_a2}.png"
    layout_p = RENDER_DIR / f"{isla}_layout_{alto_a2}.json"
    if not piel_p.exists():
        raise FileNotFoundError(f"Falta la piel A2 {piel_p}; corre 02_piel_cuadrangulo.py --isla {isla} --alto {alto_a2}")

    layout = json.loads(layout_p.read_text(encoding="utf-8"))
    W, H = layout["W"], layout["H"]
    x0, y0, mw, mh = layout["x0"], layout["y0"], layout["mw"], layout["mh"]

    hoja_a2 = Image.open(piel_p).convert("RGB")
    tinta_a2 = Image.open(tinta_p).convert("L")

    # Cargar DEM recortado al marco interior (para máscara de tierra al 100 %)
    dem_pad = np.load(DEM_DIR / f"{isla}_dem.npy")
    ph, pw = dem_pad.shape
    m = meta["margen_dem"]
    f0, f1 = m / (1.0 + 2.0 * m), (1.0 + m) / (1.0 + 2.0 * m)
    z_in = dem_pad[int(round(ph * f0)):int(round(ph * f1)), int(round(pw * f0)):int(round(pw * f1))]

    # Tres ventanas exactas de 1500 × 1000 px en coordenadas de la hoja A2 (4961 × 7016 px):
    # 1) Tinta fina: Bahía Academy / Puerto Ayora / Bahía Tortuga + sondeos 1953 + costa + vías
    # 2) Relieve: Cerro Crocker (864 m) / Cerro Mesa / Los Gemelos / Bellavista
    # 3) Texto pequeño: marco graduado al minuto + escalas + leyenda técnica + emblema Art Galápagos
    cw, ch = 1500, 1000
    ventanas = {
        "recorte-100-tinta-fina": (x0 + int(mw * 0.40), y0 + int(mh * 0.64)),
        "recorte-100-relieve": (x0 + int(mw * 0.34), y0 + int(mh * 0.45)),
        "recorte-100-texto-pequeno": (W // 2 - cw // 2, H - ch - int(H * 0.012)),
    }

    for nombre_rec, (rx0, ry0) in ventanas.items():
        rx0 = max(0, min(rx0, W - cw))
        ry0 = max(0, min(ry0, H - ch))
        rx1, ry1 = rx0 + cw, ry0 + ch

        rec_rgb = np.asarray(hoja_a2.crop((rx0, ry0, rx1, ry1)), np.float32) / 255.0

        # Intersección del recorte con el marco interior del mapa [x0, x0+mw] x [y0, y0+mh]
        ix0, iy0 = max(rx0, x0), max(ry0, y0)
        ix1, iy1 = min(rx1, x0 + mw), min(ry1, y0 + mh)
        iw, ih = ix1 - ix0, iy1 - iy0

        if iw > 4 and ih > 4:
            u0, v0 = (ix0 - x0) / float(mw), (iy0 - y0) / float(mh)
            u1, v1 = (ix1 - x0) / float(mw), (iy1 - y0) / float(mh)
            pref = str(RENDER_DIR / f"{isla}_{nombre_rec}")
            sol_p = Path(pref + "_sol.png")
            cie_p = Path(pref + "_cielo.png")
            necesita_render = True
            if sol_p.exists() and cie_p.exists():
                with Image.open(sol_p) as im_chk:
                    if im_chk.size == (iw, ih):
                        necesita_render = False
            if necesita_render:
                cmd = [
                    "/usr/bin/lockf", "-k", LOCK_BLENDER,
                    BLENDER, "-b", "--factory-startup", "-t", "4",
                    "-P", str(BASE / "03_relieve_blender.py"), "--",
                    "--dem", str(DEM_DIR / f"{isla}_dem.npy"),
                    "--m-px", str(meta["m_px"]),
                    "--margen", str(meta["margen_dem"]),
                    "--exag", str(ic["exag"]),
                    "--ancho", str(iw), "--alto", str(ih),
                    "--muestras", "80",
                    "--subventana", f"{u0:.6f},{v0:.6f},{u1:.6f},{v1:.6f}",
                    "--salida", pref,
                ]
                print("Blender recorte 100 %:", nombre_rec, iw, "x", ih)
                subprocess.run(cmd, check=True)

            sol = np.asarray(Image.open(pref + "_sol.png"), np.float32)
            cie = np.asarray(Image.open(pref + "_cielo.png"), np.float32)
            # Máscara de tierra exacta para la subventana
            ys_sub = np.linspace(v0 * (z_in.shape[0] - 1), v1 * (z_in.shape[0] - 1), ih)
            xs_sub = np.linspace(u0 * (z_in.shape[1] - 1), u1 * (z_in.shape[1] - 1), iw)
            z_sub = ndi.map_coordinates(z_in, np.meshgrid(ys_sub, xs_sub, indexing="ij"), order=1, mode="nearest")
            tierra_sub = z_sub > 0.6

            tinta_sub = np.asarray(
                tinta_a2.crop((ix0 - x0, iy0 - y0, ix1 - x0, iy1 - y0)), np.float32
            ) / 255.0

            ox, oy = ix0 - rx0, iy0 - ry0
            rec_rgb[oy:oy + ih, ox:ox + iw] = aplicar_luz_con_stats(
                rec_rgb[oy:oy + ih, ox:ox + iw], sol, cie, tierra_sub, tinta_sub, preset, stats
            )

        out_p = out_dir / f"{nombre_rec}.png"
        Image.fromarray((np.clip(rec_rgb, 0.0, 1.0) * 255).astype(np.uint8)).save(out_p)
        print("Guardado recorte 100 %:", out_p, f"({cw}x{ch})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entrega", required=True)
    ap.add_argument("--modo", default="reinhard")
    ap.add_argument("--solo-montajes", action="store_true")
    ap.add_argument("--solo-recortes", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.entrega) / "avances"
    out_dir.mkdir(parents=True, exist_ok=True)
    if not args.solo_recortes:
        crear_montajes(args.modo, out_dir)
    if not args.solo_montajes:
        crear_recortes_100("santa_cruz", args.modo, out_dir, alto_a2=7016)


if __name__ == "__main__":
    main()
