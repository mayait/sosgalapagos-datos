# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).
"""Compone la litografía a color AGS 1927 con los pases de luz de Blender y añade el pie de Art Galápagos.

La tinta del escaneo original NUNCA se binariza ni se deforma: se trabaja en luz lineal (sRGB <-> linear),
el sombreado se remuestrea suavemente (bicúbico) al tamaño completo del escaneo (8833x7751 px) y se
multiplica por los colores litográficos originales con una sombra sepia cálida, conservando planos la
cartela, la leyenda, la barra hipsométrica y el marco exterior.

Genera:
  - Vista de lámina entera a 2000 px de lado largo (avances/01-...png).
  - Tres recortes de 1500x1000 px al 100 % del tamaño de impresión propuesto (A1 horizontal, 841x594 mm, 300 ppp).
"""
import json
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None


def srgb_a_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_a_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def cargar_emblema(svg_path, alto_px):
    """Convierte el SVG del emblema de Art Galápagos a PNG transparente (usando rsvg-convert o qlmanage)."""
    tmp = Path("/tmp/emblema_art_galapagos_tmp.png")
    try:
        subprocess.run(
            ["rsvg-convert", "-h", str(alto_px), str(svg_path), "-o", str(tmp)],
            check=True, capture_output=True
        )
        return Image.open(tmp).convert("RGBA")
    except Exception:
        pass
    try:
        subprocess.run(
            ["qlmanage", "-t", "-s", str(max(alto_px * 3, 256)), "-o", "/tmp", str(svg_path)],
            check=True, capture_output=True
        )
        qpng = Path("/tmp") / (Path(svg_path).name + ".png")
        if qpng.exists():
            im = Image.open(qpng).convert("RGBA")
            # recortar blanco si hace falta
            arr = np.asarray(im).copy()
            es_blanco = (arr[..., 0] > 245) & (arr[..., 1] > 245) & (arr[..., 2] > 245)
            arr[es_blanco, 3] = 0
            im = Image.fromarray(arr)
            bbox = im.getbbox()
            if bbox:
                im = im.crop(bbox)
            w = max(1, int(im.width * alto_px / im.height))
            return im.resize((w, alto_px), Image.LANCZOS)
    except Exception:
        pass
    return None


def cargar_fuente(tam, serif=False):
    candidatas = (
        [
            "/System/Library/Fonts/Supplemental/Georgia.ttf",
            "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
            "/System/Library/Fonts/Palatino.ttc",
        ] if serif else [
            "/System/Library/Fonts/Supplemental/Avenir.ttc",
            "/System/Library/Fonts/Helvetica.ttc",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    )
    for p in candidatas:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, tam)
            except Exception:
                pass
    return ImageFont.load_default(size=tam)


def curva_tono(L, p_lo, p_mid, p_hi, o_lo, o_mid, o_hi):
    lo = np.where(L < p_mid, o_lo + (L - p_lo) * (o_mid - o_lo) / max(p_mid - p_lo, 1e-5),
                  o_mid + (L - p_mid) * (o_hi - o_mid) / max(p_hi - p_mid, 1e-5))
    return lo


