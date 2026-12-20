# Art Galápagos · Archipiélago con fondo marino (AGS 1927 N.A-17)
# Autoría: SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya · Apache 2.0
"""Sombreado físico analítico rápido (sol rasante + trazado de sombras proyectadas por
horizonte + oclusión ambiental multiescala) para iterar encuadre, color y contraste mientras
la cola de Blender está ocupada. Produce exactamente el mismo par `<prefijo>_sol.png` y
`<prefijo>_cielo.png` de 16 bits que `02_relieve_blender.py`, de modo que `03_componer.py`
y `04_recortes_100.py` funcionan de forma idéntica con ambos motores.

Uso:
  python -I 02b_relieve_analitico.py <z_sheet.npy> <mask_gal.npy> <mask_main.npy> <salida_prefijo> <m_per_px>
"""
import sys
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def rellenar_panel(z: np.ndarray, mask: np.ndarray, iters: int = 16) -> np.ndarray:
    """Extiende el borde oceánico fuera de la máscara para evitar sombras falsas del marco."""
    mar_vals = z[mask & (z < 0)]
    fondo = float(np.median(mar_vals)) if mar_vals.size else 0.0
    base = np.where(mask, z, fondo).astype(np.float32)
    cur = base.copy()
    inv = ~mask
    for _ in range(iters):
        pad = np.pad(cur, 1, mode="edge")
        avg = 0.25 * (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:])
        cur = np.where(inv, avg, base)
    return cur


def sombra_horizonte(alt: np.ndarray, az_deg: float, el_deg: float, max_dist_px: int = 90) -> np.ndarray:
    """Traza sombras suaves de sol proyectado desde (az_deg, el_deg) con caída angular."""
    az = np.radians(az_deg)
    # Vector hacia la fuente solar en coords imagen (+x derecha/este, +y abajo/sur)
    dx_step = -np.sin(az)
    dy_step = -np.cos(az)
    tan_el = np.tan(np.radians(el_deg))
    H, W = alt.shape
    ys, xs = np.meshgrid(np.arange(H, dtype=np.float32), np.arange(W, dtype=np.float32), indexing="ij")
    max_angle = np.full((H, W), -1.0, dtype=np.float32)
    # Muestreo logarítmico de distancias (precisión cerca, alcance largo lejos)
    pasos = [1, 2, 3, 5, 8, 12, 17, 24, 34, 48, 66, max_dist_px]
    for d in pasos:
        sx = np.clip(np.round(xs + dx_step * d).astype(np.int32), 0, W - 1)
        sy = np.clip(np.round(ys + dy_step * d).astype(np.int32), 0, H - 1)
        ang = (alt[sy, sx] - alt) / float(d)
        max_angle = np.maximum(max_angle, ang)
    # Penumbra solar suave (~4°)
    pen = np.tan(np.radians(4.5))
    return np.clip((tan_el - max_angle + pen * 0.5) / pen, 0.0, 1.0)


def main() -> None:
    z_path, mg_path, mm_path, out_prefix = sys.argv[1:5]
    m_px = float(sys.argv[5])
    exag_land = float(sys.argv[6]) if len(sys.argv) > 6 else 4.6
    exag_sea = float(sys.argv[7]) if len(sys.argv) > 7 else 2.9
    az_deg = float(sys.argv[8]) if len(sys.argv) > 8 else 315.0
    el_deg = float(sys.argv[9]) if len(sys.argv) > 9 else 26.0

    z_raw = np.load(z_path).astype(np.float32)
    mg = np.load(mg_path).astype(bool)
    mm = np.load(mm_path).astype(bool)

    z_gal = rellenar_panel(z_raw, mg)
    z_main = rellenar_panel(z_raw, mm)
    z_cont = np.where(mm, z_main, z_gal)

    g_land = gaussian_filter(np.maximum(z_cont, 0.0), 850.0 / m_px)
    z_land = np.where(z_cont > 0.0, np.maximum(g_land + 0.58 * (np.maximum(z_cont, 0.0) - g_land), 0.0), 0.0)
    z_land = np.where(mm & (z_land > 1200.0), 1200.0 + (z_land - 1200.0) * 0.52, z_land)

    z_sea = np.where(z_cont < 0.0, np.minimum(gaussian_filter(np.minimum(z_cont, 0.0), 0.85), 0.0), 0.0)
    alt = (z_land * exag_land - exag_sea * (np.abs(z_sea) / (1.0 + np.abs(z_sea) / 6500.0))) / m_px
    near = gaussian_filter((np.abs(z_cont) < 120.0).astype(np.float32), 1.5)
    alt = (1.0 - near) * alt + near * gaussian_filter(alt, 0.7)

    # Sombreado Lambertiano + sombra larga suave del noroeste (sol)
    dy, dx = np.gradient(alt)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)

    def lamb(az_d, el_d):
        az, el = np.radians(az_d), np.radians(el_d)
        return np.clip(np.sin(el) * np.cos(slope) + np.cos(el) * np.sin(slope) * np.cos(az - aspect), 0.0, 1.0)

    sh_nw = sombra_horizonte(alt, az_deg, el_deg, max_dist_px=80)
    # Suavizar ligeramente la sombra arrojada para evitar bandas en pendientes suaves
    sh_nw = gaussian_filter(sh_nw, 0.9)
    sol = lamb(az_deg, el_deg) * (0.28 + 0.72 * sh_nw)

    # Pase cielo: luz hemisférica suave + oclusión ambiental multiescala (SVF aproximado)
    sky_hemi = 0.5 * (1.0 + np.cos(slope))
    svf = np.zeros_like(alt)
    for az_i in (0, 45, 90, 135, 180, 225, 270, 315):
        svf += sombra_horizonte(alt, az_i, 42.0, max_dist_px=28)
    svf = gaussian_filter(svf / 8.0, 1.1)
    cielo = np.clip(sky_hemi * (0.45 + 0.55 * svf), 0.0, 1.0)

    # Guardar PNG lineal de 16 bits (mismo contrato que 02_relieve_blender.py)
    sol16 = np.clip(sol * 65535.0, 0, 65535).astype(np.uint16)
    cie16 = np.clip(cielo * 65535.0, 0, 65535).astype(np.uint16)
    Image.fromarray(sol16).save(out_prefix + "_sol.png")
    Image.fromarray(cie16).save(out_prefix + "_cielo.png")
    print(f"[analitico] OK {out_prefix} ({alt.shape[1]}x{alt.shape[0]})")


if __name__ == "__main__":
    main()
