# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Parámetros comunes del mapa batimétrico de madera por capas (Art Galápagos).

Todas las medidas van en milímetros, a escala real de la pieza grande.
El origen (0, 0) es la esquina inferior izquierda del tablero y la «y» crece hacia arriba.
"""
import os
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
DESCARGAS = Path(os.environ.get("GEODATOS_DESCARGAS", RAIZ / "geodatos" / "descargas")) / "mapa-madera"
SALIDA = AQUI / "salida"

# ── La pieza ────────────────────────────────────────────────────────────────
GROSOR = 3.0                      # contrachapado de abedul de 3 mm
MARCO_EXT = (800.0, 600.0)        # medida final con marco
MARCO_CARA = 26.0                 # ancho visible del marco
MARCO_PESTANA = 6.0               # cuánto pisa el marco sobre el tablero
TABLERO = (760.0, 560.0)          # cada capa es un tablero de esta medida
MARGEN = 22.0                     # madera vista a izquierda, derecha y arriba
BANDA = 80.0                      # franja inferior del título (vista)

P = MARCO_PESTANA
VENTANA = (P + MARGEN, P + BANDA, TABLERO[0] - P - MARGEN, TABLERO[1] - P - MARGEN)  # x0, y0, x1, y1

# ── Proyección: plana (plate carrée) a 1:570 000. A ±1,6° del ecuador el error es < 0,04 %.
ESCALA = 570_000
MM_GRADO = 111_319.49 / ESCALA * 1000.0        # mm por grado
CENTRO = (-90.46, -0.40)                       # lon, lat del centro de la ventana

# Recuadro de Darwin y Wolf, a la misma escala
REC_VENTANA = (VENTANA[0], VENTANA[3] - 86.0, VENTANA[0] + 64.0, VENTANA[3])
REC_CENTRO = (-91.909, 1.530)
REC_LISTON = (7.0, 11.0)          # listón de madera a la derecha y debajo del recuadro

# Lóbulo de la rosa de los vientos (esquina suroeste)
ROSA_C = (VENTANA[0] + 44.0, VENTANA[1] + 44.0)
ROSA_R = 50.0

# ── Cortes de profundidad (m). 8 niveles de mar en 8 tableros + 1 de islas.
CORTES = [100, 250, 500, 1000, 1500, 2000, 3000]
# capa 1 = fondo (> 3000 m) … capa 8 = 0-100 m … capa 9 = islas y paspartú
N_CAPAS = len(CORTES) + 2
RANGOS = ["más de 3000 m", "2000 – 3000 m", "1500 – 2000 m", "1000 – 1500 m",
          "500 – 1000 m", "250 – 500 m", "100 – 250 m", "0 – 100 m", "tierra emergida"]
# Tinte de cada capa (sRGB). El de la capa 9 es la madera natural con barniz mate.
TINTES = ["#06164a", "#0a2f7c", "#0e4186", "#165ba6", "#2279c0", "#4096cc", "#6db3d6", "#9fd0df", None]
NOMBRE_TINTE = ["azul noche", "azul marino", "azul ultramar", "azul cobalto", "azul medio",
                "azul cielo", "celeste", "aguamarina claro", "natural (barniz mate)"]

# ── Tolerancias de fabricación
ANCHO_MIN = 1.5        # mm: nada cortado más fino que esto
ANILLO_COSTA = 1.2     # mm: escalón mínimo de la capa 8 alrededor de cada isla
ESCALON_MIN = 0.5      # mm: escalón mínimo visible entre capas de mar
PIEZA_MIN = 10.0       # mm²: una pieza suelta más pequeña se descarta
HUECO_MIN = 6.0        # mm²: un hueco más pequeño se rellena
PASADOR = 3.0          # mm: diámetro de los pasadores de registro
PX = 0.2               # mm por píxel de la rejilla de trabajo (≈ 114 m, como la batimetría)


def geo_a_mm(lon, lat, ventana=VENTANA, centro=CENTRO):
    cx = (ventana[0] + ventana[2]) / 2
    cy = (ventana[1] + ventana[3]) / 2
    return cx + (lon - centro[0]) * MM_GRADO, cy + (lat - centro[1]) * MM_GRADO


def mm_a_geo(x, y, ventana=VENTANA, centro=CENTRO):
    cx = (ventana[0] + ventana[2]) / 2
    cy = (ventana[1] + ventana[3]) / 2
    return centro[0] + (x - cx) / MM_GRADO, centro[1] + (y - cy) / MM_GRADO


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
