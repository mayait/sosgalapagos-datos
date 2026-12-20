# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Relieve 3D del cartel, renderizado con Blender (Cycles) sin ventana.

Lo lanza `cartel.py`:
    blender -b --factory-startup -P relieve_blender.py -- '<json>'

Recibe una rejilla de alturas en km de Blender (.npy, fila 0 al norte) que cubre
todo el recuadro del mapa: el mar es el plano z = 0 (el «papel») y la isla
protagonista sale de él como una maqueta, con su zócalo. Saca dos pases lineales
en PNG de 16 bits que `cartel.py` combina con las tintas planas:
  · «sol»:   solo el sol bajo, con sombras arrojadas suaves que caen sobre el mar;
  · «cielo»: solo la luz del cielo (oclusión: calderas, quebradas, pie de la isla).
Cámara ortográfica cenital: el relieve no se desplaza en planta, así que los
rótulos de la textura quedan en su sitio.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

p = json.loads(sys.argv[sys.argv.index("--") + 1])
z = np.load(p["z"]).astype(np.float32)          # km, fila 0 = norte
ny, nx = z.shape
ancho = float(p["ancho_km"])
alto = ancho * (ny - 1) / (nx - 1)

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene
esc.render.engine = "CYCLES"

# ---------- malla ----------
xs = np.linspace(-ancho / 2, ancho / 2, nx, dtype=np.float32)
ys = np.linspace(alto / 2, -alto / 2, ny, dtype=np.float32)
co = np.empty((ny, nx, 3), dtype=np.float32)
co[..., 0] = xs[None, :]
co[..., 1] = ys[:, None]
co[..., 2] = z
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
nodos = mat.node_tree.nodes
nodos.clear()
difuso = nodos.new("ShaderNodeBsdfDiffuse")
difuso.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
salida = nodos.new("ShaderNodeOutputMaterial")
mat.node_tree.links.new(difuso.outputs["BSDF"], salida.inputs["Surface"])
malla.materials.append(mat)

# ---------- cámara ortográfica cenital ----------
cam_d = bpy.data.cameras.new("cam")
cam_d.type = "ORTHO"
cam_d.ortho_scale = max(ancho, alto)
cam_d.clip_start = 0.1
cam_d.clip_end = 1000
cam = bpy.data.objects.new("cam", cam_d)
cam.location = (0, 0, 200)
esc.collection.objects.link(cam)
esc.camera = cam

# ---------- sol ----------
az = math.radians(float(p.get("azimut", 315)))      # de dónde viene la luz (0 = norte, 90 = este)
el = math.radians(float(p.get("elevacion", 30)))
hacia_sol = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
sol_d = bpy.data.lights.new("sol", "SUN")
sol_d.energy = 3.0
sol_d.angle = math.radians(float(p.get("disco", 4)))
sol = bpy.data.objects.new("sol", sol_d)
sol.rotation_euler = (-hacia_sol).to_track_quat("-Z", "Y").to_euler()
esc.collection.objects.link(sol)

mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
fondo = mundo.node_tree.nodes["Background"]
fondo.inputs["Color"].default_value = (1, 1, 1, 1)
esc.world = mundo

# ---------- render ----------
r = esc.render
r.resolution_x = int(p["px_x"])
r.resolution_y = int(p["px_y"])
r.resolution_percentage = 100
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "BW"
r.image_settings.color_depth = "16"
r.image_settings.compression = 30
esc.view_settings.view_transform = "Raw"
esc.view_settings.look = "None"
r.film_transparent = False

cy = esc.cycles
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    cy.device = "GPU"
except Exception as e:
    print("Sin GPU, se usa CPU:", e)
    cy.device = "CPU"
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
cy.max_bounces = 3
cy.diffuse_bounces = 2
cy.pixel_filter_type = "BLACKMAN_HARRIS"
cy.filter_width = 1.5


def pase(nombre, sol_on, cielo, muestras):
    sol_d.energy = 3.0 if sol_on else 0.0
    sol.hide_render = not sol_on
    fondo.inputs["Strength"].default_value = cielo
    cy.samples = muestras
    r.filepath = p["salida"].replace("{pase}", nombre)
    bpy.ops.render.render(write_still=True)
    print("PASE", nombre, r.filepath)


pase("sol", True, 0.0, int(p.get("muestras_sol", 48)))
pase("cielo", False, 0.8, int(p.get("muestras_cielo", 64)))
