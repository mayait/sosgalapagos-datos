# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Genera la Serie II («Vanguardias») de «Archivo Vivo · Galápagos».

Modo normal (default): 2400 × 3200 px (3:4) en arte-fotos/salidas/.
Modo imprenta ISO A (IMPRENTA_ISO_A=1): renderizado 100 % nativo a 4961 × 6615 px
centrado en lienzo ISO A exacto 4961 × 7016 px (1:√2, 300 DPI) en arte-fotos/salidas/imprenta/.

Láminas generadas por este script:
  - 08_genovesa_constructivista_1923.png  (Constructivismo / Dada: Rodchenko × Hannah Höch)
  - 09_humboldt_ukiyoe_1926.png           (Ukiyo-e / Hokusai × Oceanografía térmica × grabado BHL)
  - 10_narborough_sismo_1905.png          (Data-Art sísmico × manuscrito BnF 1905 × tinta Cooper 1924)

Las Láminas VI y VII (Warhol Galápagos Pop Art) las genera crear_warhol.py.

Uso:
  geodatos/.venv/bin/python -I arte-fotos/crear_serie2.py
  IMPRENTA_ISO_A=1 geodatos/.venv/bin/python -I arte-fotos/crear_serie2.py
"""
import gc
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from componer_helpers import (  # noqa: E402
    DESCARGAS,
    SALIDAS,
    TRABAJO,
    ajustar_cover,
    aplicar_grano,
    cargar_fuente,
    duotono,
    normalizar_contraste,
    texto_espaciado,
    tritono,
)

IMPRENTA_ISO_A = os.environ.get("IMPRENTA_ISO_A") == "1"
if IMPRENTA_ISO_A:
    W, H = 4961, 6615
    S = W / 2400.0
    OUT_W, OUT_H = 4961, 7016
    Y_OFF = (OUT_H - H) // 2
    OUT_DIR = SALIDAS / "imprenta"
    GUARDAR_KW = {"compress_level": 3, "dpi": (300, 300)}
else:
    W, H = 2400, 3200
    S = 1.0
    OUT_W, OUT_H = W, H
    Y_OFF = 0
    OUT_DIR = SALIDAS
    GUARDAR_KW = {"compress_level": 3}

NB = TRABAJO / "nb"


def sc(v: float) -> int:
    return int(round(v * S))


def scf(v: float) -> float:
    return v * S


def fuente(nombre: str, tam: float):
    return cargar_fuente(nombre, max(1, int(round(tam * S))))


def _guardar(img: Image.Image, nombre: str) -> Path:
    out = OUT_DIR / nombre
    img.save(out, **GUARDAR_KW)
    return out


def _unsharp_nb(img: Image.Image) -> Image.Image:
    if IMPRENTA_ISO_A:
        return img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=50, threshold=2))
    return img


# ---------------------------------------------------------------------------
# LÁMINA VIII · GENOVESA · 1923 (Constructivismo / Collage Dada)
# ---------------------------------------------------------------------------
def poster_08_genovesa_constructivista():
    print(f"→ Construyendo 08_genovesa_constructivista_1923 ({OUT_W}×{OUT_H})...")
    crema = np.array([239, 231, 214], np.float32) / 255.0
    negro = (20, 20, 22)
    rojo = (204, 48, 36)
    ocre = (224, 166, 56)
    crema_rgb = (239, 231, 214)

    papel = np.full((OUT_H, OUT_W, 3), crema, dtype=np.float32)

    # Preparar foto histórica real: Darwin Bay, Tower/Genovesa Island (1923)
    db_raw = Image.open(DESCARGAS / "darwin_bay_1923.jpg").convert("L")
    db_w, db_h = sc(2040), sc(1420)
    db_fit = ajustar_cover(db_raw, db_w, db_h, ax=0.50, ay=0.52)
    db_l = normalizar_contraste(np.asarray(db_fit, dtype=np.float32) / 255.0, 2.5, 98.5)
    # Contraste tipográfico constructivista: negro carbón y papel hueso cálido
    db_duo = duotono(db_l, (0.07, 0.07, 0.08), (0.95, 0.91, 0.82), gamma=1.08)

    # Dibujar fondo geométrico constructivista primero en PIL (full canvas)
    base_im = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    bd = ImageDraw.Draw(base_im)

    # Gran cuña diagonal negra superior izquierda (arquitectura Rodchenko)
    # En modo ISO A se extiende hasta y=0 sin dejar franja crema arriba
    bd.polygon([(0, 0), (OUT_W, 0), (OUT_W, Y_OFF + sc(560)), (0, Y_OFF + sc(860))], fill=negro)
    # Banda diagonal roja bermellón vibrante que corta el póster en dinámico
    bd.polygon(
        [(0, Y_OFF + sc(1620)), (OUT_W, Y_OFF + sc(1140)), (OUT_W, Y_OFF + sc(1400)), (0, Y_OFF + sc(1880))],
        fill=rojo,
    )
    # Gran círculo solar ocre detrás de la esquina superior derecha del bloque fotográfico
    bd.ellipse((sc(1520), Y_OFF + sc(460), sc(2240), Y_OFF + sc(1180)), fill=ocre)

    # Pegar la fotografía real de 1923 dentro de un bloque inclinado/desfasado limpio (marco duro)
    px0, py0 = sc(180), Y_OFF + sc(900)
    arr_base = np.asarray(base_im, dtype=np.float32) / 255.0
    del base_im

    # Sombra dura offset constructivista (sin difuminar)
    sh_off = sc(24)
    arr_base[py0 + sh_off : py0 + db_h + sh_off, px0 + sh_off : px0 + db_w + sh_off] = np.array(negro, np.float32) / 255.0
    # Corte diagonal de acento rojo en la parte derecha/superior sobre el cielo de 1923
    arr_base[py0 : py0 + db_h, px0 : px0 + db_w] = db_duo

    # Superponer una franja geométrica roja translúcida en el borde izquierdo de la foto (collage Dada)
    yy, xx = np.mgrid[0:db_h, 0:db_w].astype(np.float32)
    mask_tri = (xx < scf(260)) & (yy < (scf(260) - xx) * 1.45)
    red_f = np.array(rojo, np.float32) / 255.0
    arr_base[py0 : py0 + db_h, px0 : px0 + db_w][mask_tri] = (
        arr_base[py0 : py0 + db_h, px0 : px0 + db_w][mask_tri] * 0.25 + red_f * 0.75
    )

    # Collage pop/Dada: el cangrejo escarlata REAL de Isabel Cooper (1924, DP) en la esquina inferior derecha
    crab = Image.open(DESCARGAS / "cooper_crab_1924.jpg").convert("RGB")
    crab_w = sc(880)
    crab_h = int(round(crab.height * crab_w / crab.width))
    crab_rs = crab.resize((crab_w, crab_h), Image.Resampling.LANCZOS)
    crab_arr = np.asarray(crab_rs, dtype=np.float32) / 255.0
    # Máscara limpia sobre el fondo blanco puro de la lámina de 1924
    dist_white = np.sqrt(((1.0 - crab_arr) ** 2).sum(axis=2))
    m_crab = np.clip((dist_white - 0.14) / 0.10, 0.0, 1.0)
    m_crab = gaussian_filter(m_crab, sigma=0.8 * S)
    cx0, cy0 = sc(1360), Y_OFF + sc(2110)
    sub = arr_base[cy0 : cy0 + crab_h, cx0 : cx0 + crab_w]
    arr_base[cy0 : cy0 + crab_h, cx0 : cx0 + crab_w] = sub * (1.0 - m_crab[:, :, None]) + crab_arr * m_crab[:, :, None]

    # Grano nativo unificado de cartel impreso de época
    arr_base = aplicar_grano(arr_base, fuerza=0.020, semilla=88)
    img = Image.fromarray((np.clip(arr_base, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del arr_base
    draw = ImageDraw.Draw(img)

    # Bloque tipográfico constructivista brutalmente limpio
    draw.rectangle((sc(140), Y_OFF + sc(120), sc(480), Y_OFF + sc(134)), fill=rojo)
    texto_espaciado(draw, (sc(140), Y_OFF + sc(152)), "ARCHIVO VIVO · SERIE II · VANGUARDIAS", fuente("Jost-500-Medium.ttf", 26), crema_rgb, espacio=scf(6))
    texto_espaciado(draw, (OUT_W - sc(140), Y_OFF + sc(152)), "LÁMINA VIII", fuente("Jost-500-Medium.ttf", 26), ocre, espacio=scf(6), alinear="right")

    texto_espaciado(draw, (sc(132), Y_OFF + sc(232)), "GENOVESA", fuente("Jost-500-Medium.ttf", 198), crema_rgb, espacio=scf(12))
    texto_espaciado(draw, (sc(140), Y_OFF + sc(472)), "EXPEDICIÓN HARRISON WILLIAMS  ·  BAHÍA DARWIN", fuente("Jost-400-Book.ttf", 34), ocre, espacio=scf(6))

    # Año gigante en la banda diagonal crema/negra debajo de la foto
    texto_espaciado(draw, (sc(165), Y_OFF + sc(2405)), "1923", fuente("Jost-500-Medium.ttf", 250), negro, espacio=scf(10))
    draw.rectangle((sc(170), Y_OFF + sc(2682), sc(1080), Y_OFF + sc(2694)), fill=rojo)
    texto_espaciado(draw, (sc(170), Y_OFF + sc(2722)), "ISLA TOWER (GENOVESA)  ·  00° 19' N · 89° 57' W", fuente("Jost-500-Medium.ttf", 27), negro, espacio=scf(4))
    draw.text((sc(170), Y_OFF + sc(2772)), "Collage constructivista sobre foto real de 1923 y lámina de Grapsus grapsus (1924).", font=fuente("OldStandard-Italic.ttf", 36), fill=(72, 64, 56))

    # Marco perimetral del bloque fotográfico
    draw.rectangle((px0, py0, px0 + db_w, py0 + db_h), outline=negro, width=max(1, sc(5)))

    # Etiqueta tipo sello postal/constructivista en la foto
    draw.rectangle((px0 + sc(44), py0 + db_h - sc(92), px0 + sc(490), py0 + db_h - sc(36)), fill=rojo)
    texto_espaciado(draw, (px0 + sc(267), py0 + db_h - sc(76)), "DARWIN BAY · FOTO REAL 1923", fuente("Jost-500-Medium.ttf", 22), crema_rgb, espacio=scf(3), alinear="center")

    # Sello circular rojo en el bloque del cangrejo
    draw.ellipse((sc(1160), Y_OFF + sc(2380), sc(1320), Y_OFF + sc(2540)), outline=rojo, width=max(1, sc(5)))
    texto_espaciado(draw, (sc(1240), Y_OFF + sc(2425)), "NO.", fuente("Jost-500-Medium.ttf", 22), rojo, espacio=scf(4), alinear="center")
    texto_espaciado(draw, (sc(1240), Y_OFF + sc(2458)), "08", fuente("Jost-500-Medium.ttf", 48), negro, espacio=scf(2), alinear="center")

    # Pie editorial limpio
    draw.line((sc(140), Y_OFF + H - sc(185), OUT_W - sc(140), Y_OFF + H - sc(185)), fill=negro, width=max(1, sc(3)))
    f_c = fuente("Jost-400-Book.ttf", 20)
    texto_espaciado(draw, (sc(140), Y_OFF + H - sc(150)), "FUENTES: GALÁPAGOS: WORLD'S END (1924, HARRISON WILLIAMS / ISABEL COOPER, DP)", f_c, (62, 56, 50), espacio=scf(3))
    texto_espaciado(draw, (OUT_W - sc(140), Y_OFF + H - sc(150)), "SOS GALÁPAGOS · USFQ · CC BY 4.0", f_c, rojo, espacio=scf(4), alinear="right")

    return _guardar(img, "08_genovesa_constructivista_1923.png")


# ---------------------------------------------------------------------------
# LÁMINA IX · CORRIENTE · 1926 (Ukiyo-e / Hokusai × Oceanografía × Grabado)
# ---------------------------------------------------------------------------
def poster_09_humboldt_ukiyoe():
    print(f"→ Construyendo 09_humboldt_ukiyoe_1926 ({OUT_W}×{OUT_H})...")
    papel_crema = np.array([244, 239, 229], np.float32) / 255.0
    papel = np.full((OUT_H, OUT_W, 3), papel_crema, dtype=np.float32)

    # Fondo Hokusai × Oceanografía térmica (Nano Banana)
    bg_raw = Image.open(NB / "current_rip_bg.jpg").convert("RGB")
    bw, bh = sc(2080), sc(2500)
    bx0, by0 = (OUT_W - bw) // 2, Y_OFF + sc(160)
    bg_fit = _unsharp_nb(ajustar_cover(bg_raw, bw, bh, ax=0.5, ay=0.5))
    bg_arr = np.asarray(bg_fit, dtype=np.float32) / 255.0
    del bg_fit

    # Grabado real de 1926: Life of the Current Rip (William Beebe, BHL, Sin restricciones)
    eng_raw = Image.open(DESCARGAS / "arcturus_fig12.jpg").convert("L")
    eng_crop = eng_raw.crop((365, 25, 3300, 1915))
    eng_h = sc(1180)
    eng_fit = ajustar_cover(eng_crop, bw, eng_h, ax=0.45, ay=0.45)

    # Aislar principalmente las siluetas oscuras (fragatas, piqueros, delfines y tiburones)
    # con umbral más limpio para eliminar la banda gris del cielo/mar y fundirlos en el oleaje
    eng_l = normalizar_contraste(np.asarray(eng_fit, dtype=np.float32) / 255.0, 2.0, 74.0)
    tinta_mask = np.clip((0.58 - eng_l) / 0.42, 0.0, 1.0) ** 1.25
    # Desvanecimiento suave hacia arriba, abajo y bordes
    yy_e = np.linspace(0, 1, eng_h, dtype=np.float32)[:, None]
    fade_v = np.clip((1.0 - yy_e) / 0.36, 0.0, 1.0) * np.clip(yy_e / 0.14, 0.0, 1.0)
    tinta_mask *= fade_v
    # Color de tinta: azul Prusia abisal profundo (evoca cianotipia y grabado japonés)
    ink_col = np.array([0.05, 0.13, 0.23], np.float32)[None, None, :]
    eng_y0 = sc(180)
    sub = bg_arr[eng_y0 : eng_y0 + eng_h, :]
    bg_arr[eng_y0 : eng_y0 + eng_h, :] = sub * (1.0 - tinta_mask[:, :, None] * 0.90) + ink_col * (tinta_mask[:, :, None] * 0.90)

    papel[by0 : by0 + bh, bx0 : bx0 + bw] = bg_arr
    del bg_arr
    # Grano nativo continuo sobre toda la lámina (incluye márgenes crema ISO A)
    papel = aplicar_grano(papel, fuerza=0.017, semilla=91)

    img = Image.fromarray((np.clip(papel, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del papel
    draw = ImageDraw.Draw(img)

    indigo = (18, 42, 68)
    bermellon = (196, 62, 46)
    pizarra = (86, 98, 108)
    crema = (244, 239, 229)

    # Marco fino doble estilo estampa japonesa contemporánea
    draw.rectangle((bx0 - sc(2), by0 - sc(2), bx0 + bw + sc(2), by0 + bh + sc(2)), outline=indigo, width=max(1, sc(3)))
    draw.rectangle((bx0 - sc(16), by0 - sc(16), bx0 + bw + sc(16), by0 + bh + sc(16)), outline=(170, 162, 148), width=max(1, sc(1)))

    # Sello vermellón estilo hanko en la esquina superior derecha dentro de la estampa
    sx0, sy0, sw, sh = bx0 + bw - sc(150), by0 + sc(70), sc(88), sc(178)
    draw.rounded_rectangle((sx0, sy0, sx0 + sw, sy0 + sh), radius=sc(8), fill=bermellon)
    draw.rounded_rectangle((sx0 + sc(7), sy0 + sc(7), sx0 + sw - sc(7), sy0 + sh - sc(7)), radius=sc(5), outline=crema, width=max(1, sc(2)))
    texto_espaciado(draw, (sx0 + sw // 2, sy0 + sc(26)), "GAL", fuente("Jost-500-Medium.ttf", 22), crema, espacio=scf(2), alinear="center")
    draw.line((sx0 + sc(18), sy0 + sc(64), sx0 + sw - sc(18), sy0 + sc(64)), fill=crema, width=max(1, sc(2)))
    texto_espaciado(draw, (sx0 + sw // 2, sy0 + sc(82)), "19", fuente("OldStandard-Bold.ttf", 34), crema, espacio=0, alinear="center")
    texto_espaciado(draw, (sx0 + sw // 2, sy0 + sc(122)), "26", fuente("OldStandard-Bold.ttf", 34), crema, espacio=0, alinear="center")

    # Etiqueta editorial sutil en la esquina inferior izquierda de la estampa
    draw.rectangle((bx0 + sc(44), by0 + bh - sc(86), bx0 + sc(545), by0 + bh - sc(34)), fill=indigo)
    texto_espaciado(draw, (bx0 + sc(294), by0 + bh - sc(71)), "LIFE OF THE CURRENT RIP · FIG. 12", fuente("Jost-400-Book.ttf", 20), crema, espacio=scf(3), alinear="center")

    # Bloque tipográfico inferior sobre papel de algodón crema
    yb = by0 + bh + sc(60)
    texto_espaciado(draw, (sc(160), yb), "HUMBOLDT", fuente("CormorantGaramond-SemiBold.ttf", 126), indigo, espacio=scf(12))
    texto_espaciado(draw, (OUT_W - sc(160), yb + sc(30)), "LÁMINA IX", fuente("Jost-500-Medium.ttf", 26), bermellon, espacio=scf(6), alinear="right")
    texto_espaciado(draw, (OUT_W - sc(160), yb + sc(74)), "UKIYO-E · OCEANOGRAFÍA", fuente("Jost-400-Book.ttf", 21), pizarra, espacio=scf(4), alinear="right")

    draw.line((sc(160), yb + sc(165), OUT_W - sc(160), yb + sc(165)), fill=indigo, width=max(1, sc(2)))
    draw.text((sc(160), yb + sc(190)), "Fragatas, piqueros y delfines sobre la convergencia térmica ecuatorial.", font=fuente("OldStandard-Italic.ttf", 40), fill=(52, 60, 68))

    yf = Y_OFF + H - sc(155)
    f_c = fuente("Jost-400-Book.ttf", 20)
    texto_espaciado(draw, (sc(160), yf), "GRABADO: THE ARCTURUS ADVENTURE (1926, BEEBE / ROSE, BHL — SIN RESTRICCIONES)  ·  ARTE: NANO BANANA", f_c, pizarra, espacio=scf(2.5))
    texto_espaciado(draw, (OUT_W - sc(160), yf), "SOS GALÁPAGOS · USFQ · CC BY 4.0", f_c, bermellon, espacio=scf(3.5), alinear="right")

    return _guardar(img, "09_humboldt_ukiyoe_1926.png")


# ---------------------------------------------------------------------------
# LÁMINA X · NARBOROUGH · 1814 / 1905 (Data-Art sísmico × Manuscrito BnF)
# ---------------------------------------------------------------------------
def poster_10_narborough_sismo():
    print(f"→ Construyendo 10_narborough_sismo_1905 ({OUT_W}×{OUT_H})...")
    bg_raw = Image.open(NB / "seismic_bg.jpg").convert("RGB")
    # Full-bleed real: extiende seismic_bg.jpg a OUT_W × OUT_H (sin franjas planas)
    bg_fit = _unsharp_nb(ajustar_cover(bg_raw, OUT_W, OUT_H, ax=0.5, ay=0.5))
    papel = np.asarray(bg_fit, dtype=np.float32) / 255.0
    del bg_fit

    # Extraer la caligrafía REAL del dossier sísmico 1905 de BnF:
    # "1814 · 4 August · Insel Narborough · Galapagos" (preserva "1814" completo, borra solo el folio circular "3")
    ms_path = DESCARGAS / "full" / "seismes_1905_p3.jpg" if IMPRENTA_ISO_A else DESCARGAS / "seismes_1905_p3.jpg"
    s3 = Image.open(ms_path).convert("L")
    rx, ry = s3.width / 3820.0, s3.height / 4423.0
    ms_crop = s3.crop((
        int(round(780 * rx)),
        int(round(325 * ry)),
        int(round(3050 * rx)),
        int(round(1560 * ry)),
    ))
    ms_w = sc(1860)
    ms_h = int(round(ms_crop.height * ms_w / ms_crop.width))
    ms_rs = np.asarray(ms_crop.resize((ms_w, ms_h), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    ms_n = normalizar_contraste(ms_rs, 2.0, 82.0)
    # Tinta manuscrita invertida → brilla en marfil-oro sobre obsidiana
    ink_alpha = np.clip((0.72 - ms_n) / 0.55, 0.0, 1.0)
    # Borrar únicamente el pequeño folio circular "3" arriba a la derecha (x > 0.56, y < 0.055)
    ink_alpha[: int(ms_h * 0.056), int(ms_w * 0.56) : int(ms_w * 0.66)] = 0.0
    # Suave desvanecimiento perimetral para evitar cualquier borde de papel escaneado
    yy_m, xx_m = np.mgrid[0:ms_h, 0:ms_w].astype(np.float32)
    f_edge = (
        np.clip(xx_m / scf(90.0), 0, 1) * np.clip((ms_w - 1 - xx_m) / scf(90.0), 0, 1)
        * np.clip(yy_m / scf(45.0), 0, 1) * np.clip((ms_h - 1 - yy_m) / scf(70.0), 0, 1)
    )
    ink_alpha *= f_edge
    gold_ink = np.array([0.96, 0.89, 0.74], np.float32)[None, None, :]
    mx0, my0 = (OUT_W - ms_w) // 2, Y_OFF + sc(515)
    sub = papel[my0 : my0 + ms_h, mx0 : mx0 + ms_w]
    papel[my0 : my0 + ms_h, mx0 : mx0 + ms_w] = sub * (1.0 - ink_alpha[:, :, None] * 0.90) + gold_ink * (ink_alpha[:, :, None] * 0.90)

    # Elemento biológico real: cabeza de iguana marina dibujada en 1924 (Isabel Cooper, DP)
    # Tratamiento grabado al aguafuerte en cobre-plata: sombras oscuras y luces de escama metálicas
    ig_ink = Image.open(DESCARGAS / "cooper_iguana_head_1924.jpg").convert("L")
    ig_w = sc(880)
    ig_h = int(round(ig_ink.height * ig_w / ig_ink.width))
    ig_rs = np.asarray(ig_ink.resize((ig_w, ig_h), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    ig_mask = np.clip((0.93 - ig_rs) / 0.16, 0.0, 1.0)
    # Conservar la textura real de escamas (negro profundo en sombras, cobre luminoso en crestas/escamas claras)
    ig_norm = normalizar_contraste(ig_rs, 4.0, 92.0)
    ig_col = tritono(
        ig_norm,
        sombra_rgb=(0.06, 0.06, 0.07),
        medio_rgb=(0.58, 0.34, 0.24),
        luz_rgb=(0.95, 0.78, 0.62),
        punto_medio=0.45,
    )
    ix0, iy0 = sc(175), Y_OFF + sc(2005)
    sub_i = papel[iy0 : iy0 + ig_h, ix0 : ix0 + ig_w]
    papel[iy0 : iy0 + ig_h, ix0 : ix0 + ig_w] = sub_i * (1.0 - ig_mask[:, :, None] * 0.92) + ig_col * (ig_mask[:, :, None] * 0.92)

    papel = aplicar_grano(papel, fuerza=0.015, semilla=105)
    img = Image.fromarray((np.clip(papel, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del papel
    draw = ImageDraw.Draw(img)

    marfil = (242, 232, 214)
    magma = (232, 108, 62)
    oro = (224, 178, 104)
    gris = (158, 152, 146)

    # Cabecera editorial brutalista-museo
    draw.line((sc(160), Y_OFF + sc(140), OUT_W - sc(160), Y_OFF + sc(140)), fill=(92, 76, 68), width=max(1, sc(2)))
    texto_espaciado(draw, (sc(160), Y_OFF + sc(168)), "ARCHIVO VIVO · SERIE II · VANGUARDIAS", fuente("Jost-500-Medium.ttf", 26), gris, espacio=scf(6))
    texto_espaciado(draw, (OUT_W - sc(160), Y_OFF + sc(168)), "LÁMINA X", fuente("Jost-500-Medium.ttf", 26), magma, espacio=scf(6), alinear="right")

    texto_espaciado(draw, (OUT_W // 2, Y_OFF + sc(250)), "NARBOROUGH", fuente("Jost-500-Medium.ttf", 142), marfil, espacio=scf(14), alinear="center")
    texto_espaciado(draw, (OUT_W // 2, Y_OFF + sc(405)), "DOSSIER 299 BIS  ·  SISMOS Y FUEGO  ·  FERNANDINA", fuente("Jost-400-Book.ttf", 24), oro, espacio=scf(7), alinear="center")

    # Columna de datos / ficha técnica a la derecha junto al grabado de 1924
    tx = sc(1190)
    ty = Y_OFF + sc(2280)
    draw.rectangle((tx, ty - sc(28), tx + sc(96), ty - sc(22)), fill=magma)
    texto_espaciado(draw, (tx, ty), "REGISTRO HISTÓRICO", fuente("Jost-500-Medium.ttf", 22), magma, espacio=scf(4))
    texto_espaciado(draw, (tx, ty + sc(46)), "4 AGOSTO 1814", fuente("OldStandard-Bold.ttf", 58), marfil, espacio=scf(2))
    texto_espaciado(draw, (tx, ty + sc(122)), "00° 22' S  ·  91° 33' W", fuente("Jost-400-Book.ttf", 28), oro, espacio=scf(5))
    f_d = fuente("OldStandard-Italic.ttf", 34)
    draw.text((tx, ty + sc(186)), "Erupción histórica documentada en el", font=f_d, fill=gris)
    draw.text((tx, ty + sc(230)), "fondo sísmico de Fernand de Montessus", font=f_d, fill=gris)
    draw.text((tx, ty + sc(274)), "de Ballore (1905, BnF / Gallica).", font=f_d, fill=gris)

    # Pequeña escala sísmica gráfica minimalista
    sy = ty + sc(356)
    draw.line((tx, sy, OUT_W - sc(160), sy), fill=(112, 92, 82), width=max(1, sc(2)))
    for k in range(0, 11):
        xk = tx + int(k * (OUT_W - sc(160) - tx) / 10)
        hl = sc(24) if k % 5 == 0 else sc(12)
        draw.line((xk, sy - hl, xk, sy), fill=oro if k % 5 == 0 else magma, width=max(1, sc(2)))
    texto_espaciado(draw, (tx, sy + sc(16)), "ARCHIVO 1905", fuente("Jost-400-Book.ttf", 18), gris, espacio=scf(3))
    texto_espaciado(draw, (OUT_W - sc(160), sy + sc(16)), "PULSO CONTEMPORÁNEO", fuente("Jost-400-Book.ttf", 18), magma, espacio=scf(3), alinear="right")

    # Pie institucional
    yf = Y_OFF + H - sc(150)
    draw.line((sc(160), yf - sc(26), OUT_W - sc(160), yf - sc(26)), fill=(76, 66, 62), width=max(1, sc(1)))
    f_c = fuente("Jost-400-Book.ttf", 19)
    texto_espaciado(draw, (sc(160), yf), "FUENTES: BNF / GALLICA (1905, DP)  ·  ISABEL COOPER (1924, DP)  ·  ARTE: NANO BANANA", f_c, gris, espacio=scf(2.5))
    texto_espaciado(draw, (OUT_W - sc(160), yf), "SOS GALÁPAGOS · USFQ · CC BY 4.0", f_c, magma, espacio=scf(3), alinear="right")

    return _guardar(img, "10_narborough_sismo_1905.png")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    modo = f"IMPRENTA ISO A ({OUT_W}×{OUT_H} px, 300 DPI)" if IMPRENTA_ISO_A else f"NORMAL ({OUT_W}×{OUT_H} px)"
    print(f"Serie II — Modo: {modo}")
    hechos = []
    for fn in (
        poster_08_genovesa_constructivista,
        poster_09_humboldt_ukiyoe,
        poster_10_narborough_sismo,
    ):
        hechos.append(fn())
        gc.collect()
    print("\n✓ Láminas Serie II (VIII–X) generadas:")
    for p in hechos:
        print(f"  - {p} ({p.stat().st_size / (1024*1024):.1f} MB)")


if __name__ == "__main__":
    main()
