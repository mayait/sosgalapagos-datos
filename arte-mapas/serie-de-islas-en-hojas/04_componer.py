# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Paso 4: componer la luz de Blender Cycles sobre la piel cartográfica del cuadrángulo.

Aplica la receta de tono de Art Galápagos (PR #157 y #158) adaptada a la paleta de verdes
y ocres suaves estilo cuadrángulo USGS (Scott Reinhard):
  - Mezcla ponderada de los pases lineales _sol.png y _cielo.png normalizados por su mediana
    en tierra.
  - Curva de tono por percentiles (5 %, 50 %, 95 %) con sombra sepia-oliva cálida que
    multiplica la piel y aclarado cálido en las laderas soleadas del noroeste.
  - En el mar (plano en azul pálido) solo actúan las sombras arrojadas desde los acantilados
    y volcanes costeros; marco, márgenes y leyenda quedan completamente planos e intactos.
  - Protección suave de la tinta cartográfica (textos, curvas maestras y vías) para que las
    altas luces nunca laven los rótulos.

Uso:
  nice -n 10 python -I 04_componer.py --isla santa_cruz --alto 2000 --modo reinhard \
    --salida salida/santa_cruz_2000.png
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DEM_DIR = BASE / "datos" / "dem"
RENDER_DIR = BASE / "render"
SALIDA_DIR = BASE / "salida"

PRESETS = {
    "reinhard": {
        "cielo_peso": 0.44,
        "tono": (0.22, 0.73, 1.06),
        "tinte": (0.27, 0.25, 0.20),
        "sombra_mar": 0.72,
        "luz": 0.55,
    },
    "suave": {
        "cielo_peso": 0.50,
        "tono": (0.31, 0.77, 1.05),
        "tinte": (0.33, 0.30, 0.24),
        "sombra_mar": 0.56,
        "luz": 0.42,
    },
}


def calcular_relieve_T(sol, cie, tierra, preset):
    """Calcula el factor tonal T sobre tierra y mar a partir de los pases sol y cielo."""
    ps = preset["cielo_peso"]
    med_sol = float(np.median(sol[tierra])) if tierra.any() else float(np.median(sol))
    med_cie = float(np.median(cie[tierra])) if tierra.any() else float(np.median(cie))
    L = (1.0 - ps) * (sol / max(med_sol, 1e-6)) + ps * (cie / max(med_cie, 1e-6))

    p5, p50, p95 = np.percentile(L[tierra], [5, 50, 95])
    o5, o50, o95 = preset["tono"]
    denom_lo = max(p50 - p5, 1e-4)
    denom_hi = max(p95 - p50, 1e-4)
    T_tierra = np.where(
        L < p50,
        o5 + (L - p5) * (o50 - o5) / denom_lo,
        o50 + (L - p50) * (o95 - o50) / denom_hi,
    )

    # Mar plano: solo sombras arrojadas respecto al mar libre
    mar_libre = ~ndi.binary_dilation(tierra, iterations=25)
    if mar_libre.any():
        med_mar = float(np.median(L[mar_libre]))
    else:
        med_mar = float(np.percentile(L[~tierra], 85)) if (~tierra).any() else 1.0
    T_mar = np.clip(L / max(med_mar, 1e-6), 0.0, 1.0)
    T_mar = 1.0 - (1.0 - T_mar) * preset["sombra_mar"]

    w = np.clip(ndi.gaussian_filter(tierra.astype(np.float32), 1.4) * 1.5, 0.0, 1.0)
    T = w * T_tierra + (1.0 - w) * T_mar
    return T, (p5, p50, p95, med_sol, med_cie, med_mar)


def aplicar_luz(mapa_rgb, T, tinta_mask, preset):
    """Multiplica la piel por la sombra sepia-oliva y aclara suavemente las laderas soleadas."""
    t = np.array(preset["tinte"], np.float32)
    sh = np.clip(T, 0.0, 1.0)[..., None]
    res = mapa_rgb * (t + (1.0 - t) * sh)
    # Aclarado cálido hacia papel iluminado en laderas orientadas al noroeste
    papel_sol = np.array([0.98, 0.96, 0.89], np.float32)
    # Proteger la tinta oscura del aclarado solar para mantener textos y curvas muy nítidos
    prot = (1.0 - 0.85 * tinta_mask)[..., None]
    hl = np.clip((T - 1.0) * preset["luz"] * 3.8, 0.0, 0.45)[..., None] * prot
    res = res + (papel_sol - res) * hl
    # En sombras profundas, devolver legibilidad a la tinta y halos de rótulos
    res = res * (1.0 - 0.34 * tinta_mask[..., None]) + mapa_rgb * (0.34 * tinta_mask[..., None])
    return np.clip(res, 0.0, 1.0)


def componer_hoja(nombre, alto=2000, modo="reinhard", salida=None):
    SALIDA_DIR.mkdir(parents=True, exist_ok=True)
    preset = PRESETS[modo]
    layout = json.loads((RENDER_DIR / f"{nombre}_layout_{alto}.json").read_text(encoding="utf-8"))
    meta = json.loads((DEM_DIR / f"{nombre}_meta.json").read_text(encoding="utf-8"))
    x0, y0, mw, mh = layout["x0"], layout["y0"], layout["mw"], layout["mh"]

    hoja = np.asarray(Image.open(RENDER_DIR / f"{nombre}_piel_{alto}.png").convert("RGB"), np.float32) / 255.0
    tinta = np.asarray(Image.open(RENDER_DIR / f"{nombre}_tinta_{alto}.png").convert("L"), np.float32) / 255.0
    sol = np.asarray(Image.open(RENDER_DIR / f"{nombre}_{alto}_sol.png"), np.float32)
    cie = np.asarray(Image.open(RENDER_DIR / f"{nombre}_{alto}_cielo.png"), np.float32)
    if sol.shape != (mh, mw):
        sol = np.asarray(Image.fromarray(sol).resize((mw, mh), Image.BILINEAR), np.float32)
        cie = np.asarray(Image.fromarray(cie).resize((mw, mh), Image.BILINEAR), np.float32)

    # Máscara de tierra exacta del marco interior
    dem_pad = np.load(DEM_DIR / f"{nombre}_dem.npy")
    ph, pw = dem_pad.shape
    m = meta["margen_dem"]
    f0, f1 = m / (1.0 + 2.0 * m), (1.0 + m) / (1.0 + 2.0 * m)
    z_in = dem_pad[int(round(ph * f0)):int(round(ph * f1)), int(round(pw * f0)):int(round(pw * f1))]
    ys_m = np.linspace(0, z_in.shape[0] - 1, mh)
    xs_m = np.linspace(0, z_in.shape[1] - 1, mw)
    z_map = ndi.map_coordinates(z_in, np.meshgrid(ys_m, xs_m, indexing="ij"), order=1, mode="nearest")
    tierra = z_map > 0.6

    T, stats = calcular_relieve_T(sol, cie, tierra, preset)
    mapa_rgb = hoja[y0:y0 + mh, x0:x0 + mw]
    hoja[y0:y0 + mh, x0:x0 + mw] = aplicar_luz(mapa_rgb, T, tinta, preset)

    out_path = Path(salida) if salida else (SALIDA_DIR / f"{nombre}_{alto}_{modo}.png")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((hoja * 255).astype(np.uint8)).save(out_path)
    # Guardar estadísticas tonales para que los recortes al 100 % usen exactamente la misma exposición
    stats_path = RENDER_DIR / f"{nombre}_stats_{modo}.json"
    stats_path.write_text(json.dumps({
        "p5": float(stats[0]), "p50": float(stats[1]), "p95": float(stats[2]),
        "med_sol": float(stats[3]), "med_cie": float(stats[4]), "med_mar": float(stats[5]),
    }, indent=2), encoding="utf-8")
    print(f"Hoja compuesta: {out_path} ({hoja.shape[1]}x{hoja.shape[0]}, modo={modo})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--isla", required=True)
    ap.add_argument("--alto", type=int, default=2000)
    ap.add_argument("--modo", default="reinhard", choices=list(PRESETS.keys()))
    ap.add_argument("--salida", default=None)
    args = ap.parse_args()
    componer_hoja(args.isla, args.alto, args.modo, args.salida)


if __name__ == "__main__":
    main()
