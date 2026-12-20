# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Edición de fondos blancos/claros «GALÁPAGOS · White Gallery Edition» (ISO A: 4961 × 7016 px, 300 DPI).

Crea la versión luminosa y cohesiva de toda la colección minimalista en inglés
sobre papel algodón blanco / marfil muy claro (#FBFBF8 / #FFFFFF), incluyendo
una lámina adicional **W02B**: la iguana marina real de 1933 (8940 × 6573 px)
**aislada sobre fondo blanco puro** con colorización selectiva.

Uso:
  IMPRENTA_ISO_A=1 geodatos/.venv/bin/python -I arte-fotos/crear_white_edition_en.py
"""
import gc
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import binary_closing, binary_fill_holes, gaussian_filter

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from componer_helpers import (  # noqa: E402
    DESCARGAS,
    SALIDAS,
    TRABAJO,
    ajustar_cover,
    cargar_fuente,
    duotono,
    grano_papel,
    limpiar_polvo_placa,
    normalizar_contraste,
    texto_espaciado,
    tritono,
)
import crear_warhol as cw  # noqa: E402

W, H = 4961, 7016
NB = TRABAJO / "nb"
FULL = DESCARGAS / "full"
MIN_DIR = SALIDAS / "gallery_minimal_en"
OUT_DIR = SALIDAS / "gallery_white_en"
PDF_A2 = OUT_DIR / "pdf_a2"
PDF_A0 = OUT_DIR / "pdf_a0"
VISTA_SOL_NPY = AQUI.parent / "arte-mapas" / "volcanes-del-oeste" / "trabajo" / "renders" / "vista_sol.npy"

WHITE_PAPER = (251, 250, 247)  # blanco museo cálido muy suave
PURE_WHITE = (253, 253, 251)   # blanco galería casi puro


def _ruta(nombre: str) -> Path:
    fp = FULL / nombre
    return fp if fp.exists() else DESCARGAS / nombre


def _grano(rgb_f: np.ndarray, fuerza: float = 0.010, semilla: int = 42, sigma: float = 1.25) -> np.ndarray:
    """Grano muy sutil para mantener los blancos luminosos, limpios y orgánicos."""
    g = grano_papel(rgb_f.shape[0], rgb_f.shape[1], fuerza=fuerza, semilla=semilla, sigma=sigma)
    rgb_f += g[:, :, None]
    np.clip(rgb_f, 0.0, 1.0, out=rgb_f)
    return rgb_f


def _cover_nb(img: Image.Image, tw: int, th: int, ax: float = 0.5, ay: float = 0.5) -> Image.Image:
    return ajustar_cover(img, tw, th, ax=ax, ay=ay).filter(
        ImageFilter.UnsharpMask(radius=1.2, percent=52, threshold=2)
    )


def _firma_blanca(
    draw: ImageDraw.ImageDraw,
    titulo: str,
    subtitulo: str,
    credito: str,
    color_tit=(26, 26, 28),
    color_sub=(132, 118, 108),
    color_cred=(150, 150, 152),
    fuente_tit: str = "CormorantGaramond-SemiBold.ttf",
    tam_tit: int = 216,
    espacio_tit: float = 25.0,
    y_tit: int = 6140,
):
    texto_espaciado(draw, (W // 2, y_tit), titulo, cargar_fuente(fuente_tit, tam_tit), color_tit, espacio=espacio_tit, alinear="center")
    texto_espaciado(draw, (W // 2, y_tit + tam_tit + 36), subtitulo, cargar_fuente("Jost-400-Book.ttf", 44), color_sub, espacio=14, alinear="center")
    texto_espaciado(draw, (W // 2, H - 155), credito, cargar_fuente("Jost-400-Book.ttf", 27), color_cred, espacio=5, alinear="center")


def _enmarcar_ventana_en_blanco(
    nombre_src: str,
    nombre_out: str,
    titulo: str,
    subtitulo: str,
    credito: str,
    color_sub,
    fuente_tit: str = "CormorantGaramond-SemiBold.ttf",
    tam_tit: int = 216,
    espacio_tit: float = 25.0,
    semilla: int = 11,
    paper_rgb=WHITE_PAPER,
    box_src=(300, 280, 4660, 5880),
    dibujar_borde: bool = True,
    aclarar_fondo_claro: bool = False,
) -> Path:
    """Recorta exactamente el área artística de un maestro ISO A y la enmarca sobre papel blanco puro."""
    papel = np.full((H, W, 3), np.array(paper_rgb, np.float32) / 255.0, dtype=np.float32)
    src = Image.open(MIN_DIR / nombre_src).convert("RGB")
    art = src.crop(box_src)
    src.close()
    mw, mh = 4360, 5600
    x0, y0 = (W - mw) // 2, 280
    art_rs = art if art.size == (mw, mh) else art.resize((mw, mh), Image.Resampling.LANCZOS)
    art_f = np.asarray(art_rs, dtype=np.float32) / 255.0
    if aclarar_fondo_claro:
        # Llevar el papel crema de M04/M07 al blanco galería puro sin afectar los sujetos oscuros/saturados
        lum = art_f.mean(axis=2)
        sat = art_f.max(axis=2) - art_f.min(axis=2)
        bg_m = np.clip((lum - 0.84) / 0.05, 0.0, 1.0) * np.clip((0.14 - sat) / 0.06, 0.0, 1.0)
        pure = np.array(paper_rgb, np.float32)[None, None, :] / 255.0
        art_f = art_f * (1.0 - bg_m[:, :, None]) + pure * bg_m[:, :, None]
    papel[y0 : y0 + mh, x0 : x0 + mw] = art_f
    _grano(papel, fuerza=0.009, semilla=semilla)

    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)
    if dibujar_borde:
        draw.rectangle((x0 - 2, y0 - 2, x0 + mw + 2, y0 + mh + 2), outline=(218, 214, 206), width=2)
    _firma_blanca(draw, titulo, subtitulo, credito, color_sub=color_sub, fuente_tit=fuente_tit, tam_tit=tam_tit, espacio_tit=espacio_tit)

    out = OUT_DIR / nombre_out
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, art
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# W02B · IGUANA MARINA AISLADA SOBRE FONDO BLANCO PURO (Real 1933 × Color)
# ---------------------------------------------------------------------------
def w02b_iguana_fondo_blanco() -> Path:
    print("→ [W02B] Iguana marina aislada sobre FONDO BLANCO PURO...")
    papel = np.full((H, W, 3), np.array(PURE_WHITE, np.float32) / 255.0, dtype=np.float32)

    mw, mh = 4400, 4800
    # Reutilizamos el extractor de silueta real de alta precisión de crear_warhol (usa full/ 8940×6573)
    orig_l, fg_mask = cw._preparar_iguana(mw, mh)

    # Colorización alineada de Nano Banana transferida sobre la luminancia óptica real de 1933
    # Ajustada al mismo recorte proporcional de _preparar_iguana (140..3555, 165..2505)
    nb_raw = Image.open(NB / "iguana_color.jpg").convert("RGB")
    nw, nh = nb_raw.size
    # Pequeño recorte interior análogo para alinear el rostro y espinas con _preparar_iguana
    nb_crop = nb_raw.crop((int(nw * 0.015), int(nh * 0.04), int(nw * 0.96), int(nh * 0.92)))
    nb_fit = _cover_nb(nb_crop, mw, mh, ax=0.50, ay=0.50)

    cycbcr = np.asarray(nb_fit.convert("YCbCr"), dtype=np.float32)
    y_h = np.clip(0.76 * orig_l * 255.0 + 0.24 * cycbcr[:, :, 0], 0, 255)
    cb = np.clip(128.0 + (cycbcr[:, :, 1] - 128.0) * 1.15, 0, 255)
    cr = np.clip(128.0 + (cycbcr[:, :, 2] - 128.0) * 1.15, 0, 255)
    col_s = np.asarray(Image.fromarray(np.stack([y_h, cb, cr], -1).astype(np.uint8), mode="YCbCr").convert("RGB"), dtype=np.float32) / 255.0
    silver = duotono(orig_l, (0.09, 0.095, 0.105), (0.93, 0.91, 0.87), gamma=0.98)

    # Split vertical delicado: izquierda plata 1933 ↔ derecha color biológico vivo
    corte = int(mw * 0.42)
    xs = np.arange(mw, dtype=np.float32)[None, :]
    b = np.clip((xs - (corte - 2.0)) / 4.0, 0.0, 1.0)[:, :, None]
    iguana_rgb = silver * (1.0 - b) + col_s * b

    # Máscara suave tipo recorte de galería sobre blanco puro — limpia el borde residual del hocico izq.
    yy_g, xx_g = np.mgrid[0:mh, 0:mw].astype(np.float32)
    xn, yn = xx_g / mw, yy_g / mh
    # Recortar únicamente el pequeño fragmento gris plano a la izquierda del hocico (x < 0.095, y < 0.56)
    snout_clean = ~((xn < 0.11) & (yn < 0.54) & (orig_l < 0.72) & (gaussian_filter(orig_l, sigma=8.0) > 0.36) & (np.abs(orig_l - gaussian_filter(orig_l, sigma=6.0)) < 0.055))
    # Quitar cualquier residuo del halo azul-gris entre las espinas superiores (solo escamas contrastadas)
    top_clean = ~((yn < 0.30) & (xn > 0.55) & (orig_l > 0.52) & (np.abs(orig_l - gaussian_filter(orig_l, sigma=10.0)) < 0.07))
    fg_clean = fg_mask.astype(np.float32) * snout_clean.astype(np.float32) * top_clean.astype(np.float32)
    m_soft = np.clip(gaussian_filter(fg_clean, sigma=1.9), 0.0, 1.0)
    # Desvanecimiento muy delicado en el borde derecho/inferior del cuello para que flote con naturalidad
    fade_bot = np.clip((mh - 1 - yy_g) / 160.0, 0.0, 1.0)
    fade_right = np.clip((mw - 1 - xx_g) / 60.0, 0.0, 1.0)
    m_final = (m_soft * fade_bot * fade_right)[:, :, None]

    # Posicionar con aire generoso de galería blanca alrededor
    x0 = (W - mw) // 2 + 120
    x0 = max(0, min(W - mw, x0))
    y0 = 860
    sub = papel[y0 : y0 + mh, x0 : x0 + mw]
    papel[y0 : y0 + mh, x0 : x0 + mw] = sub * (1.0 - m_final) + iguana_rgb * m_final

    # Sutilísimo grano de papel algodón (manteniendo blanco prístino)
    _grano(papel, fuerza=0.008, semilla=19)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    # Fino hilo vertical sutil solo sobre la altura de la cabeza/cuello
    draw.line((x0 + corte, y0 + 240, x0 + corte, y0 + mh - 140), fill=(185, 178, 170), width=2)

    _firma_blanca(
        draw,
        titulo="AMBLYRHYNCHUS",
        subtitulo="GALAPAGOS  ·  1933",
        credito="AGENCE ROL, NEG. 176863 (BNF / GALLICA, PUBLIC DOMAIN)  ·  WHITE STUDIO CUTOUT",
        color_tit=(22, 24, 26),
        color_sub=(182, 92, 66),
        color_cred=(150, 150, 152),
        tam_tit=212,
        espacio_tit=25,
        y_tit=6140,
    )
    out = OUT_DIR / "W02B_amblyrhynchus_white_studio.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, orig_l, fg_mask
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# W06 · WARHOL IGUANA SOBRE FONDO BLANCO PURO DE GALERÍA
# ---------------------------------------------------------------------------
def w06_warhol_iguana_blanco() -> Path:
    print("→ [W06] Warhol Iguana sobre FONDO BLANCO...")
    papel = np.full((H, W, 3), np.array(PURE_WHITE, np.float32) / 255.0, dtype=np.float32)

    pw, ph = 2120, 2680
    gx, gy = 120, 120
    gx0 = (W - (pw * 2 + gx)) // 2
    gy0 = 320

    # Extraemos los 4 paneles serigráficos nativos de M06 (misma resolución 300 DPI, cero cajas)
    src = Image.open(MIN_DIR / "M06_warhol_iguana_1933.png").convert("RGB")
    for r in range(2):
        for c in range(2):
            px, py = gx0 + c * (pw + gx), gy0 + r * (ph + gy)
            tile = src.crop((px, py, px + pw, py + ph))
            papel[py : py + ph, px : px + pw] = np.asarray(tile, dtype=np.float32) / 255.0
    src.close()

    _grano(papel, fuerza=0.008, semilla=61)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    # Finísimo borde negro que hace saltar el neón sobre papel blanco puro
    for r in range(2):
        for c in range(2):
            px, py = gx0 + c * (pw + gx), gy0 + r * (ph + gy)
            draw.rectangle((px, py, px + pw, py + ph), outline=(22, 22, 24), width=4)

    # Título Pop Art con sutil desregistro cian/magenta + tinta negra sobre blanco
    f_pop = cargar_fuente("Jost-500-Medium.ttf", 218)
    texto_espaciado(draw, (W // 2 - 11, 6138), "AMBLYRHYNCHUS", f_pop, (0, 198, 222), espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2 + 11, 6150), "AMBLYRHYNCHUS", f_pop, (255, 0, 132), espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2, 6144), "AMBLYRHYNCHUS", f_pop, (18, 18, 22), espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2, 6410), "POP EDITION  ·  1933", cargar_fuente("Jost-400-Book.ttf", 44), (228, 44, 128), espacio=14, alinear="center")
    texto_espaciado(draw, (W // 2, H - 155), "AGENCE ROL, 1933 (BNF / GALLICA, PUBLIC DOMAIN)  ·  WARHOL TRIBUTE", cargar_fuente("Jost-400-Book.ttf", 27), (150, 150, 152), espacio=5, alinear="center")

    out = OUT_DIR / "W06_warhol_iguana_white.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# W08 · NARBOROUGH 1814 ENMARCADO EN GALERÍA BLANCA
# ---------------------------------------------------------------------------
def w08_narborough_blanco() -> Path:
    print("→ [W08] Narborough 1814 sobre FONDO BLANCO...")
    return _enmarcar_ventana_en_blanco(
        nombre_src="M08_narborough_1814.png",
        nombre_out="W08_narborough_white.png",
        titulo="NARBOROUGH",
        subtitulo="FERNANDINA  ·  1814",
        credito="BNF / GALLICA (1905, PUBLIC DOMAIN)  ·  ISABEL COOPER (1924, PUBLIC DOMAIN)",
        color_sub=(208, 92, 52),
        fuente_tit="Jost-500-Medium.ttf",
        tam_tit=216,
        espacio_tit=26,
        semilla=105,
        paper_rgb=WHITE_PAPER,
        box_src=(300, 420, 4660, 6020),
    )


def exportar_todo(rutas: list[Path]):
    PDF_A2.mkdir(parents=True, exist_ok=True)
    PDF_A0.mkdir(parents=True, exist_ok=True)
    for p in rutas:
        im = Image.open(p).convert("RGB")
        im.save(PDF_A2 / f"{p.stem}_A2.pdf", "PDF", resolution=300.0, quality=94)
        im.save(PDF_A0 / f"{p.stem}_A0.pdf", "PDF", resolution=150.0, quality=92)
        im.close()
        gc.collect()
        print(f"  ✓ {p.name} ({p.stat().st_size/(1024*1024):.1f} MB)")

    cat = OUT_DIR / "galapagos_white_gallery_A2_catalog.pdf"
    p0 = Image.open(rutas[0]).convert("RGB")
    rest = [Image.open(p).convert("RGB") for p in rutas[1:]]
    p0.save(cat, "PDF", save_all=True, append_images=rest, resolution=300.0, quality=90)
    for r in rest:
        r.close()
    p0.close()

    # Muro de galería 3×3 (9 pósters en blanco sobre pared gris muy suave de museo)
    pw, ph, gap, pad, rgap = 420, 594, 42, 64, 46
    wall = Image.new("RGB", (pad * 2 + pw * 3 + gap * 2, pad * 2 + ph * 3 + rgap * 2), (232, 230, 226))
    dw = ImageDraw.Draw(wall)
    for i, p in enumerate(rutas):
        r, c = divmod(i, 3)
        x, y = pad + c * (pw + gap), pad + r * (ph + rgap)
        # Sombra sutil de marco real de galería
        dw.rectangle((x + 6, y + 8, x + pw + 6, y + ph + 8), fill=(208, 205, 200))
        wall.paste(Image.open(p).resize((pw, ph), Image.Resampling.LANCZOS), (x, y))
        dw.rectangle((x, y, x + pw, y + ph), outline=(216, 214, 210), width=1)
    wall_p = OUT_DIR / "gallery_white_edition_3x3.jpg"
    wall.save(wall_p, quality=94)
    print(f"  ✓ White gallery wall: {wall_p} {wall.size} | Catalog: {cat.stat().st_size/(1024*1024):.1f} MB")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rutas = [
        _enmarcar_ventana_en_blanco(
            "M01_el_progreso_1888.png", "W01_el_progreso_white.png",
            "EL PROGRESO", "SAN CRISTOBAL  ·  1888",
            "USS ALBATROSS, 1888 (NARA / DPLA, PUBLIC DOMAIN)  ·  MODERN COLOR BLEND",
            color_sub=(82, 102, 74), semilla=23, paper_rgb=PURE_WHITE,
        ),
        _enmarcar_ventana_en_blanco(
            "M02_amblyrhynchus_1933.png", "W02_amblyrhynchus_white.png",
            "AMBLYRHYNCHUS", "GALAPAGOS  ·  1933",
            "AGENCE ROL, NEG. 176863 (BNF / GALLICA, PUBLIC DOMAIN)  ·  SELECTIVE COLORIZATION",
            color_sub=(182, 92, 66), tam_tit=208, espacio_tit=24, semilla=11, paper_rgb=PURE_WHITE,
        ),
        w02b_iguana_fondo_blanco(),
        _enmarcar_ventana_en_blanco(
            "M03_seymour_bay_1942.png", "W03_seymour_bay_white.png",
            "SEYMOUR BAY", "BALTRA  ·  1942",
            "U.S. NAVY VP-52, 1942 (PUBLIC DOMAIN)  ·  MODERN PACIFIC TIME-BLEND",
            color_sub=(42, 134, 148), fuente_tit="OldStandard-Bold.ttf", tam_tit=210, espacio_tit=20, semilla=37, paper_rgb=PURE_WHITE,
        ),
        _enmarcar_ventana_en_blanco(
            "M04_chelonoidis_1917.png", "W04_chelonoidis_white.png",
            "CHELONOIDIS", "SPECIMEN 4476  ·  1917",
            "SAMUEL GARMAN, PLATE 19 (HARVARD MCZ / BHL, PUBLIC DOMAIN)  ·  3D VOLCANIC RELIEF",
            color_sub=(182, 84, 56), semilla=53, paper_rgb=PURE_WHITE,
            dibujar_borde=False, aclarar_fondo_claro=True,
        ),
        _enmarcar_ventana_en_blanco(
            "M05_humboldt_1926.png", "W05_humboldt_white.png",
            "HUMBOLDT", "PACIFIC CURRENT  ·  1926",
            "THE ARCTURUS ADVENTURE, FIG. 12 (BHL, NO RESTRICTIONS)  ·  UKIYO-E EDITION",
            color_sub=(196, 62, 46), tam_tit=226, espacio_tit=28, semilla=91, paper_rgb=PURE_WHITE,
        ),
        w06_warhol_iguana_blanco(),
        _enmarcar_ventana_en_blanco(
            "M07_warhol_4476_1917.png", "W07_warhol_4476_white.png",
            "POP 4476", "CHELONOIDIS  ·  1917",
            "SAMUEL GARMAN, PLATE 19 (HARVARD MCZ / BHL, PUBLIC DOMAIN)  ·  WARHOL TRIBUTE",
            color_sub=(228, 44, 128), fuente_tit="Jost-500-Medium.ttf", tam_tit=224, espacio_tit=24, semilla=77, paper_rgb=PURE_WHITE,
            dibujar_borde=False, aclarar_fondo_claro=True,
        ),
        w08_narborough_blanco(),
    ]
    exportar_todo(rutas)


if __name__ == "__main__":
    main()
