# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).
"""Compone una colección curada de acercamientos artísticos de la litografía AGS 1927 con relieve moderno.

Reutiliza la mezcla física en luz lineal (sRGB <-> linear) de `litografia-a-color` (parámetros v2:
sol NW, sombra sepia cálida y brillo solar suave), aplicando pases de Blender Cycles de alta
resolución (`sub=1`, 4x más detalle de malla que la hoja entera).

Principios inviolables:
  - Cero binarización ni umbral duro sobre la tinta litográfica original.
  - Tipografía 100 % comercialmente libre: PT Serif, PT Serif Caption y PT Sans (SIL OFL 1.1).
  - Barra de escala calculada con la escala métrica real del escaneo (84,977 m/px en el ecuador).
  - Cálculo honesto de los ppp reales del escaneo original en cada lámina y cada panel.

Uso:
  geodatos/.venv/bin/python -I 02_componer_acercamientos.py <config.json>
"""
import os
import json
import math
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as ndi

def _expandir(x):
    """Expande ${ENTREGAS}, ${ARTE_TRABAJO} y demás variables de entorno en las rutas de la configuración."""
    if isinstance(x, str):
        return os.path.expandvars(x)
    if isinstance(x, list):
        return [_expandir(v) for v in x]
    if isinstance(x, dict):
        return {k: _expandir(v) for k, v in x.items()}
    return x


Image.MAX_IMAGE_PIXELS = None

# Escala real en el ecuador medida sobre ags1927_full.jpg (8833x7751) a partir de registro.json y dem_info.json
M_POR_PX_FULL = 169.95419847328245 / 2.0  # 84.9771 m por píxel de la litografía completa

# Paleta editorial «Art Galápagos · Archivo AGS 1927»
FONDO_MUSEO = (242, 236, 224)       # Papel algodón cálido de archivo (#F2ECE0)
FONDO_MAT_SUTIL = (233, 224, 206)   # Tono suave para recuadros de leyenda
TINTA_PRINCIPAL = (42, 36, 30)      # Sepia-carbón (#2A241E)
TINTA_SECUNDARIA = (96, 85, 73)     # Texto editorial (#605549)
TINTA_TERCIARIA = (128, 115, 99)    # Filetes finos / subtítulos menores
FILETE_OSCURO = (54, 46, 38)        # Doble filete litográfico
FILETE_CLARO = (176, 163, 143)      # Filete minimalista de estilo museo


def srgb_a_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_a_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def cargar_fuente(familia, tam):
    """Carga tipografías SIL OFL 1.1 instaladas en macOS (uso comercial permitido)."""
    rutas = {
        "serif": ("/System/Library/Fonts/Supplemental/PTSerif.ttc", 0),
        "serif_i": ("/System/Library/Fonts/Supplemental/PTSerif.ttc", 1),
        "serif_bi": ("/System/Library/Fonts/Supplemental/PTSerif.ttc", 2),
        "serif_b": ("/System/Library/Fonts/Supplemental/PTSerif.ttc", 3),
        "caption": ("/System/Library/Fonts/Supplemental/PTSerifCaption.ttc", 0),
        "caption_i": ("/System/Library/Fonts/Supplemental/PTSerifCaption.ttc", 1),
        "sans": ("/System/Library/Fonts/Supplemental/PTSans.ttc", 0),
        "sans_i": ("/System/Library/Fonts/Supplemental/PTSans.ttc", 1),
        "sans_b": ("/System/Library/Fonts/Supplemental/PTSans.ttc", 7),
        "sans_n": ("/System/Library/Fonts/Supplemental/PTSans.ttc", 3),
        "sans_nb": ("/System/Library/Fonts/Supplemental/PTSans.ttc", 2),
    }
    p, idx = rutas[familia]
    return ImageFont.truetype(p, int(max(6, round(tam))), index=idx)


def cargar_emblema(svg_path, alto_px, cache_dir):
    """Renderiza el SVG del emblema Art Galápagos con rsvg-convert (fondo transparente)."""
    out = Path(cache_dir) / f"emblema_{alto_px}.png"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["/opt/homebrew/bin/rsvg-convert", "-h", str(int(alto_px)), str(svg_path), "-o", str(out)],
            check=True, capture_output=True
        )
    im = Image.open(out).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    return im


def ancho_espaciado(draw, texto, font, tracking_px):
    if not texto:
        return 0.0
    total = 0.0
    for i, ch in enumerate(texto):
        bb = draw.textbbox((0, 0), ch, font=font)
        adv = draw.textlength(ch, font=font) if hasattr(draw, "textlength") else (bb[2] - bb[0])
        total += adv + (tracking_px if i < len(texto) - 1 else 0.0)
    return total


def dibujar_texto_espaciado(draw, x, y, texto, font, fill, tracking_px=0.0, align="left"):
    """Dibuja texto con espaciado entre letras fino (estilo lámina de la AGS)."""
    if tracking_px <= 0.1:
        if align == "center":
            w = draw.textlength(texto, font=font)
            x = x - w / 2.0
        elif align == "right":
            w = draw.textlength(texto, font=font)
            x = x - w
        draw.text((x, y), texto, font=font, fill=fill)
        return
    w = ancho_espaciado(draw, texto, font, tracking_px)
    if align == "center":
        cx = x - w / 2.0
    elif align == "right":
        cx = x - w
    else:
        cx = x
    for i, ch in enumerate(texto):
        draw.text((cx, y), ch, font=font, fill=fill)
        adv = draw.textlength(ch, font=font)
        cx += adv + tracking_px


