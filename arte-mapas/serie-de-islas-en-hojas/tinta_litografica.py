# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Simulación física de tinta litográfica / plumilla sobre papel de algodón.

Transforma trazos vectoriales nítidos (curvas, costas, vías, retícula, tipografía) para que
se fundan visualmente con grabados históricos reales (como la carta 1375 de 1953):
  1. Micro-irregularidad orgánica de plumilla y grano del papel (desplazamiento 2D suave
     en dos escalas, sin deformar la geometría cartográfica).
  2. Capilaridad / ligera ganancia de tinta sobre papel húmedo (suavizado microscópico
     del borde + núcleo firme).
  3. Absorción irregular por la fibra del papel (modulación por el grano real del papel
     de 1953 y variación orgánica de carga de tinta).
  4. Mezcla por multiplicación pura (Multiply) en lugar de pegado opaco, con atenuación
     de curvas debajo de las etiquetas (como en el grabado real, sin halos digitales).
"""
import numpy as np
from scipy import ndimage as ndi


def campo_desplazamiento(h, w, escala_px=1.0, semilla=1953, amp_fino=0.26, amp_medio=0.40):
    """Genera un campo de micro-desplazamiento (dy, dx) suave en dos escalas espaciales."""
    rng = np.random.default_rng(semilla)
    # Trabajar a 1/2 resolución para suavidad y rapidez, luego interpolar
    sh, sw = max(16, h // 2), max(16, w // 2)
    s1 = max(1.2, 1.8 * escala_px)
    s2 = max(4.0, 6.5 * escala_px)

    def _ruido_2d(amp, sig):
        n = rng.standard_normal((sh, sw)).astype(np.float32)
        n = ndi.gaussian_filter(n, sigma=sig)
        n /= (np.std(n) + 1e-6)
        return n * (amp * escala_px)

    dy_s = _ruido_2d(amp_fino, s1) + _ruido_2d(amp_medio, s2)
    dx_s = _ruido_2d(amp_fino, s1) + _ruido_2d(amp_medio, s2)

    ys = np.linspace(0, sh - 1, h, dtype=np.float32)
    xs = np.linspace(0, sw - 1, w, dtype=np.float32)
    yy, xx = np.meshgrid(ys, xs, indexing="ij")
    dy = ndi.map_coordinates(dy_s, [yy, xx], order=1, mode="nearest")
    dx = ndi.map_coordinates(dx_s, [yy, xx], order=1, mode="nearest")
    return dy, dx


def mapa_densidad_tinta(h, w, papel_rgb, escala_px=1.0, semilla=1954, fuerza_fibra=0.11):
    """Calcula la modulación de densidad de tinta (presión de plumilla + diente fino del papel)."""
    rng = np.random.default_rng(semilla)
    # Variación lenta y sutil de carga de tinta a lo largo del trazo (0.88 .. 1.05)
    sh, sw = max(16, h // 4), max(16, w // 4)
    carga_s = ndi.gaussian_filter(rng.standard_normal((sh, sw)).astype(np.float32), sigma=max(2.5, 5.5 * escala_px))
    carga_s /= (np.std(carga_s) + 1e-6)
    ys = np.linspace(0, sh - 1, h, dtype=np.float32)
    xs = np.linspace(0, sw - 1, w, dtype=np.float32)
    carga = ndi.map_coordinates(carga_s, np.meshgrid(ys, xs, indexing="ij"), order=1, mode="nearest")
    carga = np.clip(0.96 + 0.06 * carga, 0.84, 1.06)

    # Diente fino del papel (de la muestra real de papel de 1953)
    lum_p = 0.30 * papel_rgb[..., 0] + 0.59 * papel_rgb[..., 1] + 0.11 * papel_rgb[..., 2]
    diente = lum_p - ndi.gaussian_filter(lum_p, sigma=max(1.4, 2.0 * escala_px))
    diente = diente / (np.std(diente) + 1e-6)
    # Micro-textura de fibra sin crear huecos sucios dentro de los trazos
    fibra = np.clip(1.0 + fuerza_fibra * diente, 0.82, 1.10)
    return np.clip(carga * fibra, 0.78, 1.08)


def aplicar_efecto_tinta_mascara(
    alpha,
    dy,
    dx,
    densidad,
    escala_px=1.0,
    sangrado=0.72,
    fuerza_bleed=0.28,
    ganancia=1.05,
    nucleo_sigma=0.38,
    mod_densidad=1.0,
):
    """Aplica micro-temblor, capilaridad y textura de papel a una máscara de tinta [0,1]."""
    h, w = alpha.shape
    yy, xx = np.meshgrid(np.arange(h, dtype=np.float32), np.arange(w, dtype=np.float32), indexing="ij")
    warped = ndi.map_coordinates(alpha, [yy + dy, xx + dx], order=1, mode="constant", cval=0.0)

    # Capilaridad: ligero sangrado en papel de algodón + núcleo suavizado ópticamente
    if sangrado > 0:
        bleed = ndi.gaussian_filter(warped, sigma=max(0.50, sangrado * escala_px))
        core = ndi.gaussian_filter(warped, sigma=max(0.25, nucleo_sigma * escala_px))
        comb = np.maximum(core, bleed * (0.48 + fuerza_bleed))
        comb = (1.0 - fuerza_bleed) * comb + fuerza_bleed * bleed
    else:
        comb = warped

    dens_eff = (1.0 - mod_densidad) + mod_densidad * densidad
    # La fibra afecta un poco más a los bordes del trazo que al centro saturado de tinta
    borde = np.clip(1.0 - comb * 0.55, 0.45, 1.0)
    dens_borde = 1.0 + (dens_eff - 1.0) * borde
    return np.clip(comb * dens_borde * ganancia, 0.0, 1.0)


def multiplicar_tinta(base_rgb, alpha_tinta, color_tinta_rgb, opacidad=1.0):
    """Mezcla física de pigmento sobre papel (Multiply + ligera opacidad cubriente del pigmento)."""
    a = np.clip(alpha_tinta * opacidad, 0.0, 1.0)[..., None]
    col = np.array(color_tinta_rgb, np.float32)[None, None, :]
    # Tinta real: 75 % multiplicación (respeta lavado de fondo) + 25 % pigmento cubriente
    mult = base_rgb * (1.0 - a + a * col)
    over = base_rgb * (1.0 - a) + col * a
    return np.clip(0.76 * mult + 0.24 * over, 0.0, 1.0)
