# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Serie C: genera las cuatro hojas de islas completas (dibujo nuevo en estilo de época)
en máster A0 (200 ppp = 6 622 × 9 362 px, TIFF sin pérdida + JPEG q=96 4:4:4 + sRGB),
vistas previas a 2000 px, montajes 2 × 2 / en fila y tres recortes 1500 × 1000 px al 100 % de A0.

Para no saturar la memoria del Mac compartido (16 GB), el relieve de Blender Cycles en A0
se renderiza en 2 × 2 teselas exactas (cada una ~2768 × 3661 px) detrás del candado común
/tmp/art-galapagos-blender.lock con 4 hilos y nice -n 10, y luego se compone en bloque.

Uso:
  nice -n 10 python -I C01_masters_serie_C.py --entrega <carpeta_entrega> [--islas santa_cruz ...]
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageCms, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DEM_DIR = BASE / "datos" / "dem"
RENDER_DIR = BASE / "render"
FONT_DIR = BASE / "datos" / "fuentes"
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
LOCK_BLENDER = "/tmp/art-galapagos-blender.lock"
LOCK_LIGERO = "/tmp/art-galapagos-memoria.lock"
PY = sys.executable

SRGB_ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()

_spec = importlib.util.spec_from_file_location("componer", BASE / "04_componer.py")
componer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(componer)


def cargar_fuente(nombre, tam):
    p = FONT_DIR / nombre
    if p.exists():
        return ImageFont.truetype(str(p), max(8, int(round(tam))))
    return ImageFont.load_default(size=max(8, int(round(tam))))


def pegar_con_sombra(lienzo, im, x, y, r=14, dx=5, dy=9, a=88):
    W, H = lienzo.size
    w, h = im.size
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rectangle([x + dx, y + dy, x + w + dx, y + h + dy], fill=a)
    m = m.filter(ImageFilter.GaussianBlur(r))
    lienzo.paste(Image.new("RGB", (W, H), (88, 82, 74)), (0, 0), m)
    lienzo.paste(im, (x, y))
    ImageDraw.Draw(lienzo).rectangle([x, y, x + w - 1, y + h - 1], outline=(206, 200, 188), width=1)


def render_blender_teselado(isla, mw, mh, meta, ic, muestras=64):
    """Renderiza sol y cielo a resolución A0 (mw x mh) en 2×2 teselas detrás del candado común."""
    sol_full = np.empty((mh, mw), np.float32)
    cie_full = np.empty((mh, mw), np.float32)
    mx = mw // 2
    my = mh // 2
    teselas = [
        ("t00", 0, 0, mx, my),
        ("t10", mx, 0, mw, my),
        ("t01", 0, my, mx, mh),
        ("t11", mx, my, mw, mh),
    ]
    for tid, ax0, ay0, ax1, ay1 in teselas:
        tw, th = ax1 - ax0, ay1 - ay0
        u0, v0 = ax0 / float(mw), ay0 / float(mh)
        u1, v1 = ax1 / float(mw), ay1 / float(mh)
        pref = str(RENDER_DIR / f"{isla}_C_A0_{tid}")
        sol_p = Path(pref + "_sol.png")
        cie_p = Path(pref + "_cielo.png")
        necesita = True
        if sol_p.exists() and cie_p.exists():
            with Image.open(sol_p) as im_chk:
                if im_chk.size == (tw, th):
                    necesita = False
        if necesita:
            cmd = [
                "/usr/bin/lockf", "-k", LOCK_BLENDER, "nice", "-n", "10",
                BLENDER, "-b", "--factory-startup", "-t", "4",
                "-P", str(BASE / "03_relieve_blender.py"), "--",
                "--dem", str(DEM_DIR / f"{isla}_dem.npy"),
                "--m-px", str(meta["m_px"]),
                "--margen", str(meta["margen_dem"]),
                "--exag", str(ic["exag"]),
                "--ancho", str(tw), "--alto", str(th),
                "--muestras", str(muestras),
                "--subventana", f"{u0:.8f},{v0:.8f},{u1:.8f},{v1:.8f}",
                "--salida", pref,
            ]
            print(f"  Blender Serie C A0 {isla} {tid} ({tw}x{th})...")
            subprocess.run(cmd, check=True)
        sol_full[ay0:ay1, ax0:ax1] = np.asarray(Image.open(sol_p), np.float32)
        cie_full[ay0:ay1, ax0:ax1] = np.asarray(Image.open(cie_p), np.float32)
    return sol_full, cie_full