def dibujar_texto_envuelto(draw, x, y, texto, font, fill, max_w, line_h, align="left"):
    palabras = texto.split()
    lineas = []
    actual = ""
    for p in palabras:
        cand = p if not actual else f"{actual} {p}"
        if draw.textlength(cand, font=font) <= max_w:
            actual = cand
        else:
            if actual:
                lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    for i, ln in enumerate(lineas):
        lx = x
        if align == "center":
            lx = x - draw.textlength(ln, font=font) / 2.0
        elif align == "right":
            lx = x - draw.textlength(ln, font=font)
        draw.text((lx, y + i * line_h), ln, font=font, fill=fill)
    return len(lineas)


def curva_tono(L, p_lo, p_mid, p_hi, o_lo, o_mid, o_hi):
    return np.where(
        L < p_mid,
        o_lo + (L - p_lo) * (o_mid - o_lo) / max(p_mid - p_lo, 1e-5),
        o_mid + (L - p_mid) * (o_hi - o_mid) / max(p_hi - p_mid, 1e-5),
    )


def aplicar_relieve_zona(carta_u8, z_gal, z_cont, pase_info, crop_full, op):
    """Compone en luz lineal un recorte exacto de AGS 1927 usando su pase de relieve Blender sub=1.

    `crop_full`: [x0, y0, x1, y1] en coordenadas de ags1927_full.jpg (8833x7751).
    `pase_info`: {"sol": ..., "cielo": ..., "caja_z": [zx0, zy0, zx1, zy1], "tipo": "gal"|"cont"}.
    """
    x0, y0, x1, y1 = [int(v) for v in crop_full]
    W, H = x1 - x0, y1 - y0
    zx0, zy0, zx1, zy1 = [int(v) for v in pase_info["caja_z"]]
    tipo = pase_info["tipo"]

    # Cargar pases lineales de 16 bits completos de la caja renderizada
    sol_full = np.asarray(Image.open(pase_info["sol"]), dtype=np.float32) / 65535.0
    cie_full = np.asarray(Image.open(pase_info["cielo"]), dtype=np.float32) / 65535.0

    # Extraer la sub-caja exacta dentro del render Blender (escala 0.5 respecto a ags1927_full.jpg)
    # Con redondeo subpíxel: trabajamos sobre un margen de 4 px en espacio z para evitar cortes en los bordes
    pad = 4
    rx0 = max(zx0, int(math.floor(x0 / 2.0)) - pad)
    ry0 = max(zy0, int(math.floor(y0 / 2.0)) - pad)
    rx1 = min(zx1, int(math.ceil(x1 / 2.0)) + pad)
    ry1 = min(zy1, int(math.ceil(y1 / 2.0)) + pad)

    sol_sub = sol_full[ry0 - zy0:ry1 - zy0, rx0 - zx0:rx1 - zx0]
    cie_sub = cie_full[ry0 - zy0:ry1 - zy0, rx0 - zx0:rx1 - zx0]
    z_src = z_gal if tipo == "gal" else z_cont
    z_sub = z_src[ry0:ry1, rx0:rx1].astype(np.float32)

    # Remuestrear los pases de luz y la máscara con bicúbico suave a los píxeles exactos del recorte
    # Coordenadas del recorte [x0, y0, x1, y1] dentro del sub-patch [rx0*2, ry0*2, rx1*2, ry1*2]
    box_en_sub = (x0 / 2.0 - rx0, y0 / 2.0 - ry0, x1 / 2.0 - rx0, y1 / 2.0 - ry0)

    def resample_exact(arr):
        im_f = Image.fromarray(arr.astype(np.float32), mode="F")
        return np.asarray(im_f.transform((W, H), Image.EXTENT, box_en_sub, resample=Image.BICUBIC), dtype=np.float32)

    sol = np.clip(resample_exact(sol_sub), 0.0, 1.0)
    cie = np.clip(resample_exact(cie_sub), 0.0, 1.0)
    z_px = np.maximum(0.0, resample_exact(z_sub))
    tierra = z_px > 1.5

    # Parámetros v2 validados (o ajustados por zona)
    cielo_peso = float(op.get("cielo_peso", 0.45))
    o_lo, o_mid, o_hi = [float(v) for v in op.get("tono", [0.24, 0.80, 1.06])]
    k_sombra_mar = float(op.get("sombra_mar", 0.42))
    k_luz = float(op.get("luz_calida", 0.28))
    tinte = np.array(op.get("tinte", [0.34, 0.19, 0.10]), dtype=np.float32)
    luz_color = np.array(op.get("luz_color", [1.00, 0.91, 0.74]), dtype=np.float32)

    # Referencia estable tomada sobre las tierras del propio pase o de la zona
    ref_sol = float(op.get("ref_sol", 0.0))
    ref_cie = float(op.get("ref_cie", 0.0))
    if ref_sol <= 1e-4:
        ref_sol = float(np.median(sol[tierra])) if np.any(tierra) else 0.5
    if ref_cie <= 1e-4:
        ref_cie = float(np.median(cie[tierra])) if np.any(tierra) else 0.5

    L = (1.0 - cielo_peso) * (sol / max(ref_sol, 1e-4)) + cielo_peso * (cie / max(ref_cie, 1e-4))

    # Tono sobre tierra (percentiles de la región para conservar todo el rango dinámico sin parches)
    if "pcts" in op:
        p5, p50, p95 = [float(v) for v in op["pcts"]]
    elif np.any(tierra):
        p5, p50, p95 = np.percentile(L[tierra], [3.5, 50.0, 96.5])
    else:
        p5, p50, p95 = 0.5, 1.0, 1.4
    T_tierra = curva_tono(L, p5, p50, p95, o_lo, o_mid, o_hi)

    # Mar: solo sombras arrojadas suaves desde volcanes y cordilleras
    mar_libre = ~ndi.binary_dilation(tierra, iterations=max(2, int(W * 0.025)))
    ref_mar = float(op.get("ref_mar", 0.0))
    if ref_mar <= 1e-4:
        ref_mar = float(np.median(L[mar_libre])) if np.any(mar_libre) else float(np.median(L))
    T_mar = np.clip(L / max(ref_mar, 1e-4), 0.0, 1.0)
    T_mar = 1.0 - (1.0 - T_mar) * k_sombra_mar

    # Fundido suave en la línea de costa (evita halos duros)
    w_tierra = np.clip(ndi.gaussian_filter(tierra.astype(np.float32), sigma=1.6) * 1.35, 0.0, 1.0)
    T = w_tierra * T_tierra + (1.0 - w_tierra) * T_mar

    # Composición física en luz lineal preservando intacta la litografía (cero binarización)
    recorte_u8 = carta_u8[y0:y1, x0:x1]
    carta_lin = srgb_a_lin(recorte_u8.astype(np.float32) / 255.0)
    sh = np.clip(T, 0.0, 1.0)[..., None]
    tinte_lin = srgb_a_lin(tinte)
    luz_lin = srgb_a_lin(luz_color)

    res = carta_lin * (tinte_lin + (1.0 - tinte_lin) * sh)
    exceso = np.clip((T - 1.0) * k_luz * 3.0, 0.0, 0.44)[..., None]
    res = res + (luz_lin - res) * exceso

    return np.clip(lin_a_srgb(res) * 255.0 + 0.5, 0, 255).astype(np.uint8)


