# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Volcanes del oeste · paso 3: composición casi monocroma, marco editorial y recortes 100 %.

Combina el escaneo original de la carta 1375 (1953) —sin umbral duro, preservando todos los
grises antialias de la tinta— con los dos pases lineales de luz de Blender (sol rasante del NO
y cielo difuso). Usa una curva de tono continua normalizada al plano horizontal (mar libre = 1),
de modo que no existen costuras, halos ni parches en la línea de costa.

Genera:
  - Vistas de lámina completa (máx. 2000 px) en dos tratamientos casi monocromos:
      * violaceo  (referencia directa a Mount St. Helens 1983 de Scott Reinhard)
      * calido    (monocromo cálido piedra-basalto sobre papel de algodón)
  - Encuadre alternativo más cerrado sobre las calderas norte/centro (Fernandina, Wolf, Darwin, Alcedo).
  - Tres recortes exactos de 1500 × 1000 px al 100 % nativo del tamaño A3 propuesto
    (tinta fina, relieve de calderas y texto pequeño), renderizados con malla paso=1.

Uso:
  /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I arte-mapas/volcanes-del-oeste/03_componer.py --modo vistas
  /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I arte-mapas/volcanes-del-oeste/03_componer.py --modo recortes
"""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
TRABAJO = AQUI / "trabajo"
RENDERS = TRABAJO / "renders"
FUENTES = AQUI / "descargas" / "fuentes"
EMBLEMA_SVG = Path(os.environ.get(
    "EMBLEMA_SVG",
    "/Users/julian/.orca/bots/sosgalapagos/entregas/carta-galapagos/emblema-art-galapagos.svg",
))
SALIDA_DEF = Path("/Users/julian/.orca/bots/sosgalapagos/entregas/relieve-sobre-carta/volcanes-del-oeste/avances")

PALETAS = {
    # Referencia directa a Mount St. Helens 1983 (Scott Reinhard):
    # lavado malva-pizarra suave sobre toda la hoja, luces cálidas marfil-arena en crestas
    # y sombra profunda ciruela-sepia en calderas y laderas a sotavento (con laderas SE legibles).
    "violaceo": {
        "papel": np.array([0.81, 0.76, 0.81], np.float32),
        "luz_alta": np.array([0.97, 0.92, 0.85], np.float32),
        "sombra": np.array([0.33, 0.25, 0.31], np.float32),
        "tinta_tinte": np.array([0.19, 0.15, 0.19], np.float32),
        "margen_rgb": (201, 189, 200),
        "marco_rgb": (74, 62, 74),
        "texto_rgb": (58, 48, 60),
        "texto2_rgb": (94, 82, 96),
        "peso_cielo": 0.38,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.72,
        "saturacion_orig": 0.14,
    },
    # Monocromo cálido volcánico: papel piedra-pergamino cálido, crestas marfil
    # y sombra sepia-basalto profunda.
    "calido": {
        "papel": np.array([0.89, 0.84, 0.77], np.float32),
        "luz_alta": np.array([0.99, 0.96, 0.90], np.float32),
        "sombra": np.array([0.35, 0.29, 0.24], np.float32),
        "tinta_tinte": np.array([0.19, 0.16, 0.13], np.float32),
        "margen_rgb": (224, 212, 196),
        "marco_rgb": (76, 65, 55),
        "texto_rgb": (60, 50, 42),
        "texto2_rgb": (100, 88, 76),
        "peso_cielo": 0.38,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.68,
        "saturacion_orig": 0.18,
    },
}


def cargar_fuente(nombre, tam):
    p = FUENTES / nombre
    if p.exists():
        return ImageFont.truetype(str(p), tam)
    return ImageFont.load_default(size=tam)


def rasterizar_emblema(tam_px, color_rgb):
    """Rasteriza el emblema SVG de Art Galápagos y lo tiñe al tono de la tinta de la lámina."""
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


def aplicar_relieve_y_tono(carta_rgb_u8, sol, cielo, pal, sol_ref=None, cielo_ref=None):
    """Funde carta + pases de luz sin umbral duro y con curva continua sin costuras en costa.

    carta_rgb_u8: (H, W, 3) uint8
    sol, cielo:   (H, W) float32 lineales de Blender
    sol_ref, cielo_ref: valores del plano horizontal iluminado (mar libre). Si son None,
                        se estiman con el percentil 60 del propio parche (plano abierto).
    """
    rgb = carta_rgb_u8.astype(np.float32) / 255.0

    # 1. Tratamiento casi monocromo del escaneo original (conserva todos los grises del borde)
    # Luminancia perceptual + leve rastro del tinte ocre original para distinguir tierra/mar
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    # Neutraliza primero manchas cromáticas fuertes (p. ej. el símbolo magenta de Villamil)
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    sat_w = pal["saturacion_orig"] * np.clip(1.0 - (chroma - 0.18) * 3.0, 0.0, 1.0)
    base_desat = lum[..., None] * (1.0 - sat_w[..., None]) + rgb * sat_w[..., None]

    # Lleva el papel blanco-crema del escaneo (~0.97) al tono del papel elegido
    # y conserva la tinta oscura en el tono mineral de tinta sin comprimir ni recortar bordes.
    norm_papel = base_desat / 0.965
    norm_papel = np.clip(norm_papel, 0.0, 1.03)
    # Interpolación suave entre tinta_tinte (en tinta negra) y papel (en blanco)
    t = np.clip(norm_papel, 0.0, 1.0)
    piel = pal["tinta_tinte"] + (pal["papel"] - pal["tinta_tinte"]) * t

    # 2. Mezcla física de sol rasante y cielo difuso, normalizada al mar libre (plano horizontal = 1.0)
    if sol_ref is None:
        # En mar libre el sol es constante; la moda/percentil 65 de píxeles cerca de la mediana
        sol_ref = float(np.percentile(sol[sol > 0.01], 65)) if (sol > 0.01).any() else 1.0
    if cielo_ref is None:
        cielo_ref = float(np.percentile(cielo[cielo > 0.01], 75)) if (cielo > 0.01).any() else 1.0

    ls = sol / max(sol_ref, 1e-5)
    lc = cielo / max(cielo_ref, 1e-5)
    ps = pal["peso_cielo"]
    L = (1.0 - ps) * ls + ps * lc  # plano horizontal abierto = 1.0 exacto

    # 3. Curva continua de sombreado (L < 1) y realce cálido de laderas al sol (L > 1)
    # Sombras (L en [0, 1]): curva suave con ligera compresión gamma para que la tinta siga legible
    # incluso en el fondo de las calderas, mientras las sombras arrojadas son largas y aterciopeladas.
    sombra_f = np.clip(L, 0.0, 1.0)
    # Potencia suave 0.92 mantiene detalle en sombras profundas de las calderas
    sombra_f = sombra_f ** 0.92
    f_sh = (1.0 - (1.0 - sombra_f) * pal["fuerza_sombra"])[..., None]
    mult_sombra = pal["sombra"] + (1.0 - pal["sombra"]) * f_sh
    res = piel * mult_sombra

    # Luces altas (L > 1): las laderas que miran al NO y las paredes internas SE de las calderas
    # reciben luz cálida marfil, preservando la tinta negra encima (se atenúa el realce sobre tinta).
    exceso = np.clip((L - 1.0) / 0.85, 0.0, 1.0)
    # Curva suave (smoothstep-like) para evitar quemados planos
    exceso = (1.0 - np.exp(-2.2 * exceso)) / (1.0 - np.exp(-2.2))
    # La tinta oscura (lum bajo) NO se lava con la luz alta: solo el papel y las curvas claras brillan
    peso_papel = np.clip((lum - 0.35) / 0.45, 0.0, 1.0)
    k_luz = (exceso * pal["fuerza_luz"] * peso_papel)[..., None]
    res = res + (pal["luz_alta"] - res) * k_luz

    return Image.fromarray(np.clip(res * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")


def montar_lamina(mapa_img, pal_nombre, subtitulo_extra="", mostrar_etiquetas_red=True, caja_en_recorte=None):
    """Monta el mapa dentro de una hoja vertical A-series (1:√2) con margen, marco fino y pie."""
    pal = PALETAS[pal_nombre]
    mw, mh = mapa_img.size

    # Márgenes armónicos tipo cuadrángulo USGS / Mount St. Helens, manteniendo proporción 1:√2 en la hoja
    margen_lat = int(round(mw * 0.052))
    margen_sup = int(round(mw * 0.056))
    lw = mw + 2 * margen_lat
    lh = int(round(lw * (2.0 ** 0.5)))
    margen_inf = lh - margen_sup - mh
    if margen_inf < int(round(mw * 0.115)):
        # Ajusta ligeramente para que el pie respire cómodo
        lh = margen_sup + mh + int(round(mw * 0.125))
        lw = int(round(lh / (2.0 ** 0.5)))
        margen_lat = (lw - mw) // 2

    hoja = Image.new("RGB", (lw, lh), pal["margen_rgb"])
    hoja.paste(mapa_img, (margen_lat, margen_sup))
    d = ImageDraw.Draw(hoja)

    # Doble filete cartográfico fino alrededor del mapa
    x0, y0 = margen_lat, margen_sup
    x1, y1 = margen_lat + mw - 1, margen_sup + mh - 1
    sep = max(3, int(round(mw * 0.004)))
    d.rectangle([x0, y0, x1, y1], outline=pal["marco_rgb"], width=max(1, mw // 900))
    d.rectangle([x0 - sep, y0 - sep, x1 + sep, y1 + sep], outline=pal["marco_rgb"], width=max(1, mw // 1400))

    # Coordenadas discretas donde las líneas de la retícula original (0°, 1° S, 91° O) tocan el marco
    if mostrar_etiquetas_red and caja_en_recorte is None:
        aj = json.loads((TRABAJO / "ajuste.json").read_text())
        rx0, ry0, rx1, ry1 = aj["recorte"]
        sx = mw / float(rx1 - rx0)
        sy = mh / float(ry1 - ry0)
        f_coord = cargar_fuente("Jost-400-Book.ttf", max(11, int(round(mw * 0.0115))))
        # 0° (ecuador) en y_orig ≈ 4960; 1° S en y_orig ≈ 7310; 92° O en x_orig ≈ 1198; 91° O en x_orig ≈ 3530
        for label, y_orig in [("0°", 4960), ("1° S", 7310)]:
            if ry0 + 60 < y_orig < ry1 - 60:
                yp = y0 + int(round((y_orig - ry0) * sy))
                tw = d.textlength(label, font=f_coord)
                d.text((x0 - sep - tw - 6, yp - f_coord.size * 0.6), label, font=f_coord, fill=pal["texto2_rgb"])
                d.text((x1 + sep + 6, yp - f_coord.size * 0.6), label, font=f_coord, fill=pal["texto2_rgb"])
        for label, x_orig in [("92° O", 1198), ("91° O", 3530)]:
            if rx0 + 40 < x_orig < rx1 - 60:
                xp = x0 + int(round((x_orig - rx0) * sx))
                tw = d.textlength(label, font=f_coord)
                d.text((xp - tw / 2, y0 - sep - f_coord.size - 6), label, font=f_coord, fill=pal["texto2_rgb"])

    # Pie editorial limpio con el emblema de Art Galápagos y la atribución legal
    pie_centro_y = y1 + sep + int(round((lh - (y1 + sep)) * 0.48))
    em_tam = int(round(margen_inf * 0.54))
    emblema = rasterizar_emblema(em_tam, pal["texto_rgb"])
    tx_izq = x0
    if emblema is not None:
        hoja.paste(emblema, (x0, pie_centro_y - em_tam // 2), emblema)
        tx_izq = x0 + em_tam + int(round(mw * 0.018))

    f_tit = cargar_fuente("Jost-500-Medium.ttf", max(15, int(round(mw * 0.0195))))
    f_sub = cargar_fuente("CormorantGaramond-Regular.ttf", max(14, int(round(mw * 0.0175))))
    f_cre = cargar_fuente("CormorantGaramond-Regular.ttf", max(11, int(round(mw * 0.0122))))

    titulo = "V O L C A N E S   D E L   O E S T E"
    sub = "Isla Fernandina · Isla Isabela · Canal Bolívar" + (f"  —  {subtitulo_extra}" if subtitulo_extra else "")
    cred1 = "Carta n.º 1375 del Almirantazgo británico (1953, de cartas EE. UU. 1942–1948), dominio público (Wikimedia Commons)."
    cred2 = "Relieve: Copernicus DEM GLO-30 © DLR / Airbus (UE / ESA) · Carta histórica con relieve moderno: no sirve para navegar."

    top_txt = pie_centro_y - em_tam // 2
    d.text((tx_izq, top_txt), titulo, font=f_tit, fill=pal["texto_rgb"])
    d.text((tx_izq, top_txt + int(f_tit.size * 1.25)), sub, font=f_sub, fill=pal["texto2_rgb"])
    y_cred = top_txt + int(f_tit.size * 1.25) + int(f_sub.size * 1.32)
    d.text((tx_izq, y_cred), cred1, font=f_cre, fill=pal["texto2_rgb"])
    d.text((tx_izq, y_cred + int(f_cre.size * 1.24)), cred2, font=f_cre, fill=pal["texto2_rgb"])

    return hoja


def generar_vistas(salida_dir):
    salida_dir.mkdir(parents=True, exist_ok=True)
    sol = np.load(RENDERS / "vista_sol.npy").astype(np.float32)
    cielo = np.load(RENDERS / "vista_cielo.npy").astype(np.float32)
    h, w = sol.shape

    carta_full = Image.open(TRABAJO / "carta_recorte.png").convert("RGB")
    carta_v = carta_full.resize((w, h), Image.LANCZOS)
    carta_arr = np.asarray(carta_v)

    # Mar libre lejos de las islas (banda superior-izquierda del cuadro: 100% océano sin sombras)
    sol_ref = float(np.median(sol[20:220, 20:220]))
    cielo_ref = float(np.median(cielo[20:220, 20:220]))
    print(f"Referencias de mar libre: sol={sol_ref:.4f}, cielo={cielo_ref:.4f}", flush=True)

    # 1. Vista principal: violáceo volcánico (Mount St. Helens 1983)
    for idx, (pal_k, fname) in enumerate([
        ("violaceo", "01-volcanes-violaceo.png"),
        ("calido", "02-volcanes-sepia-calido.png"),
    ], start=1):
        mapa = aplicar_relieve_y_tono(carta_arr, sol, cielo, PALETAS[pal_k], sol_ref, cielo_ref)
        lam = montar_lamina(mapa, pal_k)
        lam.thumbnail((2000, 2000), Image.LANCZOS)
        out = salida_dir / fname
        lam.save(out, optimize=True)
        print(f"Guardada vista {idx}: {out} ({lam.size})", flush=True)

    # 3. Encuadre alternativo cerrado: Fernandina, Wolf, Darwin, Alcedo y Sierra Negra
    # Caja en coordenadas del recorte (3100 x 4384): x=540..2620 (2080 px), y=240..3182 (2942 px, exacto 1:√2)
    # Conserva Cabo Douglas completo a la izquierda y centra las cinco grandes calderas del oeste.
    sx, sy = w / 3100.0, h / 4384.0
    cx0, cy0, cx1, cy1 = int(540 * sx), int(240 * sy), int(2620 * sx), int(3182 * sy)
    mapa_alt = aplicar_relieve_y_tono(
        carta_arr[cy0:cy1, cx0:cx1],
        sol[cy0:cy1, cx0:cx1],
        cielo[cy0:cy1, cx0:cx1],
        PALETAS["violaceo"], sol_ref, cielo_ref,
    )
    mapa_alt = mapa_alt.resize((int(round(1760 / (2.0 ** 0.5))), 1760), Image.LANCZOS)
    lam_alt = montar_lamina(mapa_alt, "violaceo", subtitulo_extra="Encuadre cerrado: las cinco calderas centrales",
                            mostrar_etiquetas_red=False, caja_en_recorte=(540, 240, 2620, 3182))
    lam_alt.thumbnail((2000, 2000), Image.LANCZOS)
    out_alt = salida_dir / "03-calderas-norte-violaceo.png"
    lam_alt.save(out_alt, optimize=True)
    print(f"Guardada vista 3 (encuadre cerrado): {out_alt} ({lam_alt.size})", flush=True)


def generar_recortes_100(salida_dir, pal_nombre="violaceo"):
    """Compone los tres recortes de 1500 × 1000 px al 100 % nativo del tamaño A3 propuesto."""
    salida_dir.mkdir(parents=True, exist_ok=True)
    sol_v = np.load(RENDERS / "vista_sol.npy").astype(np.float32)
    cielo_v = np.load(RENDERS / "vista_cielo.npy").astype(np.float32)
    sol_ref = float(np.median(sol_v[20:220, 20:220]))
    cielo_ref = float(np.median(cielo_v[20:220, 20:220]))

    carta_full = Image.open(TRABAJO / "carta_recorte.png").convert("RGB")
    pal = PALETAS[pal_nombre]

    # Tres zonas clave (1500 × 1000 px exactos a 1:1 nativo = 294 ppp en A3):
    # 1. Tinta fina: Canal Bolívar, Caleta Tagus, Pta. Espinosa, costas y curvas de Darwin + Fernandina
    # 2. Relieve de calderas: Volcán Wolf, B. Banks, Cabo Berkeley y Volcán Darwin
    # 3. Texto pequeño: Bahía Elizabeth, Alcedo, Istmo Perry, Sierra Negra (sondas y avisos)
    recortes = [
        ("recorte-100-tinta-fina.png",       "rec_tinta",   (730, 1280, 2230, 2280)),
        ("recorte-100-relieve-calderas.png", "rec_relieve", (900,  480, 2400, 1480)),
        ("recorte-100-texto-pequeno.png",    "rec_texto",   (1320, 1980, 2820, 2980)),
    ]
    for fname, tag, (x0, y0, x1, y1) in recortes:
        sol_p = RENDERS / f"{tag}_sol.npy"
        cie_p = RENDERS / f"{tag}_cielo.npy"
        if not sol_p.exists():
            print(f"AVISO: falta {sol_p}; ejecútalo con 02_render_blender.py --modo recorte", flush=True)
            continue
        sol = np.load(sol_p).astype(np.float32)
        cielo = np.load(cie_p).astype(np.float32)
        sub_carta = np.asarray(carta_full.crop((x0, y0, x1, y1)))
        assert sub_carta.shape[:2] == sol.shape, f"Dimensiones distintas: {sub_carta.shape} vs {sol.shape}"
        img = aplicar_relieve_y_tono(sub_carta, sol, cielo, pal, sol_ref, cielo_ref)
        out = salida_dir / fname
        img.save(out, optimize=True)
        print(f"Guardado recorte 100 %: {out} ({img.size})", flush=True)

        # Además guarda un recorte al 300 % (ampliación por vecino más cercano para inspección propia)
        cx, cy = img.width // 2, img.height // 2
        z300 = img.crop((cx - 250, cy - 167, cx + 250, cy + 167)).resize((1500, 1002), Image.NEAREST)
        z300.save(TRABAJO / f"inspeccion_300_{tag}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["vistas", "recortes", "todo"], default="vistas")
    ap.add_argument("--paleta", choices=list(PALETAS.keys()), default="violaceo")
    ap.add_argument("--salida", type=Path, default=SALIDA_DEF)
    args = ap.parse_args()
    if args.modo in ("vistas", "todo"):
        generar_vistas(args.salida)
    if args.modo in ("recortes", "todo"):
        generar_recortes_100(args.salida, args.paleta)


if __name__ == "__main__":
    main()
