# Art Galápagos · Archipiélago con fondo marino (AGS 1927 N.A-17)
# Autoría: SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya · Apache 2.0
"""Compone las vistas de la familia «relieve sobre carta antigua» al estilo Muir Way
(Hawaiian Islands 1971 Shaded Relief Map):
  - Tierra: tintas cálidas litográficas (originales en `color` o reconstruidas desde la leyenda
    de 1927 en `uncolored`) + relieve solar del noroeste (sombras sepia cálidas).
  - Mar: azules batimétricos por profundidad (GMRT + GEBCO 2026) + relieve submarino esculpido,
    conservando intactos todos los rótulos, sondas, isobatas y grises de borde del escaneo.
  - Transición costa tierra-mar suave (sin escalón ni halo duro).
  - Márgenes, cartela, escalas y leyenda originales quedan planos e intactos.
  - Banda de presentación externa discreta con el emblema de Art Galápagos y la atribución.

Uso:
  python -I 03_componer.py <id> <estilo> <salida.png> [lado_hoja=1860] [recorte_x0,y0,x1,y1]
  estilos:
    - muirway   (recomendado en `uncolored`: azules batimétricos profundos + tierra cálida)
    - litografia (en `color`: preserva la litografía original con realce batimétrico sutil)
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter

Image.MAX_IMAGE_PIXELS = None
BASE = Path(__file__).resolve().parent
TRABAJO = BASE / "trabajo"
EMBLEMA_SVG = Path("/Users/julian/.orca/bots/sosgalapagos/entregas/carta-galapagos/emblema-art-galapagos.svg")
FUENTES_DIR = Path("/Users/julian/orca/workspaces/sosgalapagos-datos/volute/geodatos/descargas/arte/fuentes")


def lerp_palette(vals: np.ndarray, stops: list[tuple[float, tuple[float, float, float]]]) -> np.ndarray:
    """Interpolación lineal por tramos sobre una paleta RGB [0..1]."""
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    cs = np.array([s[1] for s in stops], dtype=np.float32)
    v = np.clip(vals, xs[0], xs[-1])
    out = np.empty((*v.shape, 3), dtype=np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(v, xs, cs[:, ch])
    return out


def render_emblema(target_h: int) -> Image.Image | None:
    """Rasteriza el emblema SVG de Art Galápagos usando rsvg-convert o cairosvg si está disponible."""
    cache = TRABAJO / f"emblema_{target_h}.png"
    if cache.exists():
        return Image.open(cache).convert("RGBA")
    if not EMBLEMA_SVG.exists():
        return None
    for cmd in [
        ["rsvg-convert", "-h", str(target_h), str(EMBLEMA_SVG), "-o", str(cache)],
        ["inkscape", str(EMBLEMA_SVG), "--export-height", str(target_h), "--export-filename", str(cache)],
    ]:
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if cache.exists():
                return Image.open(cache).convert("RGBA")
        except Exception:
            pass
    try:
        import cairosvg
        cairosvg.svg2png(url=str(EMBLEMA_SVG), write_to=str(cache), output_height=target_h)
        if cache.exists():
            return Image.open(cache).convert("RGBA")
    except Exception:
        pass
    return None


def cargar_fuente(nombre: str, tam: int) -> ImageFont.FreeTypeFont:
    for p in [FUENTES_DIR / nombre]:
        if p.exists():
            return ImageFont.truetype(str(p), tam)
    return ImageFont.load_default(size=tam)


def calcular_sombra(luz_pref: Path, tierra: np.ndarray, mar: np.ndarray, mask_all: np.ndarray,
                    cielo_peso: float = 0.42,
                    tono_tierra=(0.24, 0.72, 1.05),
                    tono_mar=(0.28, 0.74, 1.04)) -> np.ndarray:
    """Combina pases lineales sol + cielo de Blender en un factor de sombreado suave."""
    sol = np.asarray(Image.open(str(luz_pref) + "_sol.png"), np.float32)
    cie = np.asarray(Image.open(str(luz_pref) + "_cielo.png"), np.float32)
    # Normalizar cada pase por la mediana sobre los paneles válidos
    s_med = max(float(np.median(sol[mask_all])), 1.0)
    c_med = max(float(np.median(cie[mask_all])), 1.0)
    L = (1.0 - cielo_peso) * (sol / s_med) + cielo_peso * (cie / c_med)

    def remap(vals, ref_mask, out_p):
        p5, p50, p95 = np.percentile(vals[ref_mask], [4, 50, 96])
        p50 = max(p50, p5 + 1e-4)
        p95 = max(p95, p50 + 1e-4)
        o5, o50, o95 = out_p
        return np.where(
            vals < p50,
            o5 + (vals - p5) * (o50 - o5) / (p50 - p5),
            o50 + (vals - p50) * (o95 - o50) / (p95 - p50),
        )

    T_land = remap(L, tierra & mask_all, tono_tierra)
    T_sea = remap(L, mar & mask_all, tono_mar)
    # Transición suave tierra-mar (evita cualquier borde duro en la costa)
    w_land = gaussian_filter(tierra.astype(np.float32), 1.3)
    w_land = np.clip(w_land, 0.0, 1.0)
    T = w_land * T_land + (1.0 - w_land) * T_sea
    # Suavizar ligeramente la intensidad del borde del marco
    w_all = gaussian_filter(mask_all.astype(np.float32), 0.7)
    return np.clip(T, 0.05, 1.18), w_all


def componer_capa(carta_rgb: np.ndarray, z: np.ndarray, mask_gal: np.ndarray, mask_main: np.ndarray,
                  T: np.ndarray, w_all: np.ndarray, estilo: str) -> np.ndarray:
    """Funde colores batimétricos/hipsométricos y sombreado manteniendo la tinta intacta."""
    mask_all = mask_gal | mask_main
    tierra = (z > 0.5) & mask_all
    mar = (z <= 0.5) & mask_all
    w_land = np.clip(gaussian_filter(tierra.astype(np.float32), 1.4), 0.0, 1.0)

    # Estimar el color del papel base limpio dentro del mapa (para multiplicar sin quemar tinta)
    if estilo == "muirway":
        # Paleta batimétrica inspirada directamente en Muir Way · Hawaiian Islands 1971
        # (aguamarina luminoso en la plataforma -> azul cerúleo -> azul prusia suave en fosa)
        # Mantenida suficientemente clara para que las sondas y los rótulos sigan leyéndose encima.
        bathy_stops = [
            (-5200.0, (0.31, 0.56, 0.74)),
            (-4000.0, (0.38, 0.64, 0.80)),
            (-3000.0, (0.48, 0.73, 0.85)),
            (-2000.0, (0.58, 0.80, 0.89)),
            (-1000.0, (0.69, 0.87, 0.92)),
            (-300.0,  (0.81, 0.92, 0.93)),
            (-60.0,   (0.88, 0.94, 0.93)),
            (0.0,     (0.92, 0.95, 0.92)),
        ]
        # Paleta hipsométrica cálida fiel a la litografía AGS 1927 (verde oliva suave -> ocre -> terracota)
        land_stops = [
            (0.0,    (0.88, 0.90, 0.76)),
            (150.0,  (0.90, 0.88, 0.68)),
            (400.0,  (0.93, 0.83, 0.58)),
            (850.0,  (0.91, 0.74, 0.47)),
            (1400.0, (0.87, 0.62, 0.39)),
            (2500.0, (0.84, 0.56, 0.37)),
            (4200.0, (0.78, 0.51, 0.36)),
        ]
        col_sea = lerp_palette(np.minimum(z, 0.0), bathy_stops)
        col_land = lerp_palette(np.maximum(z, 0.0), land_stops)
        tint = w_land[..., None] * col_land + (1.0 - w_land[..., None]) * col_sea

        # Aplicar sombreado sobre la tinta cromática con sombras frías en el mar y sepia cálidas en tierra
        sh = np.clip(T, 0.0, 1.0)[..., None]
        hi = np.clip((T - 1.0) * 2.2, 0.0, 1.0)[..., None]
        t_sea = np.array([0.28, 0.44, 0.58], dtype=np.float32)
        t_land = np.array([0.38, 0.25, 0.16], dtype=np.float32)
        shadow_tint = w_land[..., None] * t_land + (1.0 - w_land[..., None]) * t_sea

        shaded = tint * (shadow_tint + (1.0 - shadow_tint) * sh)
        luz_col = w_land[..., None] * np.array([0.99, 0.96, 0.90], np.float32) + (1.0 - w_land[..., None]) * np.array([0.94, 0.98, 1.00], np.float32)
        shaded = shaded + (luz_col - shaded) * (hi * 0.48)

        # Extraer la tinta original SIN umbral duro: dividir suavemente por el color del papel crema
        # (conserva absolutamente todos los grises de borde y antialiasing del escaneo original).
        paper_ref = np.percentile(carta_rgb[mar], 92, axis=0) if mar.any() else np.array([0.96, 0.94, 0.87], np.float32)
        paper_ref = np.clip(paper_ref, 0.72, 0.99)
        ink = np.clip(carta_rgb / paper_ref, 0.0, 1.0)
        # Multiplicación pura: la tinta negra/marrón/azul del original queda encima y nítida
        ink_sea_boost = 0.91 + 0.09 * sh
        ink_adj = np.where(ink < 0.92, ink * (w_land[..., None] * 1.0 + (1.0 - w_land[..., None]) * ink_sea_boost), ink)
        out_panel = shaded * ink_adj
    else:
        # Estilo `litografia`: preserva la litografía original de 1927 (color 4991)
        # con realce batimétrico azul-verde sutil en el mar y sombra sepia cálida en tierra.
        bathy_wash = [
            (-5200.0, (0.34, 0.56, 0.70)),
            (-3500.0, (0.43, 0.66, 0.77)),
            (-2000.0, (0.56, 0.77, 0.83)),
            (-800.0,  (0.73, 0.86, 0.87)),
            (-100.0,  (0.86, 0.92, 0.89)),
            (0.0,     (0.95, 0.96, 0.94)),
        ]
        wash = lerp_palette(np.minimum(z, 0.0), bathy_wash)
        # Mezcla suave para que la litografía verde original siga respirando
        base = carta_rgb * (1.0 - (1.0 - w_land[..., None]) * 0.56 * (1.0 - wash))
        sh = np.clip(T, 0.0, 1.0)[..., None]
        hi = np.clip((T - 1.0) * 2.2, 0.0, 1.0)[..., None]
        t_sea = np.array([0.23, 0.36, 0.48], dtype=np.float32)
        t_land = np.array([0.33, 0.21, 0.13], dtype=np.float32)
        shadow_tint = w_land[..., None] * t_land + (1.0 - w_land[..., None]) * t_sea
        out_panel = base * (shadow_tint + (1.0 - shadow_tint) * sh)
        papel = np.array([0.97, 0.93, 0.85], dtype=np.float32)
        out_panel = out_panel + (papel - out_panel) * (hi * 0.42)

    return carta_rgb * (1.0 - w_all[..., None]) + out_panel * w_all[..., None]


def presentar_lamina(hoja: Image.Image, out_path: Path, titulo_sub: str, pie_texto: str, lado_max: int = 2000) -> None:
    """Enmarca la hoja entera sobre un fondo de papel museo con sombra sutil, emblema y pie."""
    hw, hh = hoja.size
    margen_frac = 0.028
    pie_frac = 0.056
    # Ajustar la hoja para que el lienzo final no supere lado_max
    escala = lado_max / max(hw * (1.0 + 2 * margen_frac), hh * (1.0 + margen_frac + pie_frac))
    nw, nh = int(round(hw * escala)), int(round(hh * escala))
    hoja_r = hoja.resize((nw, nh), Image.LANCZOS)

    m = max(int(round(nw * margen_frac)), 24)
    pie_h = max(int(round(nw * pie_frac)), 78)
    cw, ch = nw + 2 * m, nh + m + pie_h
    fondo = (241, 237, 230)
    lienzo = Image.new("RGB", (cw, ch), fondo)

    # Sombra suave y discreta bajo la hoja antigua
    s = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(s).rectangle([m + 4, m + 6, m + nw + 4, m + nh + 6], fill=78)
    s = s.filter(ImageFilter.GaussianBlur(10))
    lienzo.paste(Image.new("RGB", (cw, ch), (138, 130, 118)), (0, 0), s)
    lienzo.paste(hoja_r, (m, m))

    # Emblema + pie en el margen inferior fuera de la hoja original
    d = ImageDraw.Draw(lienzo)
    emblema_h = int(pie_h * 0.56)
    emb = render_emblema(emblema_h)
    x_txt = m
    y_mid = m + nh + int(pie_h * 0.52)
    if emb is not None:
        ey = y_mid - emb.height // 2
        lienzo.paste(emb, (m, ey), emb)
        x_txt = m + emb.width + 14

    f_marca = cargar_fuente("Jost-500-Medium.ttf", max(int(pie_h * 0.21), 13))
    f_sub = cargar_fuente("OldStandard-Italic.ttf", max(int(pie_h * 0.20), 12))
    f_pie = cargar_fuente("CormorantGaramond-Regular.ttf", max(int(pie_h * 0.175), 11))

    d.text((x_txt, y_mid - int(pie_h * 0.23)), "ART GALÁPAGOS", font=f_marca, fill=(56, 51, 45))
    if titulo_sub:
        d.text((x_txt, y_mid + int(pie_h * 0.04)), titulo_sub, font=f_sub, fill=(102, 95, 86))

    # Atribución a la derecha en 1 o 2 líneas compactas
    lineas = pie_texto.split(" | ")
    if len(lineas) == 1:
        tw = d.textlength(lineas[0], font=f_pie)
        d.text((m + nw - tw, y_mid - int(pie_h * 0.09)), lineas[0], font=f_pie, fill=(88, 82, 74))
    else:
        tw0 = d.textlength(lineas[0], font=f_pie)
        tw1 = d.textlength(lineas[1], font=f_pie)
        d.text((m + nw - tw0, y_mid - int(pie_h * 0.20)), lineas[0], font=f_pie, fill=(84, 78, 70))
        d.text((m + nw - tw1, y_mid + int(pie_h * 0.04)), lineas[1], font=f_pie, fill=(106, 99, 90))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    lienzo.save(out_path, optimize=True)
    print(f"Guardado: {out_path} {lienzo.size}")


def main() -> None:
    fid = sys.argv[1]
    estilo = sys.argv[2]
    out_p = Path(sys.argv[3])
    lado_max = int(sys.argv[4]) if len(sys.argv) > 4 else 2000
    work_lado = int(sys.argv[5]) if len(sys.argv) > 5 else 2400
    luz_tag = sys.argv[6] if len(sys.argv) > 6 else f"luz_{work_lado}"

    d = TRABAJO / fid
    carta = np.asarray(Image.open(d / f"carta_{work_lado}.png").convert("RGB"), np.float32) / 255.0
    z = np.load(d / f"z_sheet_{work_lado}.npy")
    mg = np.load(d / f"mask_gal_{work_lado}.npy").astype(bool)
    mm = np.load(d / f"mask_main_{work_lado}.npy").astype(bool)
    m_all = mg | mm
    tierra = (z > 0.5) & m_all
    mar = (z <= 0.5) & m_all

    if estilo == "muirway":
        T, w_all = calcular_sombra(
            d / luz_tag, tierra, mar, m_all,
            cielo_peso=0.44,
            tono_tierra=(0.30, 0.76, 1.07),
            tono_mar=(0.38, 0.80, 1.06),
        )
        titulo_sub = "Rio Mira – Islas Galápagos · AGS 1927 (Hoja N.A-17) con relieve y batimetría actual"
        pie = "Fuente: American Geographical Society N.A-17, 1927 (Dominio público en EE. UU., AGSL/UWM) | Relieve: Copernicus GLO-30 (ESA/UE) · Batimetría: GMRT (CC BY 4.0) y GEBCO 2026 (DP)"
    else:
        T, w_all = calcular_sombra(
            d / luz_tag, tierra, mar, m_all,
            cielo_peso=0.46,
            tono_tierra=(0.32, 0.76, 1.06),
            tono_mar=(0.44, 0.84, 1.07),
        )
        titulo_sub = "Rio Mira – Islas Galápagos · AGS 1927 (litografía original) con relieve y batimetría"
        pie = "Fuente: American Geographical Society N.A-17, 1927 (Dominio público en EE. UU., AGSL/UWM) | Relieve: Copernicus GLO-30 (ESA/UE) · Batimetría: GMRT (CC BY 4.0) y GEBCO 2026 (DP)"

    comp = componer_capa(carta, z, mg, mm, T, w_all, estilo)
    hoja = Image.fromarray((np.clip(comp, 0.0, 1.0) * 255.0).astype(np.uint8))
    presentar_lamina(hoja, out_p, titulo_sub, pie, lado_max=lado_max)


if __name__ == "__main__":
    main()