def calcular_percentiles_globales(z_gal, z_cont, pase_info, op):
    """Calcula percentiles de luz consistentes en toda la zona para evitar saltos entre paneles."""
    zx0, zy0, zx1, zy1 = [int(v) for v in pase_info["caja_z"]]
    sol = np.asarray(Image.open(pase_info["sol"]), dtype=np.float32) / 65535.0
    cie = np.asarray(Image.open(pase_info["cielo"]), dtype=np.float32) / 65535.0
    z = z_gal if pase_info["tipo"] == "gal" else z_cont
    tierra = z[zy0:zy1, zx0:zx1] > 1.5
    cielo_peso = float(op.get("cielo_peso", 0.45))
    ref_sol = float(np.median(sol[tierra]))
    ref_cie = float(np.median(cie[tierra]))
    L = (1.0 - cielo_peso) * (sol / max(ref_sol, 1e-4)) + cielo_peso * (cie / max(ref_cie, 1e-4))
    p5, p50, p95 = np.percentile(L[tierra], [3.5, 50.0, 96.5])
    mar_libre = ~ndi.binary_dilation(tierra, iterations=20)
    ref_mar = float(np.median(L[mar_libre])) if np.any(mar_libre) else float(np.median(L))
    return {"ref_sol": ref_sol, "ref_cie": ref_cie, "pcts": [float(p5), float(p50), float(p95)], "ref_mar": ref_mar}


def dibujar_marco_doble(draw, box, dpi, color_ext=FILETE_OSCURO, color_int=TINTA_TERCIARIA, gap_mm=1.35):
    x0, y0, x1, y1 = box
    px_mm = dpi / 25.4
    w_ext = max(1, int(round(0.42 * px_mm)))
    w_int = max(1, int(round(0.18 * px_mm)))
    g = int(round(gap_mm * px_mm))
    draw.rectangle([x0 - g - w_ext, y0 - g - w_ext, x1 + g + w_ext, y1 + g + w_ext], outline=color_ext, width=w_ext)
    draw.rectangle([x0 - 1, y0 - 1, x1 + 1, y1 + 1], outline=color_int, width=w_int)


def dibujar_barra_escala(draw, cx, y, km_total, n_div, m_por_px_imp, dpi, font_lbl, color=TINTA_PRINCIPAL):
    """Dibuja una barra de escala gráfica de doble línea inspirada en la carta AGS 1927."""
    px_mm = dpi / 25.4
    largo_px = (km_total * 1000.0) / m_por_px_imp
    h_bar = max(3, int(round(1.15 * px_mm)))
    w_lin = max(1, int(round(0.18 * px_mm)))
    x0 = cx - largo_px / 2.0
    for i in range(n_div):
        sx0 = x0 + (i / n_div) * largo_px
        sx1 = x0 + ((i + 1) / n_div) * largo_px
        fill = color if i % 2 == 0 else FONDO_MUSEO
        draw.rectangle([sx0, y, sx1, y + h_bar], fill=fill, outline=color, width=w_lin)
    # Ticks y etiquetas
    for i in range(n_div + 1):
        val = int(round((i / n_div) * km_total))
        tx = x0 + (i / n_div) * largo_px
        etiq = f"{val} km" if i == n_div else str(val)
        w_t = draw.textlength(etiq, font=font_lbl)
        draw.text((tx - w_t / 2.0, y + h_bar + int(round(0.9 * px_mm))), etiq, font=font_lbl, fill=TINTA_SECUNDARIA)