def aplicar_relieve(carta_u8, sol_p, cielo_p, z_gal, z_cont, reg, op):
    """Fundido en luz lineal manteniendo la litografía original intacta (cero binarización)."""
    H, W = carta_u8.shape[:2]
    # Cargar pases lineales de 16 bits y normalizar a 0..1
    sol = np.asarray(Image.open(sol_p), dtype=np.float32) / 65535.0
    cie = np.asarray(Image.open(cielo_p), dtype=np.float32) / 65535.0

    # Asegurar mismo tamaño que la carta mediante bicúbico suave (solo en la luz, jamás en la tinta)
    if sol.shape != (H, W):
        sol = np.asarray(Image.fromarray(sol, mode="F").resize((W, H), Image.BICUBIC), dtype=np.float32)
        cie = np.asarray(Image.fromarray(cie, mode="F").resize((W, H), Image.BICUBIC), dtype=np.float32)

    # Máscaras de tierra a resolución de trabajo
    def redim_mask(z):
        if z.shape != (H, W):
            zm = np.asarray(Image.fromarray(z.astype(np.float32), mode="F").resize((W, H), Image.BILINEAR), dtype=np.float32)
        else:
            zm = z
        return zm

    zg = redim_mask(z_gal)
    zc = redim_mask(z_cont)
    t_gal = zg > 1.5
    t_cont = zc > 1.5

    # Combinar sol + cielo con normalización independiente para que Galápagos y Andes tengan contraste equilibrado
    cielo_peso = float(op.get("cielo_peso", 0.42))
    o_lo, o_mid, o_hi = [float(v) for v in op.get("tono", "0.24,0.74,1.07").split(",")]
    k_sombra_mar = float(op.get("sombra_mar", 0.55))
    k_luz = float(op.get("luz_calida", 0.65))
    tinte = np.array([float(v) for v in op.get("tinte", "0.38,0.22,0.12").split(",")], dtype=np.float32)
    luz_color = np.array([float(v) for v in op.get("luz_color", "1.00,0.94,0.80").split(",")], dtype=np.float32)

    # Luz combinada global
    tierra_todas = t_gal | t_cont
    med_sol_all = float(np.median(sol[tierra_todas])) if np.any(tierra_todas) else 0.5
    med_cie_all = float(np.median(cie[tierra_todas])) if np.any(tierra_todas) else 0.5
    L = (1.0 - cielo_peso) * (sol / max(med_sol_all, 1e-4)) + cielo_peso * (cie / max(med_cie_all, 1e-4))

    # Tono por región (percentiles independientes para no aplastar las islas frente a los Andes)
    T_tierra = np.ones((H, W), dtype=np.float32)
    for mask in (t_gal, t_cont):
        if np.any(mask):
            p5, p50, p95 = np.percentile(L[mask], [4, 50, 96])
            T_tierra[mask] = curva_tono(L[mask], p5, p50, p95, o_lo, o_mid, o_hi)

    # Mar y plano: solo sombras arrojadas largas y suaves
    mar_libre = ~ndi.binary_dilation(tierra_todas, iterations=max(1, int(W * 0.025)))
    ref_mar = float(np.median(L[mar_libre])) if np.any(mar_libre) else float(np.median(L))
    T_mar = np.clip(L / max(ref_mar, 1e-4), 0.0, 1.0)
    T_mar = 1.0 - (1.0 - T_mar) * k_sombra_mar

    # Transición suave en la costa (evita halos duros)
    w_tierra = np.clip(ndi.gaussian_filter(tierra_todas.astype(np.float32), sigma=max(0.8, W * 0.00018)) * 1.4, 0.0, 1.0)
    T = w_tierra * T_tierra + (1.0 - w_tierra) * T_mar

    # Restringir estrictamente el sombreado al interior de los dos marcos de mapa (ni cartela ni leyenda ni borde blanco)
    gx0, gy0, gx1, gy1 = reg["gal_bbox"]
    mx0, my0, mx1, my1 = reg["main_bbox"]
    ox0, oy0, ox1, oy1 = reg["gal_outer"]
    en_gal = np.zeros((H, W), dtype=bool)
    en_gal[gy0:gy1, gx0:gx1] = True
    en_main = np.zeros((H, W), dtype=bool)
    en_main[my0:my1, mx0:mx1] = True
    en_main[oy0:oy1, ox0:ox1] = False
    en_mapa = en_gal | en_main
    # Fundido muy breve hacia el borde del marco para no dejar costura
    T = np.where(en_mapa, T, 1.0)

    # Enmarcar también en la luz cálida de laderas iluminadas
    carta_lin = srgb_a_lin(carta_u8.astype(np.float32) / 255.0)
    sh = np.clip(T, 0.0, 1.0)[..., None]
    tinte_lin = srgb_a_lin(tinte)
    luz_lin = srgb_a_lin(luz_color)

    # Multiplicación por sombra sepia cálida
    res = carta_lin * (tinte_lin + (1.0 - tinte_lin) * sh)
    # Brillo cálido suave en las caras al sol (como Yellowstone 1878)
    exceso = np.clip((T - 1.0) * k_luz * 3.0, 0.0, 0.48)[..., None]
    res = res + (luz_lin - res) * exceso

    # Fuera de los dos marcos de mapa devolver los píxeles exactos originales
    out_srgb = lin_a_srgb(res)
    out_u8 = np.clip(out_srgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    out_u8[~en_mapa] = carta_u8[~en_mapa]
    return out_u8


def montar_lamina_a1(mapa_u8, emblema_svg, pie_texto, dpi=300):
    """Monta la hoja entera en A1 horizontal (841x594 mm, 9933x7016 px a 300 ppp) con emblema y pie."""
    mm_w, mm_h = 841.0, 594.0
    lw = int(round(mm_w / 25.4 * dpi))
    lh = int(round(mm_h / 25.4 * dpi))
    # Fondo papel museo suave ligeramente más claro que el margen de la hoja
    fondo = (242, 238, 229)
    lienzo = Image.new("RGB", (lw, lh), fondo)

    # Reservar margen superior e inferior (pie con emblema y atribución)
    m_top = int(round(18.0 / 25.4 * dpi))
    m_side = int(round(24.0 / 25.4 * dpi))
    m_bot = int(round(32.0 / 25.4 * dpi))
    avail_w = lw - 2 * m_side
    avail_h = lh - m_top - m_bot

    mh, mw = mapa_u8.shape[:2]
    escala = min(avail_w / mw, avail_h / mh)
    nw, nh = int(round(mw * escala)), int(round(mh * escala))
    ox = (lw - nw) // 2
    oy = m_top + (avail_h - nh) // 2

    # Sombra muy suave debajo de la hoja antigua (para mostrarla como objeto)
    sombra = Image.new("L", (lw, lh), 0)
    dx, dy = int(round(2.5 / 25.4 * dpi)), int(round(3.0 / 25.4 * dpi))
    ImageDraw.Draw(sombra).rectangle([ox + dx, oy + dy, ox + nw + dx, oy + nh + dy], fill=85)
    sombra = sombra.filter(ImageFilter.GaussianBlur(radius=int(round(4.5 / 25.4 * dpi))))
    sombra_rgb = Image.new("RGB", (lw, lh), (138, 130, 118))
    lienzo.paste(sombra_rgb, (0, 0), sombra)

    mapa_im = Image.fromarray(mapa_u8)
    # Solo bicúbico suave si cambia de tamaño (en A1 horizontal escala ~0.73x, Lanczos conserva tinta nítida)
    if (nw, nh) != (mw, mh):
        mapa_im = mapa_im.resize((nw, nh), Image.LANCZOS if escala < 1 else Image.BICUBIC)
    lienzo.paste(mapa_im, (ox, oy))

    # Pie: emblema a la izquierda + línea de crédito centrada/alineada a la derecha
    pie_y = oy + nh + int(round(6.0 / 25.4 * dpi))
    emb_h = int(round(13.0 / 25.4 * dpi))
    emb = cargar_emblema(emblema_svg, emb_h)
    dr = ImageDraw.Draw(lienzo)
    if emb is not None:
        lienzo.paste(emb, (ox, pie_y), emb)
        text_x = ox + emb.width + int(round(5.0 / 25.4 * dpi))
    else:
        text_x = ox

    # Texto de pie >= 6 pt (a 300 ppp, 1 pt = 300/72 = 4.167 px)
    f_tit = cargar_fuente(int(round(8.5 * dpi / 72.0)), serif=True)
    f_pie = cargar_fuente(int(round(6.5 * dpi / 72.0)), serif=False)
    dr.text((text_x, pie_y + int(round(1.0 / 25.4 * dpi))),
            "RIO MIRA – ISLAS GALÁPAGOS · AMERICAN GEOGRAPHICAL SOCIETY, 1927",
            fill=(52, 46, 40), font=f_tit)
    dr.text((text_x, pie_y + int(round(6.2 / 25.4 * dpi))),
            pie_texto, fill=(92, 84, 75), font=f_pie)

    return lienzo, (ox, oy, nw, nh, escala)


def main():
    cfg_path = Path(sys.argv[1])
    cfg = json.loads(cfg_path.read_text())

    carta_im = Image.open(cfg["carta"]).convert("RGB")
    carta_u8 = np.asarray(carta_im, dtype=np.uint8)
    reg = json.loads(Path(cfg["registro"]).read_text())
    z_gal = np.load(cfg["z_gal"])
    z_cont = np.load(cfg["z_cont"])

    out_dir = Path(cfg["salida_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    nombre_vista = cfg["nombre_vista"]

    comp = aplicar_relieve(
        carta_u8, cfg["sol"], cfg["cielo"], z_gal, z_cont, reg, cfg.get("opciones", {})
    )

    pie_texto = (
        "Fuente cartográfica: American Geographical Society of New York, N.A-17 (1927, dominio público EE. UU.) · "
        "Escaneo: University of Wisconsin–Milwaukee Libraries, AGSL · "
        "Relieve: Copernicus DEM GLO-30 (© DLR/Airbus, UE/ESA) · Art Galápagos"
    )
    # Montar a tamaño A1 (150 ppp para generar vistas/recortes rápidos o 300 ppp para recortes reales al 100 %)
    dpi_recorte = int(cfg.get("dpi_recorte", 300))
    lamina, info_geom = montar_lamina_a1(comp, cfg["emblema_svg"], pie_texto, dpi=dpi_recorte)
    ox, oy, nw, nh, escala = info_geom
    print(f"Lámina A1 {lamina.size} a {dpi_recorte} ppp (escala carta={escala:.4f}, ppp reales escaneo={dpi_recorte / escala:.0f})")

    # Guardar vista completa de 2000 px
    vista = lamina.copy()
    vista.thumbnail((2000, 2000), Image.LANCZOS)
    vista_path = out_dir / nombre_vista
    vista.save(vista_path, optimize=True)
    print(f"Vista guardada: {vista_path} ({vista.size})")

    # Guardar recortes al 100 % (1500x1000 px) si se piden
    if cfg.get("recortes", False):
        suf = cfg.get("sufijo_recortes", "")
        # Coordenadas sobre la carta original 8833x7751, traducidas a la lámina A1 a 300 ppp
        definiciones = [
            (f"recorte-100-tinta-y-relieve-isabela{suf}.png", 1050, 3050),  # Fernandina, Isabela, Santiago, curvas y cotas
            (f"recorte-100-relieve-andes-esmeraldas{suf}.png", 6300, 4100), # Costa y Andes de Esmeraldas / Imbabura / Carchi
            (f"recorte-100-texto-pequeno-leyenda{suf}.png", 3550, 5850),    # Copyright, escalas, índice y texto fino
        ]
        for fname, cx_full, cy_full in definiciones:
            px = int(round(ox + cx_full * escala))
            py = int(round(oy + cy_full * escala))
            px = max(0, min(lamina.width - 1500, px))
            py = max(0, min(lamina.height - 1000, py))
            crop = lamina.crop((px, py, px + 1500, py + 1000))
            cp = out_dir / fname
            crop.save(cp, optimize=True)
            print(f"Recorte 100% guardado: {cp} (origen {cx_full},{cy_full})")


if __name__ == "__main__":
    main()