def guardar_tiff_y_jpeg(arr_f32, ruta_base, dpi=200, guardar_16bits=False):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entrega", required=True)
    ap.add_argument("--dpi", type=int, default=200, help="PPP para A0 (200 ppp = 6622x9362 px)")
    ap.add_argument("--modo", default="reinhard")
    args = ap.parse_args()

    # A0 = 841 x 1189 mm -> alto en px = round(1189 / 25.4 * dpi)
    alto_a0 = int(round(1189.0 / 25.4 * args.dpi))
    cfg = json.loads((BASE / "islas.json").read_text(encoding="utf-8"))
    preset = componer.PRESETS[args.modo]

    entrega = Path(args.entrega)
    dir_av = entrega / "serie-C-islas-completas" / "avances"
    dir_m = entrega / "serie-C-islas-completas" / "masters-A0"
    dir_av.mkdir(parents=True, exist_ok=True)
    dir_m.mkdir(parents=True, exist_ok=True)

    orden = ["santa_cruz", "san_cristobal", "floreana", "santiago"]
    previews = []

    for idx, isla in enumerate(orden, 1):
        ic = cfg["islas"][isla]
        meta = json.loads((DEM_DIR / f"{isla}_meta.json").read_text(encoding="utf-8"))
        tag = f"C_{alto_a0}"
        piel_p = RENDER_DIR / f"{isla}_piel_{tag}.png"
        tinta_p = RENDER_DIR / f"{isla}_tinta_{tag}.png"
        layout_p = RENDER_DIR / f"{isla}_layout_{tag}.json"

        if not piel_p.exists():
            cmd_p = [
                "/usr/bin/lockf", "-k", LOCK_LIGERO, "nice", "-n", "10",
                PY, "-I", str(BASE / "02_piel_cuadrangulo.py"),
                "--isla", isla, "--alto", str(alto_a0), "--modo-c", "--sufijo", "C",
            ]
            print(f"=== Piel Serie C A0 ({args.dpi} ppp) {isla} ===")
            subprocess.run(cmd_p, check=True)

        lay = json.loads(layout_p.read_text(encoding="utf-8"))
        x0, y0, mw, mh = lay["x0"], lay["y0"], lay["mw"], lay["mh"]
        W, H = lay["W"], lay["H"]

        sol, cie = render_blender_teselado(isla, mw, mh, meta, ic, muestras=64)

        # Máscara de tierra
        dem_pad = np.load(DEM_DIR / f"{isla}_dem.npy")
        ph, pw = dem_pad.shape
        m = meta["margen_dem"]
        f0, f1 = m / (1.0 + 2.0 * m), (1.0 + m) / (1.0 + 2.0 * m)
        z_in = dem_pad[int(round(ph * f0)):int(round(ph * f1)), int(round(pw * f0)):int(round(pw * f1))]
        ys_m = np.linspace(0, z_in.shape[0] - 1, mh)
        xs_m = np.linspace(0, z_in.shape[1] - 1, mw)
        z_map = ndi.map_coordinates(z_in, np.meshgrid(ys_m, xs_m, indexing="ij"), order=1, mode="nearest")
        tierra = z_map > 0.6

        T, _ = componer.calcular_relieve_T(sol, cie, tierra, preset)
        del sol, cie, z_map

        hoja = np.asarray(Image.open(piel_p).convert("RGB"), np.float32) / 255.0
        tinta = np.asarray(Image.open(tinta_p).convert("L"), np.float32) / 255.0
        hoja[y0:y0 + mh, x0:x0 + mw] = componer.aplicar_luz(hoja[y0:y0 + mh, x0:x0 + mw], T, tinta, preset)
        del T, tinta

        es_destacada = (isla == "santa_cruz")
        base_m = dir_m / f"{idx:02d}-{isla}_A0_{args.dpi}ppp"
        im8, p_tif, p_jpg = guardar_tiff_y_jpeg(hoja, base_m, dpi=args.dpi, guardar_16bits=es_destacada)

        prev = im8.copy()
        prev.thumbnail((2000, 2000), Image.LANCZOS)
        p_prev = dir_av / f"C{idx:02d}-{isla}-cuadrangulo.png"
        prev.save(p_prev)
        previews.append(prev)
        print(f"Serie C [{idx}/4] {isla}: {W}x{H} ({args.dpi} ppp) -> {p_tif.name}, {p_jpg.name}, {p_prev.name}")

        if es_destacada:
            # Tres recortes 1500 × 1000 px al 100 % real del máster A0
            cw, ch = 1500, 1000
            ventanas = {
                "recorte-100-tinta-fina.png": (x0 + int(mw * 0.42), y0 + int(mh * 0.67)),
                "recorte-100-relieve.png": (x0 + int(mw * 0.36), y0 + int(mh * 0.47)),
                "recorte-100-texto-pequeno.png": (W // 2 - cw // 2, H - ch - int(H * 0.012)),
            }
            for fname, (rx0, ry0) in ventanas.items():
                rx0 = max(0, min(rx0, W - cw))
                ry0 = max(0, min(ry0, H - ch))
                im8.crop((rx0, ry0, rx0 + cw, ry0 + ch)).save(dir_av / fname)
                print("  Recorte 100 % A0:", dir_av / fname)
        del hoja, im8

    # Montajes 2 × 2 y en fila a 2000 px
    pared = (232, 228, 221)
    tinta_t = (78, 72, 64)
    H2, gap, mt, mb, mx = 2000, 56, 86, 92, 90
    ch = (H2 - mt - mb - gap) // 2
    cw = int(round(ch * (previews[0].width / previews[0].height)))
    W2 = 2 * mx + 2 * cw + gap
    l2 = Image.new("RGB", (W2, H2), pared)
    for im, (cx, cy) in zip(previews, [(mx, mt), (mx + cw + gap, mt), (mx, mt + ch + gap), (mx + cw + gap, mt + ch + gap)]):
        pegar_con_sombra(l2, im.resize((cw, ch), Image.LANCZOS), cx, cy)
    d2 = ImageDraw.Draw(l2)
    d2.text((W2 / 2, 42), "A R T   G A L Á P A G O S   ·   S E R I E   C   ·   C U A D R Á N G U L O S   E N   E S T I L O   D E   É P O C A", font=cargar_fuente("Jost-500-Medium.ttf", 18), fill=tinta_t, anchor="mm")
    d2.text((W2 / 2, H2 - 42), "Santa Cruz · San Cristóbal · Floreana · Santiago   |   Dibujo contemporáneo desde datos abiertos (máster A0)", font=cargar_fuente("CormorantGaramond-Medium.ttf", 21), fill=(102, 95, 86), anchor="mm")
    l2.save(dir_av / "C05-montaje-serie-C-2x2.png")

    Wf, gap_f, mx_f, mt_f, mb_f = 2000, 34, 56, 78, 76
    cw_f = (Wf - 2 * mx_f - 3 * gap_f) // 4
    ch_f = int(round(cw_f * (previews[0].height / previews[0].width)))
    Hf = mt_f + ch_f + mb_f
    lf = Image.new("RGB", (Wf, Hf), pared)
    for k, im in enumerate(previews):
        pegar_con_sombra(lf, im.resize((cw_f, ch_f), Image.LANCZOS), mx_f + k * (cw_f + gap_f), mt_f, r=11, dx=4, dy=7, a=82)
    df = ImageDraw.Draw(lf)
    df.text((Wf / 2, 38), "A R T   G A L Á P A G O S   ·   S E R I E   C   ·   C U A D R Á N G U L O S   E N   E S T I L O   D E   É P O C A", font=cargar_fuente("Jost-500-Medium.ttf", 17), fill=tinta_t, anchor="mm")
    df.text((Wf / 2, Hf - 36), "Hoja I: Santa Cruz · Hoja II: San Cristóbal · Hoja III: Floreana · Hoja IV: Santiago (dibujo nuevo, máster A0)", font=cargar_fuente("CormorantGaramond-Medium.ttf", 20), fill=(102, 95, 86), anchor="mm")
    lf.save(dir_av / "C06-montaje-serie-C-fila.png")
    print("Montajes Serie C listos.")


if __name__ == "__main__":
    main()