def dibujar_pie_estandar(lienzo, draw, ox, oy, ancho, emb_svg, cache_dir, dpi, titulo_pie=None, escala_txt=None):
    """Dibuja el pie legal completo (uso comercial, SIL OFL, emblema Art Galápagos)."""
    px_mm = dpi / 25.4
    emb_h = max(24, int(round(8.5 * px_mm)))
    emb = cargar_emblema(emb_svg, emb_h, cache_dir)
    emb_y = oy + int(round(0.8 * px_mm))
    lienzo.paste(emb, (ox, emb_y), emb)
    tx = ox + emb.width + int(round(3.6 * px_mm))
    max_tw = ancho - emb.width - int(round(3.6 * px_mm))

    f_t = cargar_fuente("serif_b", 6.2 * dpi / 72.0)
    f_p = cargar_fuente("sans", 5.2 * dpi / 72.0)
    f_s = cargar_fuente("sans", 5.0 * dpi / 72.0)

    if titulo_pie:
        draw.text((tx, oy + int(round(0.4 * px_mm))), titulo_pie, font=f_t, fill=TINTA_PRINCIPAL)
        y_l1 = oy + int(round(3.5 * px_mm))
    else:
        y_l1 = oy + int(round(1.0 * px_mm))

    linea_atrib = (
        "Cartografía base: American Geographical Society of New York, N.A-17 (1927, dominio público EE. UU.) · "
        "Escaneo: University of Wisconsin–Milwaukee Libraries, AGSL · "
        "Relieve: Copernicus DEM GLO-30 (© DLR/Airbus, UE/ESA) · Tipografía: PT Serif / PT Sans (SIL OFL 1.1) · Art Galápagos"
    )
    n_ln = dibujar_texto_envuelto(draw, tx, y_l1, linea_atrib, f_p, TINTA_SECUNDARIA, max_tw, int(round(2.45 * px_mm)))
    if escala_txt:
        draw.text((tx, y_l1 + n_ln * int(round(2.45 * px_mm)) + int(round(0.35 * px_mm))), escala_txt, font=f_s, fill=TINTA_TERCIARIA)


