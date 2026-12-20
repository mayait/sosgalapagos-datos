# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Relieve continuo de tierra y fondo marino, renderizado con Blender (Cycles) sin ventana.

Lo lanza `batimetrico.py`:
    blender -b --factory-startup -P batimetrico_blender.py -- '<json>'

Recibe una rejilla de alturas (.npy, metros, fila 0 al norte), la convierte en una sola
malla y la mira desde arriba con cámara ortográfica. Saca dos pases lineales (.npy, 0–1):
  · «sol»:   solo el sol rasante del noroeste, con sombras arrojadas largas;
  · «cielo»: solo la luz del cielo (oclusión: cráteres, cañones y pies de escarpe).
`batimetrico.py` los combina con las tintas.
"""
import json
import math
import sys

import bpy
import numpy as np

p = json.loads(sys.argv[sys.argv.index("--") + 1])
z = np.load(p["z"]).astype(np.float32)
ny, nx = z.shape
ancho = float(p["ancho_km"])                     # unidades de Blender = km
alto = ancho * ny / nx
exag = float(p["exageracion"])

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene
esc.render.engine = "CYCLES"

# ---------- malla ----------
xs = (np.arange(nx, dtype=np.float32) + 0.5) / nx * ancho - ancho / 2
ys = alto / 2 - (np.arange(ny, dtype=np.float32) + 0.5) / ny * alto
co = np.empty((ny, nx, 3), dtype=np.float32)
co[..., 0] = xs[None, :]
co[..., 1] = ys[:, None]
co[..., 2] = z * (exag / 1000.0)
idx = np.arange(ny * nx, dtype=np.int32).reshape(ny, nx)
quads = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], axis=-1).reshape(-1)
nq = (ny - 1) * (nx - 1)
malla = bpy.data.meshes.new("relieve")
malla.vertices.add(ny * nx)
malla.vertices.foreach_set("co", co.reshape(-1))
malla.loops.add(nq * 4)
malla.loops.foreach_set("vertex_index", quads)
malla.polygons.add(nq)
malla.polygons.foreach_set("loop_start", np.arange(0, nq * 4, 4, dtype=np.int32))
malla.polygons.foreach_set("loop_total", np.full(nq, 4, dtype=np.int32))
malla.polygons.foreach_set("use_smooth", np.ones(nq, dtype=bool))
malla.update(calc_edges=True)
del co, quads, idx
obj = bpy.data.objects.new("relieve", malla)
esc.collection.objects.link(obj)

mat = bpy.data.materials.new("yeso")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
dif.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
sal = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(dif.outputs["BSDF"], sal.inputs["Surface"])
malla.materials.append(mat)

# ---------- cámara cenital ----------
cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam.ortho_scale = max(ancho, alto)
cam.clip_start, cam.clip_end = 0.1, 2000
ocam = bpy.data.objects.new("cam", cam)
ocam.location = (0, 0, 500)
esc.collection.objects.link(ocam)
esc.camera = ocam

# ---------- luces ----------
sol = bpy.data.lights.new("sol", "SUN")
sol.energy = 3.0
sol.angle = math.radians(float(p.get("sol_blando", 4.0)))
osol = bpy.data.objects.new("sol", sol)
az = math.radians(float(p.get("sol_azimut", 315.0)))     # de dónde viene, desde el norte y en sentido horario
el = math.radians(float(p.get("sol_altura", 22.0)))
# El sol mira hacia −Z local; se orienta con el vector hacia el sol
d = (math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))
from mathutils import Vector
osol.rotation_euler = Vector(d).to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(osol)

mundo = bpy.data.worlds.new("mundo")
mundo.use_nodes = True
fondo = mundo.node_tree.nodes["Background"]
esc.world = mundo

# ---------- render ----------
r = esc.render
r.resolution_x = int(p["px_x"])
r.resolution_y = int(round(p["px_x"] * ny / nx))
r.resolution_percentage = 100
r.image_settings.file_format = "OPEN_EXR"
r.image_settings.color_mode = "RGB"
r.image_settings.color_depth = "32"
r.film_transparent = False
c = esc.cycles
c.samples = int(p.get("muestras", 96))
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.01
c.use_denoising = True
c.max_bounces = 3
c.diffuse_bounces = 2
c.pixel_filter_type = "BLACKMAN_HARRIS"
c.filter_width = 1.5
esc.view_settings.view_transform = "Raw"
try:   # GPU (Metal) si hay
    pref = bpy.context.preferences.addons["cycles"].preferences
    pref.compute_device_type = "METAL"
    pref.get_devices()
    for dv in pref.devices:
        dv.use = True
    c.device = "GPU" if p.get("gpu", True) else "CPU"
except Exception as e:
    print("sin GPU:", e)


def pase(nombre, energia_sol, cielo):
    sol.energy = energia_sol
    fondo.inputs["Color"].default_value = (1, 1, 1, 1)
    fondo.inputs["Strength"].default_value = cielo
    ruta = p["salida"] + f"_{nombre}.exr"
    r.filepath = ruta
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(ruta)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    np.save(p["salida"] + f"_{nombre}.npy", px.reshape(h, w, 4)[::-1, :, 0].astype(np.float32))
    bpy.data.images.remove(im)


pase("sol", 3.0, 0.0)
pase("cielo", 0.0, 1.0)
print("LISTO")
