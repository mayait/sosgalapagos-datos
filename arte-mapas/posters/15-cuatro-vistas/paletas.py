# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Paletas minerales, recetas de degradado bokashi y metadatos de «15 · Cuatro vistas»."""

from __future__ import annotations

# Tinta común a toda la serie (encargo)
INDIGO_COMUN = "#2F4A63"
PAPEL_WASHI = "#F5F0E6"

# Recetas de bokashi (cielo y agua) y tinta de plancha clave por hora / serie.
# Cada parada bokashi es (fracción_vertical_0_a_1, hex_color) dentro de su banda.
RECETAS_V1 = {
    "01_alba": {
        "titulo": "Alba, León Dormido",
        "subtitulo": "San Cristóbal · I / IV",
        "lugar": "León Dormido, San Cristóbal",
        "horizonte": 0.678,
        "modo_cielo": "mar_abierto",
        "num_planchas": 10,
        "tinta_clave": "#25394D",
        "tinta_marco": "#344A5E",
        "bokashi_cielo": [
            (0.00, "#A9B9BF"),
            (0.28, "#D4CFC2"),
            (0.58, "#EAD7BE"),
            (0.84, "#E9C3AC"),
            (1.00, "#E5B7A0"),  # rosa alba del encargo
        ],
        "bokashi_agua": [
            (0.00, "#A7B2B5"),
            (0.18, "#C2B9AF"),
            (0.42, "#8EA1AB"),
            (0.75, "#5A7789"),
            (1.00, "#37536B"),  # hacia #2F4A63
        ],
        # Paleta guía para armonizar las tintas separadas de rocas y reflejos
        "armonizar_indigo": 0.12,
        "acento_hex": "#E5B7A0",
    },
    "02_mediodia": {
        "titulo": "Mediodía, Bartolomé",
        "subtitulo": "Isla Bartolomé · II / IV",
        "lugar": "Bartolomé y el Pináculo",
        "horizonte": 0.678,
        "modo_cielo": "mar_abierto",
        "num_planchas": 10,
        "tinta_clave": "#23394D",
        "tinta_marco": "#344A5E",
        "bokashi_cielo": [
            (0.00, "#6E9AA1"),
            (0.35, "#8EBAB4"),
            (0.68, "#BBD6CE"),
            (0.90, "#DFEAE2"),
            (1.00, "#EBEBE0"),
        ],
        "bokashi_agua": [
            (0.00, "#97C5BE"),
            (0.25, "#7FB3AC"),  # turquesa suave del encargo
            (0.58, "#5A8B92"),
            (0.84, "#3D6679"),
            (1.00, "#2F4A63"),
        ],
        "armonizar_indigo": 0.10,
        "acento_hex": "#7FB3AC",
    },
    "03_garua": {
        "titulo": "Garúa, Santa Cruz",
        "subtitulo": "Tierras altas · III / IV",
        "lugar": "Tierras altas de Santa Cruz",
        "horizonte": 0.678,
        "modo_cielo": "bosque_niebla",
        "num_planchas": 11,
        "tinta_clave": "#283D4E",
        "tinta_marco": "#384E5E",
        "bokashi_cielo": [
            (0.00, "#B8C5BE"),
            (0.32, "#CFD7CE"),
            (0.65, "#E4E5D9"),
            (0.88, "#D4DDD1"),
            (1.00, "#B6C4B5"),
        ],
        "bokashi_agua": [
            (0.00, "#B8C4B4"),
            (0.35, "#9DAE98"),
            (0.70, "#8B9C86"),  # verde gris del encargo
            (1.00, "#6E7F6B"),
        ],
        "armonizar_indigo": 0.10,
        "acento_hex": "#8B9C86",
    },
    "04_noche": {
        "titulo": "Noche, Fernandina",
        "subtitulo": "Costa de lava · IV / IV",
        "lugar": "Costa de lava de Fernandina",
        "horizonte": 0.678,
        "modo_cielo": "noche_luna",
        "num_planchas": 10,
        "tinta_clave": "#182838",
        "tinta_marco": "#2B4055",
        "bokashi_cielo": [
            (0.00, "#1D3247"),
            (0.35, "#274059"),
            (0.68, "#34506A"),
            (0.88, "#4B667D"),
            (1.00, "#6A8294"),
        ],
        "bokashi_agua": [
            (0.00, "#516A7E"),
            (0.28, "#354F67"),
            (0.62, "#253D54"),
            (1.00, "#192C3E"),
        ],
        "armonizar_indigo": 0.14,
        "acento_hex": "#B9C2C0",  # plata lunar del encargo
    },
}

