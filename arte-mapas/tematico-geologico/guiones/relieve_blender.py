# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE del repositorio): puede reutilizarse dando crédito.
"""Pasada de sombreado en Blender (Cycles): un plano blanco desplazado por el relieve, cámara ortográfica
cenital y sol bajo. Sale un PNG de 16 bits en gris (luz y sombras arrojadas) que luego multiplica
a las tintas (componer.py). Una sola pasada sirve para todas las paletas.

Uso:
  nice blender -b -P guiones/relieve_blender.py -- <encuadre> --exag 5 --elev 22 --azim 315 \
      [--escalon 25] [--recorte x0 y0 x1 y1] [--reduce 1] [--muestras 24] [--salida archivo.png]
"""
import argparse
import math
import pathlib
import sys

import bpy
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
SALIDA = AQUI.parent / "salida"

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("encuadre")
ap.add_argument("--bumping", type=float, default=0.5, help="resolution bumping (Patterson): peso del detalle")
ap.add_argument("--exag", type=float, default=5.0, help="exageración vertical")
ap.add_argument("--elev", type=float, default=22.0, help="altura del sol (grados)")
ap.add_argument("--azim", type=float, default=315.0, help="acimut del sol (grados desde el norte)")
ap.add_argument("--escalon", type=float, default=25.0, help="escalón de costa (m reales, antes de exagerar)")
ap.add_argument("--blando", type=float, default=3.0, help="tamaño angular del sol (grados): sombras suaves")
ap.add_argument("--recorte", type=int, nargs=4, default=None)
ap.add_argument("--reduce", type=int, default=1, help="paso de la malla en píxeles de la rejilla")
ap.add_argument("--muestras", type=int, default=24)
ap.add_argument("--salida", default=None)
a = ap.parse_args(argv)

# ── datos ──
d = np.load(SALIDA / a.encuadre / "rejilla.npz")
dem, tierra, paso = d["dem"], d["tierra"], float(d["paso"])
if a.recorte:
    x0, y0, x1, y1 = a.recorte
    dem, tierra = dem[y0:y1, x0:x1], tierra[y0:y1, x0:x1]
H, W = dem.shape
km_px = paso * 111.32
if a.bumping < 1:  # z = g + b·(z − g), g gaussiano de σ = 1,2 km (receta del banco de relieve)
    # gaussiano por FFT (el Python de Blender no trae scipy)
    sig = 1.2 / km_px
    fy = np.fft.fftfreq(dem.shape[0])[:, None]
    fx = np.fft.rfftfreq(dem.shape[1])[None, :]
    g = np.fft.irfft2(np.fft.rfft2(dem) * np.exp(-2 * (np.pi * sig) ** 2 * (fx ** 2 + fy ** 2)), s=dem.shape)
    dem = np.where(tierra, np.maximum(g + a.bumping * (dem - g), 0), 0)
r = a.reduce
z = (dem[::r, ::r] / 1000.0) * a.exag + tierra[::r, ::r] * (a.escalon / 1000.0) * a.exag
h, w = z.shape
ancho, alto = W * km_px, H * km_px

# ── malla (fila 0 = norte) ──
xs = (np.arange(w) * r + r / 2) * km_px - ancho / 2
ys = alto / 2 - (np.arange(h) * r + r / 2) * km_px
X, Y = np.meshgrid(xs, ys)
co = np.stack([X, Y, z], -1).reshape(-1, 3).astype(np.float32)
ii = np.arange(h * w).reshape(h, w)
quads = np.stack([ii[1:, :-1], ii[1:, 1:], ii[:-1, 1:], ii[:-1, :-1]], -1).reshape(-1, 4)

bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("relieve")
me.vertices.add(len(co))
me.vertices.foreach_set("co", co.ravel())
me.loops.add(quads.size)
me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
me.polygons.add(len(quads))
me.polygons.foreach_set("loop_start", (np.arange(len(quads)) * 4).astype(np.int32))
me.update(calc_edges=True)
me.polygons.foreach_set("use_smooth", np.ones(len(quads), bool))
ob = bpy.data.objects.new("relieve", me)
bpy.context.scene.collection.objects.link(ob)

# suelo de papel: un plano grande a cota 0 (bajo el mar de la malla) para recoger las sombras fuera del marco
bpy.ops.mesh.primitive_plane_add(size=max(ancho, alto) * 3, location=(0, 0, -0.0005))

mat = bpy.data.materials.new("yeso")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (1, 1, 1, 1)
bsdf.inputs["Roughness"].default_value = 1.0
for k in ("Specular IOR Level", "Specular"):
    if k in bsdf.inputs:
        bsdf.inputs[k].default_value = 0.0
for o in bpy.context.scene.objects:
    if o.type == "MESH":
        o.data.materials.append(mat)

# ── sol y cielo ──
sol = bpy.data.lights.new("sol", "SUN")
sol.energy = 0.8
sol.angle = math.radians(a.blando)
so = bpy.data.objects.new("sol", sol)
so.rotation_euler = (math.radians(90 - a.elev), 0, math.radians(180 - a.azim))
bpy.context.scene.collection.objects.link(so)
mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.12
bpy.context.scene.world = mundo

# ── cámara ortográfica cenital ──
cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam.ortho_scale = max(ancho, alto)
cam.clip_end = 1000
co_ = bpy.data.objects.new("cam", cam)
co_.location = (0, 0, 100)
bpy.context.scene.collection.objects.link(co_)
esc = bpy.context.scene
esc.camera = co_
esc.render.resolution_x, esc.render.resolution_y = W, H
esc.render.resolution_percentage = 100
esc.render.engine = "CYCLES"
esc.cycles.samples = a.muestras
esc.cycles.use_denoising = True
esc.cycles.max_bounces = 2
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for dv in prefs.devices:
        dv.use = True
    esc.cycles.device = "GPU"
except Exception as ex:  # sin GPU: CPU
    print("sin GPU:", ex)
esc.view_settings.view_transform = "Raw"
esc.view_settings.look = "None"
esc.render.image_settings.file_format = "PNG"
esc.render.image_settings.color_mode = "BW"
esc.render.image_settings.color_depth = "16"
base = pathlib.Path(a.salida) if a.salida else SALIDA / a.encuadre / f"luz_x{a.exag:g}_e{a.elev:g}"
fondo = mundo.node_tree.nodes["Background"].inputs["Strength"]
for pase in ("sol", "cielo"):   # dos pases en gris lineal: sol solo y cielo blanco solo
    sol.energy = 0.8 if pase == "sol" else 0.0
    fondo.default_value = 0.0 if pase == "sol" else 0.8
    so.hide_render = pase != "sol"
    out = base.parent / f"{base.name}_{pase}.png"
    esc.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print("escrito", out)
