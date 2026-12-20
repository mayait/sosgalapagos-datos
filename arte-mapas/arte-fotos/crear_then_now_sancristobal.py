# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Serie «ARTELÁPAGOS · San Cristóbal: Then & Now» (6 pósters ISO A + 6 tarjetas A6).

Contrasta fotografías REALES de Hacienda El Progreso, Puerto Chico / Wreck Bay y
Manuel J. Cobos (1888, pre-1904, 1905, 1927 — dominio público) con fotografías
REALES actuales de San Cristóbal y Puerto Baquerizo Moreno (Wikimedia Commons,
CC BY-SA, acreditadas explícitamente en cada lámina y tarjeta) en **6 estilos
artísticos distintos** sobre papel blanco algodón (#FDFDFB).

Sin paisajes inventados por IA: 100 % registro documental real.

Uso:
  geodatos/.venv/bin/python -I arte-fotos/crear_then_now_sancristobal.py
"""
import gc
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from componer_helpers import (  # noqa: E402
    DESCARGAS,
    SALIDAS,
    ajustar_cover,
    cargar_fuente,
    duotono,
    grano_papel,
    normalizar_contraste,
    texto_espaciado,
    tritono,
)

W, H = 4961, 7016
CW, CH = 1500, 2100
PROG = DESCARGAS / "progreso"
FULL = DESCARGAS / "full"
OUT = SALIDAS / "artelapagos_then_now"
OUT_P = OUT / "posters"
OUT_C = OUT / "cards"

WHITE = (253, 253, 251)
INK = (24, 25, 27)
MUTED = (126, 124, 120)
RULE = (212, 208, 200)


ITEMS = [
    dict(
        id="TN01", slug="el_progreso_diptych", title="EL PROGRESO",
        subtitle="1888  /  2013  ·  SAN CRISTOBAL",
        accent=(76, 102, 72), font="CormorantGaramond-SemiBold.ttf", size=214,
        credit="1888: USS ALBATROSS (NARA, PD)  ·  2013: SAN CRISTOBAL HIGHLANDS (CC BY-SA 4.0)",
        story_title="From sugar estate to living highlands",
        story=(
            "Top: Hacienda El Progreso photographed in April 1888 by the U.S. Fish Commission "
            "steamer Albatross. Bottom: real San Cristobal highlands photographed in 2013, "
            "looking past basalt field walls toward the Pacific horizon where cane fields once stood."
        ),
        source="NARA/DPLA (1888, PD) & Wikimedia Commons (2013, CC BY-SA 4.0)",
        license="PD + CC BY-SA 4.0",
    ),
    dict(
        id="TN02", slug="el_progreso_diagonal", title="CHATHAM",
        subtitle="1888  ×  2013  ·  REAL BLEND",
        accent=(52, 98, 78), font="OldStandard-Bold.ttf", size=216,
        credit="1888: USS ALBATROSS (NARA, PD)  ·  2013: SAN CRISTOBAL HIGHLANDS (CC BY-SA 4.0)",
        story_title="One diagonal slice across 125 years",
        story=(
            "No AI scenery here: this collage splices the real 1888 sepia settlement of "
            "Hacienda El Progreso directly against a real 2013 photograph of San Cristobal's "
            "green highlands under equatorial sky—contrasting timber thatch and living canopy."
        ),
        source="NARA/DPLA (1888, PD) & Wikimedia Commons (2013, CC BY-SA 4.0)",
        license="PD + CC BY-SA 4.0",
    ),
    dict(
        id="TN03", slug="wreck_bay_1927_now", title="WRECK BAY",
        subtitle="1927  /  2015  ·  PUERTO CHICO",
        accent=(26, 108, 156), font="Jost-500-Medium.ttf", size=214,
        credit="1927: DECAUVILLE & LIGHTHOUSE (PD)  ·  2015: WATER TAXI (CC BY-SA 2.0)",
        story_title="Iron rail carts to yellow water taxis",
        story=(
            "Above: Wreck Bay in 1927, showing the Decauville freight cart, pack donkeys, "
            "and the archipelago's lone lighthouse beside 'Johnson from London's' shack. "
            "Below: the same harbor today, Puerto Baquerizo Moreno, crisscrossed by bright water taxis."
        ),
        source="Wikimedia Commons: 1927 (PD) & 2015 (CC BY-SA 2.0)",
        license="PD + CC BY-SA 2.0",
    ),
    dict(
        id="TN04", slug="decauville_oval_1905", title="DECAUVILLE",
        subtitle="HIGHLANDS 1905  ×  COLOR",
        accent=(188, 52, 42), font="CormorantGaramond-SemiBold.ttf", size=212,
        credit="1905: DECAUVILLE RAILWAY (PD)  ·  2015: PUERTO BAQUERIZO MORENO (CC BY-SA 2.0)",
        story_title="An oval window framed in island vermilion",
        story=(
            "This 1905 engraving depicts the narrow-gauge Decauville railway built by Manuel J. "
            "Cobos to haul sugarcane across El Progreso's misty slopes. Layered over real modern "
            "flamboyant blooms from Puerto Baquerizo Moreno, monochrome history meets vivid present."
        ),
        source="Wikimedia Commons: 1905 (PD) & 2015 (CC BY-SA 2.0)",
        license="PD + CC BY-SA 2.0",
    ),
    dict(
        id="TN05", slug="puerto_chico_pier_1905", title="PUERTO CHICO",
        subtitle="HACIENDA PIER  ·  1905",
        accent=(178, 78, 48), font="OldStandard-Bold.ttf", size=198,
        credit="DECAUVILLE RAILWAY PIER, SAN CRISTOBAL, 1905 (PUBLIC DOMAIN)",
        story_title="End of the line at the Pacific pier",
        story=(
            "Iron rails ran downhill from Hacienda El Progreso straight onto this timber jetty "
            "in Puerto Chico (now Puerto Baquerizo Moreno). Rendered in two-ink terracotta "
            "risograph, the 1905 decorative frame celebrates early island engineering."
        ),
        source="Wikimedia Commons (1905 engraving) · Public Domain",
        license="Public Domain",
    ),
    dict(
        id="TN06", slug="cobos_sucre_pop", title="UN SUCRE",
        subtitle="INGENIO PROGRESO  ·  PRE-1904",
        accent=(226, 46, 128), font="Jost-500-Medium.ttf", size=222,
        credit="HACIENDA EL PROGRESO 1 SUCRE NOTE, PRE-1904 (PUBLIC DOMAIN)  ·  POP EDITION",
        story_title="Private currency of an isolated empire",
        story=(
            "Before his assassination in 1904, Manuel J. Cobos issued his own paper money "
            "bearing the steamship and signature of Ingenio 'Progreso,' Chatam Island. "
            "Repeated in three Warhol-inspired inks, historical ephemera becomes bold Pop Art."
        ),
        source="1 Sucre banknote of Hacienda El Progreso (pre-1904) · Public Domain",
        license="Public Domain",
    ),
]


def _grano(arr: np.ndarray, fuerza: float = 0.009, semilla: int = 42, sigma: float = 1.2) -> np.ndarray:
    g = grano_papel(arr.shape[0], arr.shape[1], fuerza=fuerza, semilla=semilla, sigma=sigma)
    arr += g[:, :, None]
    np.clip(arr, 0.0, 1.0, out=arr)
    return arr


def _ep_1888_inner() -> Image.Image:
    p = FULL / "el_progreso_1888.jpg"
    im = Image.open(p if p.exists() else DESCARGAS / "el_progreso_1888.jpg").convert("RGB")
    sw, sh = im.size
    sx, sy = sw / 3840.0, sh / 3235.0
    return im.crop((int(258 * sx), int(200 * sy), int(3458 * sx), int(2768 * sy)))


def _pie(draw: ImageDraw.ImageDraw, item: dict):
    f_t = cargar_fuente(item["font"], item["size"])
    texto_espaciado(draw, (W // 2, 6135), item["title"], f_t, INK, espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2, 6135 + item["size"] + 38), item["subtitle"], cargar_fuente("Jost-400-Book.ttf", 44), item["accent"], espacio=12, alinear="center")
    texto_espaciado(draw, (W // 2, H - 155), f"ARTELAPAGOS · {item['id']}  ·  {item['credit']}", cargar_fuente("Jost-400-Book.ttf", 25), (146, 144, 140), espacio=4, alinear="center")


def render_poster(item: dict) -> Path:
    papel = np.full((H, W, 3), np.array(WHITE, np.float32) / 255.0, dtype=np.float32)
    mw, mh = 4360, 5600
    x0, y0 = (W - mw) // 2, 280
    tid = item["id"]
    borde = True

    if tid == "TN01":
        # Díptico horizontal limpio: 1888 arriba / 2013 real abajo
        half = (mh - 80) // 2
        ep = ajustar_cover(_ep_1888_inner(), mw, half, ax=0.5, ay=0.55)
        ep_l = normalizar_contraste(np.asarray(ep.convert("L"), dtype=np.float32) / 255.0, 1.5, 98.8)
        papel[y0 : y0 + half, x0 : x0 + mw] = tritono(ep_l, (0.16, 0.13, 0.10), (0.56, 0.47, 0.37), (0.96, 0.91, 0.82), 0.52)

        mod = ajustar_cover(Image.open(PROG / "mod_highlands_2.jpg").convert("RGB"), mw, half, ax=0.5, ay=0.58)
        papel[y0 + half + 80 : y0 + half * 2 + 80, x0 : x0 + mw] = np.asarray(mod, dtype=np.float32) / 255.0
        borde = False

    elif tid == "TN02":
        # Fusión diagonal 100 % real: 1888 sepia ↔ 2013 verde real de San Cristóbal
        ep_f = ajustar_cover(_ep_1888_inner(), mw, mh, ax=0.50, ay=0.52)
        ep_l = normalizar_contraste(np.asarray(ep_f.convert("L"), dtype=np.float32) / 255.0, 1.5, 98.8)
        sepia = tritono(ep_l, (0.17, 0.13, 0.10), (0.56, 0.47, 0.37), (0.96, 0.91, 0.82), 0.52)
        mod_f = np.asarray(ajustar_cover(Image.open(PROG / "mod_highlands_1.jpg").convert("RGB"), mw, mh, ax=0.5, ay=0.45), dtype=np.float32) / 255.0
        yy, xx = np.mgrid[0:mh, 0:mw].astype(np.float32)
        d = (xx / mw - 0.48) * 1.12 - (yy / mh - 0.48) * 0.78
        m = np.clip((d + 0.002) / 0.004, 0.0, 1.0)[:, :, None]
        hl = np.exp(-(d / 0.0014) ** 2)[:, :, None]
        comp = sepia * (1.0 - m) + mod_f * m
        comp = comp * (1.0 - hl * 0.95) + np.array([0.98, 0.97, 0.94], np.float32)[None, None, :] * (hl * 0.95)
        papel[y0 : y0 + mh, x0 : x0 + mw] = comp

    elif tid == "TN03":
        # Wreck Bay 1927 (B/N plata) arriba / Taxi acuático 2015 real (cobalto y amarillo) abajo
        half = (mh - 80) // 2
        w27 = ajustar_cover(Image.open(PROG / "wreckbay_1927.jpg").convert("L"), mw, half, ax=0.45, ay=0.52)
        w27_l = normalizar_contraste(np.asarray(w27, dtype=np.float32) / 255.0, 2.0, 96.0)
        papel[y0 : y0 + half, x0 : x0 + mw] = duotono(w27_l, (0.07, 0.08, 0.09), (0.96, 0.94, 0.89), gamma=0.98)

        b15 = ajustar_cover(Image.open(PROG / "mod_baquerizo_2.jpg").convert("RGB"), mw, half, ax=0.55, ay=0.48)
        papel[y0 + half + 80 : y0 + half * 2 + 80, x0 : x0 + mw] = np.asarray(b15, dtype=np.float32) / 255.0
        borde = False

    elif tid == "TN04":
        # Fondo real vibrante de árbol flamboyán (Puerto Baquerizo Moreno 2015, recorte superior limpio sin cartel)
        bg_fl = np.asarray(ajustar_cover(Image.open(PROG / "mod_baquerizo_1.jpg").convert("RGB"), mw, mh, ax=0.5, ay=0.12), dtype=np.float32) / 255.0
        papel[y0 : y0 + mh, x0 : x0 + mw] = bg_fl
        # Pegar el grabado ovalado de 1905 centrado en marco crema limpio
        h05 = Image.open(PROG / "highlands_1905.jpg").convert("L")
        ow, oh = 3680, 2220
        h_fit = ajustar_cover(h05, ow, oh, ax=0.5, ay=0.5)
        hl = normalizar_contraste(np.asarray(h_fit, dtype=np.float32) / 255.0, 2.0, 92.0)
        h_duo = duotono(hl, (0.08, 0.14, 0.22), (0.99, 0.98, 0.95), gamma=0.92)
        ox, oy = (W - ow) // 2, y0 + (mh - oh) // 2
        # Borde blanco grueso tipo collage editorial
        pad_c = 42
        papel[oy - pad_c : oy + oh + pad_c, ox - pad_c : ox + ow + pad_c] = np.array(WHITE, np.float32) / 255.0
        papel[oy : oy + oh, ox : ox + ow] = h_duo

    elif tid == "TN05":
        # Grabado ornamental del muelle Decauville 1905 en risografía terracota/obsidiana sobre blanco puro
        borde = False
        p05 = Image.open(PROG / "pier_1905.jpg").convert("L")
        tw = 4120
        th = int(round(p05.height * tw / p05.width))
        if th > mh:
            th = mh
            tw = int(round(p05.width * th / p05.height))
        p_rs = p05.resize((tw, th), Image.Resampling.LANCZOS)
        pl = normalizar_contraste(np.asarray(p_rs, dtype=np.float32) / 255.0, 3.0, 88.0)
        # Risografía elegante terracota oscuro + hueso blanco puro
        p_riso = tritono(pl, (0.14, 0.08, 0.07), (0.72, 0.31, 0.20), (0.992, 0.992, 0.984), 0.56)
        px, py = (W - tw) // 2, y0 + (mh - th) // 2
        papel[py : py + th, px : px + tw] = p_riso

    elif tid == "TN06":
        # Billete REAL de 1 Sucre de Manuel J. Cobos (pre-1904) íntegro sin recortar bordes
        borde = False
        note = Image.open(PROG / "billete_cobos.jpg").convert("L")
        nw, nh = 3040, int(round(note.height * 3040 / note.width))
        note_fit = note.resize((nw, nh), Image.Resampling.LANCZOS)
        nl = normalizar_contraste(np.asarray(note_fit, dtype=np.float32) / 255.0, 4.0, 92.0)
        paletas = [
            ((0.06, 0.06, 0.09), (0.99, 0.92, 0.14)),  # Negro tinta / Amarillo ácido
            ((0.08, 0.08, 0.16), (0.04, 0.84, 0.90)),  # Azul tinta / Cian eléctrico
            ((0.12, 0.04, 0.10), (1.00, 0.16, 0.56)),  # Ciruela / Magenta pop
        ]
        gap = 190
        total_h = nh * 3 + gap * 2
        sy = y0 + (mh - total_h) // 2
        sx = (W - nw) // 2
        for i, (s_c, l_c) in enumerate(paletas):
            py = sy + i * (nh + gap)
            # Sombra pop desplazada en tinta contrastada
            off_cols = [(1.00, 0.16, 0.56), (0.99, 0.86, 0.08), (0.04, 0.84, 0.90)]
            papel[py + 28 : py + nh + 28, sx + 28 : sx + nw + 28] = np.array(off_cols[i], np.float32)
            papel[py : py + nh, sx : sx + nw] = duotono(nl, s_c, l_c, gamma=0.95)

    _grano(papel, fuerza=0.009, semilla=500 + ITEMS.index(item))
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    if borde:
        draw.rectangle((x0 - 2, y0 - 2, x0 + mw + 2, y0 + mh + 2), outline=(218, 214, 206), width=2)
    elif tid in ("TN01", "TN03"):
        half = (mh - 80) // 2
        draw.rectangle((x0 - 2, y0 - 2, x0 + mw + 2, y0 + half + 2), outline=(218, 214, 206), width=2)
        draw.rectangle((x0 - 2, y0 + half + 78, x0 + mw + 2, y0 + half * 2 + 82), outline=(218, 214, 206), width=2)
        yr_top, yr_bot = ("1888", "2013") if tid == "TN01" else ("1927", "2015")
        f_y = cargar_fuente("Jost-500-Medium.ttf", 34)
        texto_espaciado(draw, (x0, y0 + half + 20), yr_top, f_y, MUTED, espacio=6)
        texto_espaciado(draw, (x0 + mw, y0 + half + 20), yr_bot, f_y, item["accent"], espacio=6, alinear="right")

    _pie(draw, item)
    out = OUT_P / f"{item['id']}_{item['slug']}.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img
    gc.collect()
    return out


def render_card(item: dict, idx: int) -> Path:
    papel = np.full((CH, CW, 3), np.array(WHITE, np.float32) / 255.0, dtype=np.float32)
    _grano(papel, fuerza=0.007, semilla=600 + idx, sigma=1.0)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    dr = ImageDraw.Draw(img)
    pad = 128

    dr.rectangle((48, 48, CW - 48, CH - 48), outline=(222, 218, 210), width=2)
    texto_espaciado(dr, (pad, 130), "ARTELAPAGOS", cargar_fuente("Jost-500-Medium.ttf", 28), INK, espacio=9)
    texto_espaciado(dr, (CW - pad, 130), item["id"], cargar_fuente("Jost-500-Medium.ttf", 28), item["accent"], espacio=6, alinear="right")
    dr.line((pad, 190, CW - pad, 190), fill=RULE, width=2)

    dr.ellipse((pad, 254, pad + 26, 280), fill=item["accent"])
    texto_espaciado(dr, (pad + 44, 250), "SAN CRISTOBAL  ·  THEN & NOW", cargar_fuente("Jost-400-Book.ttf", 24), MUTED, espacio=4)

    texto_espaciado(dr, (pad, 368), item["title"], cargar_fuente(item["font"], 110), INK, espacio=7)
    dr.text((pad, 524), item["story_title"], font=cargar_fuente("OldStandard-Italic.ttf", 46), fill=item["accent"])
    dr.rectangle((pad, 620, pad + 96, 627), fill=item["accent"])

    f_b = cargar_fuente("OldStandard-Regular.ttf", 45)
    max_w = CW - pad * 2
    words, lines, cur = item["story"].split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if dr.textlength(t, font=f_b) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    cy = 698
    for ln in lines:
        dr.text((pad, cy), ln, font=f_b, fill=(44, 42, 40))
        cy += 70

    yb = CH - 350
    dr.line((pad, yb, CW - pad, yb), fill=RULE, width=2)
    texto_espaciado(dr, (pad, yb + 38), "ARCHIVE & CREDIT", cargar_fuente("Jost-500-Medium.ttf", 21), item["accent"], espacio=5)
    dr.text((pad, yb + 76), item["source"], font=cargar_fuente("OldStandard-Regular.ttf", 27), fill=(58, 56, 54))
    texto_espaciado(dr, (pad, yb + 132), f"LICENSE: {item['license'].upper()}", cargar_fuente("Jost-400-Book.ttf", 20), MUTED, espacio=4)
    texto_espaciado(dr, (pad, CH - 122), "SOS GALAPAGOS · USFQ", cargar_fuente("Jost-400-Book.ttf", 20), MUTED, espacio=5)
    texto_espaciado(dr, (CW - pad, CH - 122), "WALL PLACARD", cargar_fuente("Jost-400-Book.ttf", 20), MUTED, espacio=5, alinear="right")

    out = OUT_C / f"CARD_{item['id']}_{item['slug']}.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    return out


def construir_salidas(posters: list[Path], cards: list[Path]):
    # Muro 2×3 de los 6 pósters
    pw, ph, gap, pad, rgap = 460, 650, 42, 60, 46
    wall = Image.new("RGB", (pad * 2 + pw * 3 + gap * 2, pad * 2 + ph * 2 + rgap), (232, 230, 226))
    dw = ImageDraw.Draw(wall)
    for i, p in enumerate(posters):
        r, c = divmod(i, 3)
        x, y = pad + c * (pw + gap), pad + r * (ph + rgap)
        dw.rectangle((x + 6, y + 8, x + pw + 6, y + ph + 8), fill=(208, 205, 200))
        wall.paste(Image.open(p).resize((pw, ph), Image.Resampling.LANCZOS), (x, y))
        dw.rectangle((x, y, x + pw, y + ph), outline=(216, 214, 210), width=1)
    wall.save(OUT / "gallery_sancristobal_then_now_2x3.jpg", quality=94)

    # Hoja de las 6 tarjetas
    tw, th = 320, 448
    cs = Image.new("RGB", (pad * 2 + tw * 3 + gap * 2, pad * 2 + th * 2 + rgap), (232, 230, 226))
    dc = ImageDraw.Draw(cs)
    for i, p in enumerate(cards):
        r, c = divmod(i, 3)
        x, y = pad + c * (tw + gap), pad + r * (th + rgap)
        dc.rectangle((x + 5, y + 6, x + tw + 5, y + th + 6), fill=(208, 205, 200))
        cs.paste(Image.open(p).resize((tw, th), Image.Resampling.LANCZOS), (x, y))
    cs.save(OUT / "gallery_sancristobal_cards_2x3.jpg", quality=94)

    # PDFs multipágina
    p_pdf = OUT / "sancristobal_then_now_A2_catalog.pdf"
    p0 = Image.open(posters[0]).convert("RGB").resize((3508, 4961), Image.Resampling.LANCZOS)
    pr = [Image.open(p).convert("RGB").resize((3508, 4961), Image.Resampling.LANCZOS) for p in posters[1:]]
    p0.save(p_pdf, "PDF", save_all=True, append_images=pr, resolution=212.0, quality=90)
    for r in pr: r.close()
    p0.close()

    c_pdf = OUT / "sancristobal_then_now_cards_A6.pdf"
    c0 = Image.open(cards[0]).convert("RGB")
    cr = [Image.open(p).convert("RGB") for p in cards[1:]]
    c0.save(c_pdf, "PDF", save_all=True, append_images=cr, resolution=300.0, quality=92)
    for r in cr: r.close()
    c0.close()
    print(f"✓ PDFs listos: {p_pdf.stat().st_size/(1024*1024):.1f} MB | {c_pdf.stat().st_size/(1024*1024):.1f} MB")


def main():
    OUT_P.mkdir(parents=True, exist_ok=True)
    OUT_C.mkdir(parents=True, exist_ok=True)
    posters, cards = [], []
    for i, item in enumerate(ITEMS, 1):
        print(f"→ [{i}/6] {item['id']} · {item['title']}")
        posters.append(render_poster(item))
        cards.append(render_card(item, i))
    construir_salidas(posters, cards)
    print("✓ Serie San Cristóbal Then & Now completa.")


if __name__ == "__main__":
    main()
