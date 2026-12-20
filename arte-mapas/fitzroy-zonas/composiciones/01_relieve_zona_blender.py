# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Composiciones de FitzRoy · paso 1: render de luz de alta resolución en Blender (Cycles) para una zona.

Reutiliza las alturas ya ajustadas a la costa de 1841 (alturas2.npz, rejilla de ~25 m, 2 celdas por px del
escaneo) y renderiza solo la ventana de la zona pedida (sin desperdiciar tiempo en el resto de la hoja).
Guarda luz_sol.npy y luz_cielo.npy en la carpeta de intermedios propia, sin tocar el directorio fuente.

Uso:
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender \
      -b -t 8 --factory-startup -P arte-mapas/fitzroy-zonas/composiciones/01_relieve_zona_blender.py -- \
      '{"nombre":"fernandina_closeup","caja":[150,3950,1500,5200],"escala":2.0,"paso":1,"suaviza_m":70,"sol_altura":17,"sol_tamano":8,"exag":5.5,"muestras":140}'
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
FUENTE_DEF = os.environ.get(
    "HOJA_ANTIGUA_DIR",
    os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/hoja-antigua",
)
OUT_BASE = os.environ.get(
    "COMPOSICIONES_WORK",
    os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua", "composiciones"),
)

p = {
    "nombre": "zona",
    "caja": [150, 3950, 1500, 5200],
    "escala": 2.0,
    "paso": 1,
    "factor": 2,
    "exag": 5.5,
    "bump": 0.55,
    "bump_km": 1.0,
    "suaviza_m": 70.0,
    "sol_acimut": 315.0,
    "sol_altura": 17.0,
    "sol_tamano": 8.0,
    "muestras": 140,
}
if "--" in sys.argv:
    p.update(json.loads(sys.argv[sys.argv.index("--") + 1]))

D1841 = os.path.join(FUENTE_DEF, "1841")
aj = json.load(open(os.path.join(D1841, "ajuste.json"), encoding="utf-8"))
F = int(p["factor"])
alt = np.load(os.path.join(D1841, f"alturas{F}.npz" if F > 1 else "alturas.npz"))
x0, y0, x1, y1 = [float(v) for v in p["caja"]]
mpp = aj["m_por_px"]
U = 0.001