def render_lamina_individual(carta_u8, z_gal, z_cont, pases, stats_pases, emb_svg, cache_dir, spec, dpi=300):
    """Compone una lámina individual en formato de la serie A con estilo 'doble' o 'museo'."""
    mm_w, mm_h = spec["mm"]
    lw, lh = int(round(mm_w / 25.4 * dpi)), int(round(mm_h / 25.4 * dpi))
    px_mm = dpi / 25.4

    lienzo = Image.new("RGB", (lw, lh), FONDO_MUSEO)
    draw = ImageDraw.Draw(lienzo)

    estilo = spec.get("estilo", "doble")
    if estilo == "doble":
        m_lado = spec.get("margen_lado_mm", 20.0) * px_mm
        m_top = spec.get("margen_top_mm", 26.0) * px_mm
        m_bot = spec.get("margen_bot_mm", 28.0) * px_mm
    else:
        m_lado = spec.get("margen_lado_mm", 28.0) * px_mm
        m_top = spec.get("margen_top_mm", 22.0) * px_mm
        m_bot = spec.get("margen_bot_mm", 42.0) * px_mm

    # Aplicar relieve de alta definición sobre el recorte exacto
    pase_key = spec["pase"]
    op_merged = dict(spec.get("opciones", {}))
    op_merged.update(stats_pases[pase_key])
    mapa_u8 = aplicar_relieve_zona(carta_u8, z_gal, z_cont, pases[pase_key], spec["crop_full"], op_merged)
    mapa_im = Image.fromarray(mapa_u8)

    avail_w = lw - 2 * m_lado
    avail_h = lh - m_top - m_bot
    mw, mh = mapa_im.size
    escala = min(avail_w / mw, avail_h / mh)
    nw, nh = int(round(mw * escala)), int(round(mh * escala))
    ox = int(round((lw - nw) / 2.0))
    oy = int(round(m_top + (avail_h - nh) / 2.0))

    # Redimensionamiento suave solo con Lanczos/Bicúbico (jamás nearest)
    mapa_fit = mapa_im.resize((nw, nh), Image.LANCZOS if escala < 1.0 else Image.BICUBIC)

    # Sombra delicada en estilo museo
    if estilo == "museo":
        sombra = Image.new("L", (lw, lh), 0)
        sd = int(round(1.6 * px_mm))
        ImageDraw.Draw(sombra).rectangle([ox + sd, oy + sd, ox + nw + sd, oy + nh + sd], fill=48)
        sombra = sombra.filter(ImageFilter.GaussianBlur(radius=int(round(3.2 * px_mm))))
        lienzo.paste(Image.new("RGB", (lw, lh), (132, 122, 108)), (0, 0), sombra)

    lienzo.paste(mapa_fit, (ox, oy))

    if estilo == "doble":
        dibujar_marco_doble(draw, [ox, oy, ox + nw, oy + nh], dpi)
        # Encabezado clásico centrado encima del mapa
        y_hdr = oy - int(round(13.5 * px_mm))
        f_kicker = cargar_fuente("sans", 6.0 * dpi / 72.0)
        f_tit = cargar_fuente("serif", spec.get("tit_pt", 14.5) * dpi / 72.0)
        f_sub = cargar_fuente("serif_i", 7.6 * dpi / 72.0)
        dibujar_texto_espaciado(draw, lw / 2.0, y_hdr - int(round(4.2 * px_mm)),
                                spec.get("kicker", "ARCHIPIÉLAGO DE GALÁPAGOS · CARTA AGS 1927"),
                                f_kicker, TINTA_TERCIARIA, tracking_px=1.6 * px_mm * 0.25, align="center")
        dibujar_texto_espaciado(draw, lw / 2.0, y_hdr, spec["titulo"].upper(),
                                f_tit, TINTA_PRINCIPAL, tracking_px=spec.get("tracking_mm", 0.95) * px_mm, align="center")
        if spec.get("subtitulo"):
            dibujar_texto_espaciado(draw, lw / 2.0, y_hdr + int(round(6.7 * px_mm)),
                                    spec["subtitulo"], f_sub, TINTA_SECUNDARIA, tracking_px=0.0, align="center")

        # Filete sutil + barra de escala real debajo del marco
        y_div = oy + nh + int(round(4.8 * px_mm))
        m_por_px_imp = M_POR_PX_FULL / escala
        f_esc = cargar_fuente("caption", 5.5 * dpi / 72.0)
        dibujar_barra_escala(draw, ox + nw - int(round(26.0 * px_mm)), y_div + int(round(1.6 * px_mm)),
                             spec["escala_km"], spec["escala_div"], m_por_px_imp, dpi, f_esc)

        # Pie legal alineado al borde izquierdo del mapa
        dibujar_pie_estandar(
            lienzo, draw, ox, y_div, nw - int(round(56.0 * px_mm)),
            emb_svg, cache_dir, dpi,
            titulo_pie=spec.get("pie_titulo"),
            escala_txt=f"Escala impresa aprox. 1:{int(round(m_por_px_imp * dpi / 0.0254)):,} · {spec['nota_tam']}"
        )
    else:
        # Estilo «margen de museo contemporáneo» (un filete susurro o ninguno, título debajo con aire)
        w_f = max(1, int(round(0.14 * px_mm)))
        draw.rectangle([ox - 1, oy - 1, ox + nw + 1, oy + nh + 1], outline=FILETE_CLARO, width=w_f)

        y_t = oy + nh + int(round(5.5 * px_mm))
        f_tit = cargar_fuente("serif", spec.get("tit_pt", 13.0) * dpi / 72.0)
        f_sub = cargar_fuente("serif_i", 7.4 * dpi / 72.0)
        dibujar_texto_espaciado(draw, lw / 2.0, y_t, spec["titulo"].upper(),
                                f_tit, TINTA_PRINCIPAL, tracking_px=1.05 * px_mm, align="center")
        if spec.get("subtitulo"):
            dibujar_texto_espaciado(draw, lw / 2.0, y_t + int(round(6.1 * px_mm)),
                                    spec["subtitulo"], f_sub, TINTA_SECUNDARIA, tracking_px=0.0, align="center")
        # Línea corta ornamental
        lw_div = int(round(16.0 * px_mm))
        y_ln = y_t + int(round(11.2 * px_mm))
        draw.line([(lw / 2.0 - lw_div, y_ln), (lw / 2.0 + lw_div, y_ln)], fill=FILETE_CLARO, width=max(1, int(round(0.22 * px_mm))))

        m_por_px_imp = M_POR_PX_FULL / escala
        f_esc = cargar_fuente("caption", 5.2 * dpi / 72.0)
        dibujar_barra_escala(draw, lw / 2.0, y_ln + int(round(2.6 * px_mm)),
                             spec["escala_km"], spec["escala_div"], m_por_px_imp, dpi, f_esc)

        # Pie discreto bien separado debajo de la barra de escala
        y_pie = lh - int(round(15.0 * px_mm))
        dibujar_pie_estandar(
            lienzo, draw, ox, y_pie, nw, emb_svg, cache_dir, dpi,
            titulo_pie=spec.get("pie_titulo"),
            escala_txt=f"Escala impresa aprox. 1:{int(round(m_por_px_imp * dpi / 0.0254)):,} · {spec['nota_tam']}"
        )

    ppp_real = dpi / escala
    info = {
        "id": spec["id"],
        "archivo": spec["archivo"],
        "formato_hoja": f"{spec['formato']} ({int(mm_w)}×{int(mm_h)} mm)",
        "crop_full": spec["crop_full"],
        "tam_escaneo_px": [mw, mh],
        "tam_impreso_mm": [round(nw / px_mm, 1), round(nh / px_mm, 1)],
        "escala_sobre_escaneo": round(escala, 4),
        "ppp_reales_escaneo": round(ppp_real, 1),
        "escala_mapa": f"1:{int(round((M_POR_PX_FULL / escala) * dpi / 0.0254)):,}",
        "estilo": estilo,
    }
    return lienzo, info, (ox, oy, nw, nh, escala)


