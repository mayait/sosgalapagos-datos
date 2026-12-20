# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Hoja de prueba: todos los recortes con sus colores."""
import sys, json
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from taller import *
F = sys.argv[2:] or list(json.load(open(AQUI + "/figuras.json")))
L = Lamina(600, 100 * -(-len(F) // 6) , 84)
for i, n in enumerate(F):
    f = Image.open(f"{T}/planchas/{n}_forma.png").size
    a = min(88, 88 * f[0] / f[1])
    L.pega(n, 50 + i % 6 * 100, 50 + i // 6 * 100, a)
L.guarda(sys.argv[1])