out_dir = os.path.join(OUT_BASE, "luz", p["nombre"])
os.makedirs(out_dir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene

arcilla = bpy.data.materials.new("arcilla")
arcilla.use_nodes = True
bsdf = arcilla.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
bsdf.inputs["Roughness"].default_value = 1.0
for nombre in ("Specular IOR Level", "Specular"):
    if nombre in bsdf.inputs:
        bsdf.inputs[nombre].default_value = 0.0


def gauss(z, sigma):
    m = int(3 * sigma) + 1
    zz = np.pad(z, m)
    fy = np.fft.fftfreq(zz.shape[0])[:, None]
    fx = np.fft.rfftfreq(zz.shape[1])[None, :]
    filtro = np.exp(-2 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(zz) * filtro, s=zz.shape)[m:-m, m:-m].astype(np.float32)


def malla(nombre, xs, ys, z, solo_tierra=True):
    ny, nx = z.shape
    X, Y = np.meshgrid(xs, ys)
    v = np.stack([X * U, -Y * U, z * U], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange((ny - 1) * (nx - 1))
    a = i + i // (nx - 1)
    caras = np.stack([a, a + nx, a + nx + 1, a + 1], -1).astype(np.int32)
    if solo_tierra:
        zc = z.ravel()[caras]
        caras = caras[(zc > 0).any(1)]
    if len(caras) == 0:
        return None
    me = bpy.data.meshes.new(nombre)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(caras.size)
    me.loops.foreach_set("vertex_index", caras.ravel())
    me.polygons.add(len(caras))
    me.polygons.foreach_set("loop_start", np.arange(0, caras.size, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(caras), 4, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(caras), bool))
    me.update()
    me.validate()
    ob = bpy.data.objects.new(nombre, me)
    esc.collection.objects.link(ob)
    me.materials.append(arcilla)
    return ob


# Plano base de la hoja
mg_hoja = 2000.0
malla(
    "hoja",
    np.array([x0 - mg_hoja, x1 + mg_hoja]),
    np.array([y0 - mg_hoja, y1 + mg_hoja]),
    np.full((2, 2), -0.03, np.float32),
    solo_tierra=False,
)

# Margen generoso en px del escaneo para incluir montañas al noroeste que arrojen sombra hacia la caja
mg_sombra = 650.0
paso = int(p["paso"])
n_v = 0
for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
    if xb < x0 - mg_sombra or xa > x1 + mg_sombra or yb < y0 - mg_sombra or ya > y1 + mg_sombra:
        continue
    z = alt[f"z{k}"].astype(np.float32)
    if min(z.shape) < 2 * paso + 2:
        continue
    if p["suaviza_m"] > 0:
        z = np.where(z > 0, np.maximum(gauss(z, p["suaviza_m"] / mpp * F), 0.01), 0)
    if p["bump"] < 1:
        g = gauss(z, p["bump_km"] * 1000 / mpp * F)
        z = np.where(z > 0, g + p["bump"] * (z - g), 0)
    # Recortar parche al entorno relevante si es muy grande
    ix0 = max(0, int((x0 - mg_sombra - xa) * F))
    ix1 = min(z.shape[1], int((x1 + mg_sombra - xa) * F) + 1)
    iy0 = max(0, int((y0 - mg_sombra - ya) * F))
    iy1 = min(z.shape[0], int((y1 + mg_sombra - ya) * F) + 1)
    z = z[iy0:iy1:paso, ix0:ix1:paso] / mpp * p["exag"]
    if min(z.shape) < 3:
        continue
    z[0, :] = z[-1, :] = z[:, 0] = z[:, -1] = 0
    d = (0.5 / F - 0.5) if F > 1 else 0.0
    xs = xa + d + (ix0 + np.arange(z.shape[1]) * paso) / F
    ys = ya + d + (iy0 + np.arange(z.shape[0]) * paso) / F
    malla(f"isla{k}", xs, ys, z)
    n_v += z.size
print(f"malla zona {p['nombre']}: {n_v / 1e6:.2f} M de vértices", flush=True)

ancho, alto = (x1 - x0) * U, (y1 - y0) * U
cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam.ortho_scale = max(ancho, alto)
cam.clip_start, cam.clip_end = 0.1, 100
oc = bpy.data.objects.new("cam", cam)
oc.location = ((x0 + x1) / 2 * U, -(y0 + y1) / 2 * U, 20)
esc.collection.objects.link(oc)
esc.camera = oc
esc.render.resolution_x = round((x1 - x0) * p["escala"])
esc.render.resolution_y = round((y1 - y0) * p["escala"])
esc.render.resolution_percentage = 100

sol = bpy.data.lights.new("sol", "SUN")
sol.angle = math.radians(p["sol_tamano"])
os_ = bpy.data.objects.new("sol", sol)
az, el = math.radians(p["sol_acimut"]), math.radians(p["sol_altura"])
hacia_sol = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
os_.rotation_euler = hacia_sol.to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(os_)
mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
fondo = mundo.node_tree.nodes["Background"]
fondo.inputs["Color"].default_value = (1, 1, 1, 1)
esc.world = mundo

esc.render.engine = "CYCLES"
cy = esc.cycles
cy.samples = int(p["muestras"])
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
cy.max_bounces = 2
cy.diffuse_bounces = 1
cy.device = "CPU"
esc.view_settings.view_transform = "Raw"
esc.render.image_settings.file_format = "OPEN_EXR"
esc.render.image_settings.color_depth = "32"


def a_npy(exr):
    im = bpy.data.images.load(exr)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)[::-1, :, 0].copy()
    bpy.data.images.remove(im)
    os.remove(exr)
    return a


planos = {}
for pase, e_sol, e_cielo in (("sol", 3.0, 0.0), ("cielo", 0.0, 1.0)):
    sol.energy = e_sol
    fondo.inputs["Strength"].default_value = e_cielo
    esc.render.filepath = os.path.join(out_dir, f"tmp_{pase}.exr")
    bpy.ops.render.render(write_still=True)
    a = a_npy(esc.render.filepath)
    np.save(os.path.join(out_dir, f"luz_{pase}.npy"), a.astype(np.float16))
    planos[pase] = float(np.percentile(a, 75))
    print(f"listo {p['nombre']} {pase}: {a.shape}", flush=True)

meta = dict(p)
meta["ancho_px"] = esc.render.resolution_x
meta["alto_px"] = esc.render.resolution_y
meta["planos"] = planos
with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
    json.dump(meta, f, indent=2)
print("guardado en:", out_dir, flush=True)