def render_lamina_cuadriptico(carta_u8, z_gal, z_cont, pases, stats_pases, emb_svg, cache_dir, spec, dpi=300):
    """Compone la lámina de colección A2 horizontal (594x420 mm) con 4 paneles + barra hipsométrica real + índice sinóptico."""
    mm_w, mm_h = spec["mm"]  # 594 x 420 mm (A2 horizontal)
    lw, lh = int(round(mm_w / 25.4 * dpi)), int(round(mm_h / 25.4 * dpi))
    px_mm = dpi / 25.4

    lienzo = Image.new("RGB", (lw, lh), FONDO_MUSEO)
    draw = ImageDraw.Draw(lienzo)

    # Marco exterior general litográfico de museo
    m_ext = int(round(11.0 * px_mm))
    w_ext = max(1, int(round(0.45 * px_mm)))
    w_int = max(1, int(round(0.18 * px_mm)))
    g_ext = int(round(1.6 * px_mm))
    draw.rectangle([m_ext, m_ext, lw - m_ext, lh - m_ext], outline=FILETE_OSCURO, width=w_ext)
    draw.rectangle([m_ext + g_ext, m_ext + g_ext, lw - m_ext - g_ext, lh - m_ext - g_ext], outline=TINTA_TERCIARIA, width=w_int)

    # Área interior útil
    ix0 = m_ext + int(round(10.0 * px_mm))
    ix1 = lw - m_ext - int(round(10.0 * px_mm))
    iy0 = m_ext + int(round(9.0 * px_mm))
    iy1 = lh - m_ext - int(round(8.0 * px_mm))

    # Encabezado editorial de colección
    f_kicker = cargar_fuente("sans", 7.2 * dpi / 72.0)
    f_tit = cargar_fuente("serif", 22.5 * dpi / 72.0)
    f_sub = cargar_fuente("serif_i", 9.6 * dpi / 72.0)
    dibujar_texto_espaciado(draw, lw / 2.0, iy0,
                            "ART GALÁPAGOS  ·  COLECCIÓN ARCHIVO HISTÓRICO AGS 1927",
                            f_kicker, TINTA_TERCIARIA, tracking_px=0.55 * px_mm, align="center")
    dibujar_texto_espaciado(draw, lw / 2.0, iy0 + int(round(5.6 * px_mm)),
                            "GALÁPAGOS Y LOS ANDES DEL NORTE",
                            f_tit, TINTA_PRINCIPAL, tracking_px=1.65 * px_mm, align="center")
    dibujar_texto_espaciado(draw, lw / 2.0, iy0 + int(round(16.6 * px_mm)),
                            "Cuatro vistas de la litografía a color N.A-17 (American Geographical Society, 1927) con relieve moderno",
                            f_sub, TINTA_SECUNDARIA, tracking_px=0.0, align="center")

    # Regla ornamental bajo el encabezado
    y_rule = iy0 + int(round(24.0 * px_mm))
    draw.line([(ix0, y_rule), (ix1, y_rule)], fill=FILETE_CLARO, width=max(1, int(round(0.24 * px_mm))))

    # Layout principal: cuadrícula 2x2 a la izquierda + columna lateral de leyenda real (barra hipsométrica + índice sinóptico)
    y_grid_top = y_rule + int(round(8.5 * px_mm))
    y_pie_top = iy1 - int(round(15.0 * px_mm))
    grid_h = y_pie_top - y_grid_top - int(round(4.0 * px_mm))

    col_leg_w = int(round(92.0 * px_mm))
    gap_leg = int(round(12.0 * px_mm))
    grid_w = (ix1 - ix0) - col_leg_w - gap_leg
    gap_x = int(round(10.0 * px_mm))
    gap_y = int(round(15.5 * px_mm))  # espacio para título + subtítulo de cada panel

    cell_w = (grid_w - gap_x) // 2
    cell_h = (grid_h - gap_y) // 2
    cap_h = int(round(10.0 * px_mm))
    panel_max_h = cell_h - cap_h

    f_p_num = cargar_fuente("serif_b", 8.6 * dpi / 72.0)
    f_p_tit = cargar_fuente("serif", 8.2 * dpi / 72.0)
    f_p_sub = cargar_fuente("serif_i", 6.4 * dpi / 72.0)

    paneles_info = []
    posiciones_paneles = []
    for idx, ps in enumerate(spec["paneles"]):
        r = idx // 2
        c = idx % 2
        cx0 = ix0 + c * (cell_w + gap_x)
        cy0 = y_grid_top + r * (cell_h + gap_y)

        pase_key = ps["pase"]
        op_merged = dict(ps.get("opciones", {}))
        op_merged.update(stats_pases[pase_key])
        mapa_u8 = aplicar_relieve_zona(carta_u8, z_gal, z_cont, pases[pase_key], ps["crop_full"], op_merged)
        mapa_im = Image.fromarray(mapa_u8)

        mw, mh = mapa_im.size
        esc = min(cell_w / mw, panel_max_h / mh)
        nw, nh = int(round(mw * esc)), int(round(mh * esc))
        px = cx0 + (cell_w - nw) // 2
        py = cy0 + (panel_max_h - nh) // 2

        fit = mapa_im.resize((nw, nh), Image.LANCZOS if esc < 1.0 else Image.BICUBIC)
        lienzo.paste(fit, (px, py))
        dibujar_marco_doble(draw, [px, py, px + nw, py + nh], dpi, gap_mm=0.9)

        # Pie del panel centrado
        ty = py + nh + int(round(3.0 * px_mm))
        linea1 = f"{ps['numeral']}  {ps['titulo'].upper()}"
        dibujar_texto_espaciado(draw, px + nw / 2.0, ty, linea1, f_p_tit, TINTA_PRINCIPAL,
                                tracking_px=0.35 * px_mm, align="center")
        ppp_real = dpi / esc
        m_px_imp = M_POR_PX_FULL / esc
        sub_txt = f"{ps['subtitulo']}  ·  ~1:{int(round(m_px_imp * dpi / 0.0254)):,}"
        dibujar_texto_espaciado(draw, px + nw / 2.0, ty + int(round(4.1 * px_mm)), sub_txt, f_p_sub,
                                TINTA_SECUNDARIA, tracking_px=0.0, align="center")

        paneles_info.append({
            "panel": ps["numeral"],
            "titulo": ps["titulo"],
            "crop_full": ps["crop_full"],
            "tam_escaneo_px": [mw, mh],
            "tam_impreso_mm": [round(nw / px_mm, 1), round(nh / px_mm, 1)],
            "ppp_reales_escaneo": round(ppp_real, 1),
        })
        posiciones_paneles.append((px, py, nw, nh, esc))

    # --- Columna lateral derecha: leyenda auténtica de la litografía AGS 1927 ---
    lx0 = ix0 + grid_w + gap_leg
    lcx = lx0 + col_leg_w // 2
    # Línea divisoria vertical fina
    draw.line([(lx0 - gap_leg // 2, y_grid_top), (lx0 - gap_leg // 2, y_pie_top - int(round(5.0 * px_mm)))],
              fill=FILETE_CLARO, width=max(1, int(round(0.20 * px_mm))))

    f_l_tit = cargar_fuente("serif", 7.8 * dpi / 72.0)
    f_l_txt = cargar_fuente("caption", 5.8 * dpi / 72.0)
    f_l_it = cargar_fuente("serif_i", 6.0 * dpi / 72.0)

    # 1. Barra de tintas hipsométricas real recortada de AGS 1927 (sin binarizar, color intacto)
    dibujar_texto_espaciado(draw, lcx, y_grid_top, "TINTAS HIPSOMÉTRICAS", f_l_tit, TINTA_PRINCIPAL,
                            tracking_px=0.35 * px_mm, align="center")
    dibujar_texto_espaciado(draw, lcx, y_grid_top + int(round(4.1 * px_mm)), "Escala original N.A-17 (1927)",
                            f_l_it, TINTA_SECUNDARIA, tracking_px=0.0, align="center")

    bx0, by0, bx1, by1 = spec["barra_crop"]
    barra_im = Image.fromarray(carta_u8[by0:by1, bx0:bx1])
    target_bh = int(round(132.0 * px_mm))
    b_esc = target_bh / barra_im.height
    bw_t = int(round(barra_im.width * b_esc))
    if bw_t > col_leg_w - int(round(8.0 * px_mm)):
        b_esc = (col_leg_w - int(round(8.0 * px_mm))) / barra_im.width
        bw_t = int(round(barra_im.width * b_esc))
        target_bh = int(round(barra_im.height * b_esc))
    barra_fit = barra_im.resize((bw_t, target_bh), Image.LANCZOS if b_esc < 1.0 else Image.BICUBIC)
    bpx = lcx - bw_t // 2
    bpy = y_grid_top + int(round(10.5 * px_mm))
    lienzo.paste(barra_fit, (bpx, bpy))
    draw.rectangle([bpx - 1, bpy - 1, bpx + bw_t + 1, bpy + target_bh + 1], outline=FILETE_CLARO, width=max(1, int(round(0.20 * px_mm))))

    # Nota de las tintas
    y_bn = bpy + target_bh + int(round(3.0 * px_mm))
    dibujar_texto_envuelto(
        draw, lcx, y_bn,
        "Altitud en metros y pies; batimetría en brazas (fathoms). Sombreado de relieve moderno calculado con Copernicus DEM GLO-30.",
        f_l_txt, TINTA_SECUNDARIA, col_leg_w - int(round(12.0 * px_mm)), int(round(2.7 * px_mm)), align="center"
    )

    # 2. Índice sinóptico real recortado de AGS 1927
    y_syn_tit = y_bn + int(round(21.0 * px_mm))
    draw.line([(lx0 + int(round(12.0 * px_mm)), y_syn_tit - int(round(6.5 * px_mm))),
               (lx0 + col_leg_w - int(round(12.0 * px_mm)), y_syn_tit - int(round(6.5 * px_mm)))],
              fill=FILETE_CLARO, width=max(1, int(round(0.18 * px_mm))))
    dibujar_texto_espaciado(draw, lcx, y_syn_tit, "ÍNDICE SINÓPTICO", f_l_tit, TINTA_PRINCIPAL,
                            tracking_px=0.35 * px_mm, align="center")
    sx0, sy0, sx1, sy1 = spec["indice_crop"]
    syn_im = Image.fromarray(carta_u8[sy0:sy1, sx0:sx1])
    target_sw = col_leg_w - int(round(8.0 * px_mm))
    s_esc = target_sw / syn_im.width
    target_sh = int(round(syn_im.height * s_esc))
    syn_fit = syn_im.resize((target_sw, target_sh), Image.LANCZOS if s_esc < 1.0 else Image.BICUBIC)
    spx = lcx - target_sw // 2
    spy = y_syn_tit + int(round(5.8 * px_mm))
    lienzo.paste(syn_fit, (spx, spy))
    draw.rectangle([spx - 1, spy - 1, spx + target_sw + 1, spy + target_sh + 1], outline=FILETE_CLARO, width=max(1, int(round(0.20 * px_mm))))

    # 3. Nota breve sobre escala / luz solar
    y_nota = spy + target_sh + int(round(4.0 * px_mm))
    dibujar_texto_envuelto(
        draw, lcx, y_nota,
        "Luz rasante del noroeste (310° · 14,5° de elevación) sobre malla de 170 m/píxel en Blender Cycles. "
        "Exageración vertical: 9× en islas volcánicas, 2,9× en Andes.",
        f_l_txt, TINTA_SECUNDARIA, col_leg_w - int(round(12.0 * px_mm)), int(round(2.7 * px_mm)), align="center"
    )

    # 4. Pie general de la colección
    draw.line([(ix0, y_pie_top - int(round(2.5 * px_mm))), (ix1, y_pie_top - int(round(2.5 * px_mm)))],
              fill=FILETE_CLARO, width=max(1, int(round(0.22 * px_mm))))
    dibujar_pie_estandar(
        lienzo, draw, ix0, y_pie_top, ix1 - ix0, emb_svg, cache_dir, dpi,
        titulo_pie="RIO MIRA – ISLAS GALÁPAGOS · CUADRÍPTICO DE COLECCIÓN (A2 HORIZONTAL, 594 × 420 mm)",
        escala_txt="Edición de vista previa · Tintas originales conservadas sin binarización"
    )

    info = {
        "id": spec["id"],
        "archivo": spec["archivo"],
        "formato_hoja": f"A2 horizontal ({int(mm_w)}×{int(mm_h)} mm)",
        "paneles": paneles_info,
        "ppp_reales_min": min(p["ppp_reales_escaneo"] for p in paneles_info),
        "ppp_reales_max": max(p["ppp_reales_escaneo"] for p in paneles_info),
    }
    return lienzo, info, (px, py, nw, nh, bpx, bpy, bw_t, target_bh)


def guardar_vista(im, path, max_lado=2000):
    v = im.copy()
    v.thumbnail((max_lado, max_lado), Image.LANCZOS)
    v.save(path, optimize=True)
    return v.size


def main():
    cfg = json.loads(Path(sys.argv[1]).read_text())
    cfg = _expandir(cfg)
    out_dir = Path(cfg["salida_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(cfg["cache_dir"])
    cache_dir.mkdir(parents=True, exist_ok=True)

    carta_u8 = np.asarray(Image.open(cfg["carta"]).convert("RGB"), dtype=np.uint8)
    z_gal = np.load(cfg["z_gal"])
    z_cont = np.load(cfg["z_cont"])
    pases = cfg["pases"]
    dpi = int(cfg.get("dpi", 300))

    # Calcular percentiles estables por pase para coherencia tonal en toda la colección
    stats_pases = {}
    for pk, pi in pases.items():
        stats_pases[pk] = calcular_percentiles_globales(z_gal, z_cont, pi, pi.get("opciones_base", {}))
        print(f"Pase '{pk}' stats:", stats_pases[pk])

    resultados = []
    # Guardar recortes 100 % reales sobre láminas seleccionadas
    recortes_solicitados = cfg.get("recortes_por_id", {})

    for spec in cfg["laminas"]:
        print(f"\nComponiendo {spec['id']} ({spec['archivo']})...")
        if spec["tipo"] == "cuadriptico":
            lamina, info, geom = render_lamina_cuadriptico(
                carta_u8, z_gal, z_cont, pases, stats_pases, cfg["emblema_svg"], cache_dir, spec, dpi=dpi
            )
            tam_v = guardar_vista(lamina, out_dir / spec["archivo"], max_lado=2000)
            info["vista_px"] = list(tam_v)
            print(f"  Guardado: {spec['archivo']} vista={tam_v} ppp_paneles={info['ppp_reales_min']}..{info['ppp_reales_max']}")
        else:
            lamina, info, geom = render_lamina_individual(
                carta_u8, z_gal, z_cont, pases, stats_pases, cfg["emblema_svg"], cache_dir, spec, dpi=dpi
            )
            tam_v = guardar_vista(lamina, out_dir / spec["archivo"], max_lado=2000)
            info["vista_px"] = list(tam_v)
            print(f"  Guardado: {spec['archivo']} vista={tam_v} impreso={info['tam_impreso_mm']} mm ppp_reales={info['ppp_reales_escaneo']}")

        # Recortes al 100 % real (1500x1000 px) en zonas críticas
        if spec["id"] in recortes_solicitados:
            for rec in recortes_solicitados[spec["id"]]:
                if rec.get("modo") == "abs_norm":
                    rx = int(round(rec["nx"] * lamina.width)) - 750
                    ry = int(round(rec["ny"] * lamina.height)) - 500
                else:
                    ox, oy, nw, nh, esc = geom
                    fx, fy = rec["full_xy"]
                    x0, y0 = spec["crop_full"][:2]
                    rx = int(round(ox + (fx - x0) * esc)) - 750
                    ry = int(round(oy + (fy - y0) * esc)) - 500
                rx = max(0, min(lamina.width - 1500, rx))
                ry = max(0, min(lamina.height - 1000, ry))
                crop = lamina.crop((rx, ry, rx + 1500, ry + 1000))
                cp = out_dir / rec["archivo"]
                crop.save(cp, optimize=True)
                print(f"  Recorte 100% guardado: {rec['archivo']} (pos {rx},{ry} en {lamina.size})")

        # Liberar memoria antes de la siguiente lámina grande
        del lamina
        resultados.append(info)

    reporte_p = out_dir.parent / "metricas_composiciones.json"
    reporte_p.write_text(json.dumps(resultados, indent=2, ensure_ascii=False))
    print(f"\nMétricas guardadas en {reporte_p}")


if __name__ == "__main__":
    main()
