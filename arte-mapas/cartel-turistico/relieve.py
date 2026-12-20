# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Prepara la rejilla de la isla protagonista, llama a Blender y devuelve la luz.

La luz sale normalizada: 1 = papel plano al sol; < 1 sombra; > 1 ladera de cara al sol.
"""
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

import terreno

AQUI = Path(__file__).resolve().parent
TRABAJO = AQUI / "trabajo"
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
# Un solo Blender a la vez en la máquina compartida: se hace cola con un candado común.
CANDADO = os.environ.get("CANDADO", "/tmp/art-galapagos-blender.lock")


def rejilla(marco, semillas, exag, zocalo_km, nx, bumping=0.5):
    """Alturas en km de Blender (fila 0 al norte) en una rejilla nx × ny sobre el recuadro."""
    ny = round(nx * marco.H / marco.W)
    z = terreno.dem(marco, nx, ny)
    # «resolution bumping» (Patterson) al 50 %: el DSM de 30 m es casi todo rugosidad de lava y
    # bosque; se atenúa la mitad del detalle fino frente a la forma general (σ = 1,2 km).
    paso_km = marco.ancho_km / (nx - 1)
    g = ndi.gaussian_filter(z, 1.2 / paso_km)
    z = g + bumping * (z - g)
    isla = terreno.mascara(terreno.elegir(semillas), marco, nx, ny)
    isla = ndi.gaussian_filter(isla, 0.6)
    return (isla * (z * exag / 1000.0 + zocalo_km)).astype(np.float32), z, isla


def moda(a):
    h, b = np.histogram(a, bins=4000, range=(0, max(1e-6, float(a.max()))))
    i = int(h.argmax())
    return float((b[i] + b[i + 1]) / 2)


def luz(nombre, marco, semillas, isla, exag=4.0, zocalo_km=0.25, azimut=315, elevacion=25,
        disco=3, malla=1.25, muestras=(64, 96), bumping=0.5, pesos=(0.65, 0.35), tono=(0.14, 0.64, 1.04)):
    """Render (con caché) y mezcla de los pases, a la escala del recuadro.

    isla: máscara 0–1 de la protagonista en el recuadro. En el mar la luz se normaliza con el papel
    plano (1 = sin sombra). En tierra se sigue la receta del banco de relieve: cada pase dividido por
    su mediana en tierra, mezcla 65/35 y curva de tono por percentiles (5 → 0,14, 50 → 0,64, 95 → 1,04).
    """
    px_x, px_y = marco.W, marco.H
    nx = round(px_x * malla)
    clave = json.dumps([nombre, marco.lon0, marco.lon1, marco.lat1, marco.W, marco.H, semillas, exag,
                        zocalo_km, azimut, elevacion, disco, px_x, nx, muestras, bumping])
    h = hashlib.sha1(clave.encode()).hexdigest()[:10]
    d = TRABAJO / "render" / f"{nombre}-{h}"
    sol, cielo = d / "sol.png", d / "cielo.png"
    if not (sol.exists() and cielo.exists()):
        d.mkdir(parents=True, exist_ok=True)
        z, _, _ = rejilla(marco, semillas, exag, zocalo_km, nx, bumping)
        np.save(d / "z.npy", z)
        del z
        p = {"z": str(d / "z.npy"), "ancho_km": marco.ancho_km, "px_x": px_x, "px_y": px_y,
             "azimut": azimut, "elevacion": elevacion, "disco": disco,
             "muestras_sol": muestras[0], "muestras_cielo": muestras[1], "salida": str(d / "{pase}.png")}
        (d / "parametros.json").write_text(json.dumps(dict(p, exageracion=exag, zocalo_km=zocalo_km,
                                                           bumping=bumping, malla_nx=nx), indent=1))
        orden = ["/usr/bin/lockf", "-k", CANDADO, "nice", "-n", "10", BLENDER, "-b", "-t", "4",
                 "--factory-startup", "-P", str(AQUI / "relieve_blender.py"), "--", json.dumps(p)]
        res = subprocess.run(orden, capture_output=True, text=True)
        (d / "blender.log").write_text(res.stdout + res.stderr)
        if res.returncode:
            raise SystemExit(f"Blender falló; ver {d / 'blender.log'}")
        (d / "z.npy").unlink()
    s = np.asarray(Image.open(sol), dtype=np.float32) / 65535
    c = np.asarray(Image.open(cielo), dtype=np.float32) / 65535
    if s.ndim == 3:
        s, c = s[..., 0], c[..., 0]
    mar = 0.72 * s / moda(s) + 0.28 * c / moda(c)
    t = isla > 0.5
    Lt = pesos[0] * s / np.median(s[t]) + pesos[1] * c / np.median(c[t])
    q = np.percentile(Lt[t], [5, 50, 95])
    Lt = np.interp(Lt, q, tono, left=None, right=None)
    # extrapolación lineal fuera de los percentiles (np.interp satura)
    lo, hi = Lt < tono[0], Lt > tono[2]
    Lraw = pesos[0] * s / np.median(s[t]) + pesos[1] * c / np.median(c[t])
    Lt = np.where(Lraw < q[0], tono[0] + (Lraw - q[0]) * (tono[1] - tono[0]) / (q[1] - q[0]), Lt)
    Lt = np.where(Lraw > q[2], tono[2] + (Lraw - q[2]) * (tono[2] - tono[1]) / (q[2] - q[1]), Lt)
    del lo, hi
    m = np.clip(isla, 0, 1)
    return m * np.clip(Lt, 0.03, None) + (1 - m) * np.minimum(mar, 1.0)