# Versión 2: las MISMAS planchas de León Dormido re-entintadas en las cuatro horas (espíritu Yoshida).
# Cada paleta remapea las planchas de luminosidad (de más oscura=0 a más clara=1) y los degradados bokashi.
RECETAS_V2_HORAS = {
    "01_alba": {
        "titulo": "Alba, León Dormido",
        "subtitulo": "Mismas planchas · I / IV",
        "tinta_clave": "#25394D",
        "tinta_marco": "#344A5E",
        "bokashi_cielo": RECETAS_V1["01_alba"]["bokashi_cielo"],
        "bokashi_agua": RECETAS_V1["01_alba"]["bokashi_agua"],
        # None = conserva las tintas originales armonizadas del alba
        "mapa_roca": None,
        "mapa_reflejo": None,
        "halo_lunar": None,
    },
    "02_mediodia": {
        "titulo": "Mediodía, León Dormido",
        "subtitulo": "Mismas planchas · II / IV",
        "tinta_clave": "#223A4F",
        "tinta_marco": "#334D62",
        "bokashi_cielo": [
            (0.00, "#5B8E99"),
            (0.32, "#7FB3AC"),  # turquesa suave
            (0.66, "#B2D2CA"),
            (0.88, "#DCE8DF"),
            (1.00, "#EAECE2"),
        ],
        "bokashi_agua": [
            (0.00, "#9AC9C2"),
            (0.22, "#7FB3AC"),
            (0.55, "#50828D"),
            (0.82, "#396175"),
            (1.00, "#2B465E"),
        ],
        # Escala de tintas minerales (luminosidad baja -> alta) para re-entintar las mismas planchas
        "mapa_roca": [
            (0.00, "#2B4256"),
            (0.22, "#465C6B"),
            (0.45, "#747972"),
            (0.68, "#A89B84"),
            (0.86, "#CFC2A8"),
            (1.00, "#EAE0CC"),
        ],
        "mapa_reflejo": [
            (0.00, "#243D52"),
            (0.30, "#385B70"),
            (0.60, "#5C8995"),
            (0.85, "#8AB7B3"),
            (1.00, "#C7DDD6"),
        ],
        "halo_lunar": None,
    },
    "03_garua": {
        "titulo": "Garúa, León Dormido",
        "subtitulo": "Mismas planchas · III / IV",
        "tinta_clave": "#2C3E4A",
        "tinta_marco": "#455661",
        "bokashi_cielo": [
            (0.00, "#AAB7B2"),
            (0.32, "#C2CCC5"),
            (0.64, "#D7DDD6"),
            (0.86, "#DFE2DA"),
            (1.00, "#CCD4CB"),
        ],
        "bokashi_agua": [
            (0.00, "#C5CEC5"),
            (0.28, "#A8B6AA"),
            (0.60, "#8B9C86"),  # verde gris
            (0.84, "#677973"),
            (1.00, "#4B5F64"),
        ],
        "mapa_roca": [
            (0.00, "#3B4A4F"),
            (0.24, "#566664"),
            (0.48, "#77867C"),
            (0.72, "#97A596"),
            (0.90, "#BAC4B7"),
            (1.00, "#D7DDD3"),
        ],
        "mapa_reflejo": [
            (0.00, "#3D4E55"),
            (0.30, "#596D6B"),
            (0.60, "#7C8E84"),
            (0.85, "#A5B3A6"),
            (1.00, "#CBD3C9"),
        ],
        "halo_lunar": None,
    },
    "04_noche": {
        "titulo": "Noche, León Dormido",
        "subtitulo": "Mismas planchas · IV / IV",
        "tinta_clave": "#152536",
        "tinta_marco": "#263B50",
        "bokashi_cielo": [
            (0.00, "#192C40"),
            (0.30, "#243C54"),
            (0.62, "#324E69"),
            (0.84, "#4C677E"),
            (1.00, "#7A909E"),
        ],
        "bokashi_agua": [
            (0.00, "#637A8B"),
            (0.22, "#405B72"),
            (0.55, "#2A435B"),
            (0.82, "#1F354B"),
            (1.00, "#16283B"),
        ],
        "mapa_roca": [
            (0.00, "#1A2C3E"),
            (0.22, "#293F54"),
            (0.46, "#3F576C"),
            (0.70, "#677C8B"),
            (0.88, "#95A4AA"),
            (1.00, "#B9C2C0"),  # plata lunar
        ],
        "mapa_reflejo": [
            (0.00, "#152637"),
            (0.30, "#243B52"),
            (0.60, "#3E5870"),
            (0.85, "#738998"),
            (1.00, "#B9C2C0"),
        ],
        # Sutil luna llena y halo plateado impresos en el bloque de cielo nocturno
        "halo_lunar": {"cx": 0.72, "cy": 0.19, "r_luna": 0.042, "color_luna": "#E6EBE8", "color_halo": "#B9C2C0"},
    },
}

