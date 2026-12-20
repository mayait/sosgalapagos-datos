# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE del repositorio): puede reutilizarse dando crédito.
"""Configuración común: rutas, encuadres, clases de cobertura y paletas.

Las rutas de datos se pueden cambiar con variables de entorno (ver LEEME.md):
  TG_COPERNICUS  carpeta con las teselas Copernicus GLO-30 (Copernicus_DSM_COG_10_*.tif)
  TG_GMRT        carpeta con teselas GMRT de 1° (gmrt_<lon>_<lat>.tif)
"""
import os
import pathlib

AQUI = pathlib.Path(__file__).resolve().parent
PIEZA = AQUI.parent
DATOS = PIEZA / "datos"            # no va a git
SALIDA = PIEZA / "salida"          # no va a git
WS = pathlib.Path.home() / "orca" / "workspaces" / "sosgalapagos-datos"
COPERNICUS = pathlib.Path(os.environ.get("TG_COPERNICUS", WS / "seadevil/geodatos/descargas/laminas/dem"))
GMRT = pathlib.Path(os.environ.get("TG_GMRT", WS / "volute/geodatos/descargas/arte/gmrt"))

# Encuadres: límites en grados (oeste, sur, este, norte) y tamaño del raster del mapa (px, lado largo).
ENCUADRES = {
    "archipielago": dict(lim=(-91.78, -1.46, -89.16, 0.66), px=2300),
    "isabela": dict(lim=(-91.70, -1.08, -90.74, 0.20), px=2350),
}

# ESA WorldCover v200 (2021). Códigos → nombre en la leyenda (redacción propia, honesta con la clase).
CLASES = [
    # código, clave, texto de leyenda (líneas)
    (60, "lava", ["Lava y roca desnuda", "o con vegetación rala"]),
    (20, "matorral", ["Matorral", "(zona árida y de transición)"]),
    (10, "bosque", ["Bosque", "(zona húmeda)"]),
    (30, "pastizal", ["Pastizal y pampa", "(incluye potreros)"]),
    (40, "cultivo", ["Cultivos"]),
    (50, "poblado", ["Poblados y construcciones"]),
    (95, "manglar", ["Manglar"]),
    (90, "humedal", ["Humedal herbáceo"]),
    (80, "agua", ["Lagunas y agua dulce", "o salobre interior"]),
]
CODIGOS = [c for c, _, _ in CLASES]

# Paletas: tinta de cada clase (RGB), papel, tinta de línea y mar.
PALETAS = {
    # fiel a la litografía antigua: tintas planas vivas pero algo apagadas por el papel
    "litografia": dict(
        papel=(236, 226, 205), mar=(236, 226, 205), tinta=(52, 40, 36), linea=(70, 48, 42),
        lava=(140, 84, 112), matorral=(214, 150, 86), bosque=(150, 168, 92), pastizal=(226, 196, 74),
        cultivo=(206, 112, 78), poblado=(190, 40, 40), manglar=(86, 132, 120), humedal=(130, 170, 170),
        agua=(118, 156, 196), sombra=(92, 70, 60)),
    # propia y atrevida: lava casi negra con violeta, naranjas de cadmio, verde loro
    "atrevida": dict(
        papel=(242, 236, 222), mar=(242, 236, 222), tinta=(28, 24, 30), linea=(30, 22, 34),
        lava=(78, 56, 96), matorral=(236, 120, 40), bosque=(40, 150, 110), pastizal=(250, 206, 40),
        cultivo=(232, 70, 110), poblado=(214, 20, 40), manglar=(0, 120, 130), humedal=(90, 190, 200),
        agua=(30, 110, 200), sombra=(40, 34, 70)),
}

# Volcanes (Global Volcanism Program, Smithsonian): nombre corregido y año de la última erupción.
NOMBRES_GVP = {
    "Negra, Sierra": "Sierra Negra", "Azul, Cerro": "Cerro Azul", "San Cristobal": "San Cristóbal",
}

# Perfil topográfico al pie: de Fernandina a San Cristóbal (lon, lat), pasando por Isabela y Santa Cruz.
PERFIL = [(-91.80, -0.355), (-91.55, -0.370), (-91.12, -0.430), (-90.33, -0.620), (-89.47, -0.870), (-89.20, -0.940)]
PERFIL_NOMBRES = [(-91.55, -0.370, "Fernandina"), (-91.12, -0.430, "V. Alcedo"),
                  (-90.33, -0.620, "Santa Cruz"), (-89.47, -0.870, "San Cristóbal")]
