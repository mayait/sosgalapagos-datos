# Art Galápagos · Archipiélago con fondo marino (AGS 1927 N.A-17)
# Autoría: SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya · Apache 2.0
"""Genera tres recortes de 1500 x 1000 px a escala real (1:1 del escaneo nativo, ~360 ppp en
A0 horizontal o ~515 ppp en A1) combinando la tinta original a máxima resolución con el relieve
y la batimetría alineados, para auditar tinta fina, relieve y texto pequeño al 100 % y 300 %.

Uso:
  python -I 04_recortes_100.py <id> <estilo> <carpeta_salida> [work_lado=2400]
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates, gaussian_filter

Image.MAX_IMAGE_PIXELS = None
BASE = Path(__file__).resolve().parent
TRABAJO = BASE / "trabajo"

# Importar helpers de 01_preparar_relieve y 03_componer sin duplicar lógica
def cargar_mod(nombre: str, path: Path):
    spec = importlib.util.spec_from_file_location(nombre, str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


p01 = cargar_mod("p01", BASE / "01_preparar_relieve.py")
p03 = cargar_mod("p03", BASE / "03_componer.py")


RECORTES = {
    "uncolored": [
        ("recorte-100-01-isabela-fernandina.png", (1500, 4200, 3000, 5200)),
        ("recorte-100-02-centro-sondajes.png",    (3250, 4450, 4750, 5450)),
        ("recorte-100-03-darwin-wolf-tinta.png",  (820,  1480, 2320, 2480)),
    ],
    "color": [
        ("recorte-100-01-isabela-fernandina.png", (1100, 3050, 2600, 4050)),
        ("recorte-100-02-centro-sondajes.png",    (2450, 3250, 3950, 4250)),
        ("recorte-100-03-darwin-wolf-tinta.png",  (600,  1020, 2100, 2020)),
    ],
}


def main() -> None:
    fid = sys.argv[1]
    estilo = sys.argv[2]
    out_dir = Path(sys.argv[3])
    work_lado = int(sys.argv[4]) if len(sys.argv) > 4 else 2400
    luz_tag = sys.argv[5] if len(sys.argv) > 5 else f"luz_{work_lado}"
    out_dir.mkdir(parents=True, exist_ok=True)

    d = TRABAJO / fid
    calib = json.loads((d / "calib.json").read_text(encoding="utf-8"))
    src_path = p01.FUENTES[fid]["archivo"]
    full_im = Image.open(src_path).convert("RGB")
    FW, FH = full_im.size

    # Cargar luz de Blender y máscaras de trabajo para interpolar suavemente
    z_w = np.load(d / f"z_sheet_{work_lado}.npy")
    mg_w = np.load(d / f"mask_gal_{work_lado}.npy").astype(bool)
    mm_w = np.load(d / f"mask_main_{work_lado}.npy").astype(bool)
    m_all_w = mg_w | mm_w
    tierra_w = (z_w > 0.5) & m_all_w
    mar_w = (z_w <= 0.5) & m_all_w
    WH, WW = z_w.shape

    if estilo == "muirway":
        T_w, w_all_w = p03.calcular_sombra(
            d / luz_tag, tierra_w, mar_w, m_all_w,
            cielo_peso=0.44,
            tono_tierra=(0.30, 0.76, 1.07),
            tono_mar=(0.38, 0.80, 1.06),
        )
    else:
        T_w, w_all_w = p03.calcular_sombra(
            d / luz_tag, tierra_w, mar_w, m_all_w,
            cielo_peso=0.46,
            tono_tierra=(0.32, 0.76, 1.06),
            tono_mar=(0.44, 0.84, 1.07),
        )

    cop_path = p01.build_copernicus_mosaic()
    cg = np.array(calib["gal"]["coef_xy_to_lonlat"])

    for fname, (x0, y0, x1, y1) in RECORTES[fid]:
        crop_rgb = np.asarray(full_im.crop((x0, y0, x1, y1)), np.float32) / 255.0
        ch, cw = crop_rgb.shape[:2]
        assert (cw, ch) == (1500, 1000)

        xs = np.arange(x0, x1, dtype=np.float64) + 0.5
        ys = np.arange(y0, y1, dtype=np.float64) + 0.5
        XX, YY = np.meshgrid(xs, ys)

        # Máscara exacta del recuadro de Galápagos a resolución nativa
        mg = p01.poly_mask(ch, cw, [[px - x0, py - y0] for px, py in calib["gal"]["poly_px"]], 1.0, 1.0)
        mm = np.zeros((ch, cw), dtype=bool)

        # Elevación REAL a máxima resolución dentro del recorte (Copernicus + GMRT + GEBCO)
        lon = cg[0, 0] * XX + cg[1, 0] * YY + cg[2, 0]
        lat = cg[0, 1] * XX + cg[1, 1] * YY + cg[2, 1]
        z_crop = np.zeros((ch, cw), np.float32)
        if mg.any():
            gb = p01.sample_raster(p01.GMRT_GAL, lon[mg], lat[mg], order=1, fill=np.nan)
            ge = p01.sample_gebco(lon[mg], lat[mg])
            ba = np.nan_to_num(np.where(np.isfinite(gb), gb, ge), nan=-2500.0)
            co = p01.sample_raster(cop_path, lon[mg], lat[mg], order=1, fill=0.0)
            z_crop[mg] = np.where(co > 0.5, co, np.minimum(ba, -0.5))

        # Luz y borde interpolados suavemente (sin escalones) desde la malla de Blender
        rx = (xs / FW) * WW - 0.5
        ry = (ys / FH) * WH - 0.5
        RX, RY = np.meshgrid(rx, ry)
        T_crop = map_coordinates(T_w, [RY, RX], order=3, mode="nearest").astype(np.float32)
        T_crop = np.clip(T_crop, 0.05, 1.18)
        w_all = gaussian_filter(mg.astype(np.float32), 0.9)

        # Si existe una pasada Blender dedicada de alta resolución para el recorte, usarla
        luz_hr = d / f"luz_hr_{fname.replace('.png', '')}"
        if (luz_hr.with_name(luz_hr.name + "_sol.png")).exists():
            tierra_c = (z_crop > 0.5) & mg
            mar_c = (z_crop <= 0.5) & mg
            T_crop, _ = p03.calcular_sombra(
                luz_hr, tierra_c, mar_c, mg,
                cielo_peso=0.40 if estilo == "muirway" else 0.44,
                tono_tierra=(0.22, 0.72, 1.06),
                tono_mar=(0.24, 0.72, 1.04),
            )
            print(f"  [HR] Usando luz dedicada Blender para {fname}")

        # Referencia de papel estable tomada del mar global de la hoja (para evitar cambios entre recortes)
        comp = p03.componer_capa(crop_rgb, z_crop, mg, mm, T_crop, w_all, estilo)
        out_p = out_dir / fname
        Image.fromarray((np.clip(comp, 0.0, 1.0) * 255.0).astype(np.uint8)).save(out_p, optimize=True)
        print(f"Guardado recorte 100%: {out_p} ({cw}x{ch})")


if __name__ == "__main__":
    main()