# Versión 3: Aizuri-e (índigo solo) sobre papel crema — escala monocroma en azules de Prusia / índigo #2F4A63.
AIZURI_ESCALA = [
    (0.00, "#182A3C"),
    (0.16, "#243B52"),
    (0.34, "#2F4A63"),  # índigo común del encargo
    (0.54, "#4E6E89"),
    (0.72, "#7A99B1"),
    (0.86, "#ABC1D2"),
    (0.95, "#D5E1E9"),
    (1.00, "#ECECE4"),
]

AIZURI_BOKASHI = {
    "01_alba": {
        "cielo": [(0.00, "#97B0C4"), (0.35, "#BDD0DE"), (0.72, "#DCE5EB"), (1.00, "#EAECE7")],
        "agua": [(0.00, "#B2C5D3"), (0.35, "#7897B0"), (0.72, "#466682"), (1.00, "#2B465F")],
    },
    "02_mediodia": {
        "cielo": [(0.00, "#6D8FA8"), (0.38, "#9BB7CA"), (0.75, "#CADAE3"), (1.00, "#E5ECEE")],
        "agua": [(0.00, "#99B5C7"), (0.35, "#6587A1"), (0.72, "#3E5D78"), (1.00, "#264057")],
    },
    "03_garua": {
        "cielo": [(0.00, "#A9BDCC"), (0.40, "#CAD6DF"), (0.75, "#E3E8EA"), (1.00, "#CED9E0")],
        "agua": [(0.00, "#B7C8D4"), (0.45, "#8AA4B8"), (0.80, "#607E97"), (1.00, "#415E77")],
    },
    "04_noche": {
        "cielo": [(0.00, "#182B3E"), (0.35, "#253E56"), (0.70, "#375570"), (1.00, "#5B7890")],
        "agua": [(0.00, "#4B6780"), (0.35, "#304B64"), (0.70, "#21384E"), (1.00, "#16283B")],
    },
}


def hex_a_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def interpolar_rampa(rampa: list[tuple[float, str]], t: float) -> tuple[float, float, float]:
    t = max(0.0, min(1.0, float(t)))
    for i in range(len(rampa) - 1):
        t0, c0 = rampa[i]
        t1, c1 = rampa[i + 1]
        if t <= t1 or i == len(rampa) - 2:
            f = 0.0 if t1 == t0 else max(0.0, min(1.0, (t - t0) / (t1 - t0)))
            rgb0 = hex_a_rgb(c0)
            rgb1 = hex_a_rgb(c1)
            return tuple(rgb0[k] * (1.0 - f) + rgb1[k] * f for k in range(3))
    return hex_a_rgb(rampa[-1][1])
