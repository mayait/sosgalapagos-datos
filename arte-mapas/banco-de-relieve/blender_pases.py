# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Pases de luz de un relieve, con Blender Cycles y sin ventana.

    blender -b --factory-startup -P blender_pases.py -- trabajos.json

trabajos.json = {"meta": {...de prep.py...}, "trabajos": [ {...}, ... ]}
Cada trabajo:
  z       .npy con alturas en metros (fila 0 = norte), con el margen de prep.py
  exag    exageración vertical
  pase    "sol" (solo el sol) o "cielo" (solo luz de cielo = oclusión ambiental)
  az, el  de dónde viene el sol: azimut (0 = N, 315 = NO) y altura en grados
  disco   diámetro aparente del sol en grados (0,5 = sombra dura; 10+ = blanda)
  px      píxeles del lado largo
  muestras
  salida  PNG de 16 bits, lineal (sin curva de tono)

La malla se construye una vez y solo se reescriben sus alturas si cambian.
La cámara es ortográfica y cenital y encuadra solo el área visible: el margen
queda fuera del cuadro para que las sombras largas entren desde afuera.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

cfg = json.load(open(sys.argv[sys.argv.index("--") + 1]))
meta = cfg["meta"]
nx, ny = meta["nx"], meta["ny"]
kmpx = meta["km_px"]                     # 1 unidad de Blender = 1 km
ancho, alto = (nx - 1) * kmpx, (ny - 1) * kmpx
vis_x = (nx - 2 * meta["pad_x"]) * kmpx  # área visible
vis_y = (ny - 2 * meta["pad_y"]) * kmpx

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene
esc.render.engine = "CYCLES"

# --- malla: rejilla de quads; las alturas se rellenan por trabajo ---------------
xs = np.linspace(-ancho / 2, ancho / 2, nx, dtype=np.float32)
ys = np.linspace(alto / 2, -alto / 2, ny, dtype=np.float32)
co = np.zeros((ny, nx, 3), np.float32)
co[..., 0], co[..., 1] = xs[None, :], ys[:, None]
idx = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)
quads = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).ravel()
nq = (ny - 1) * (nx - 1)
malla = bpy.data.meshes.new("relieve")
malla.vertices.add(nx * ny)
malla.vertices.foreach_set("co", co.ravel())
malla.loops.add(nq * 4)
malla.loops.foreach_set("vertex_index", quads)
malla.polygons.add(nq)
malla.polygons.foreach_set("loop_start", np.arange(0, nq * 4, 4, dtype=np.int32))
malla.polygons.foreach_set("loop_total", np.full(nq, 4, np.int32))
malla.polygons.foreach_set("use_smooth", np.ones(nq, bool))
malla.update(calc_edges=True)
del quads, idx
obj = bpy.data.objects.new("relieve", malla)
esc.collection.objects.link(obj)

# material: yeso blanco mate (difuso puro: nada de brillo ni «plástico»)
mat = bpy.data.materials.new("yeso")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
dif.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
out = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(dif.outputs["BSDF"], out.inputs["Surface"])
malla.materials.append(mat)

# --- cámara ortográfica cenital sobre el área visible --------------------------
camd = bpy.data.cameras.new("cam")
camd.type = "ORTHO"
camd.ortho_scale = max(vis_x, vis_y)
camd.clip_start, camd.clip_end = 1, 1000
cam = bpy.data.objects.new("cam", camd)
cam.location = (0, 0, 200)
esc.collection.objects.link(cam)
esc.camera = cam

# --- sol y cielo ------------------------------------------------------------
sold = bpy.data.lights.new("sol", "SUN")
sol = bpy.data.objects.new("sol", sold)
esc.collection.objects.link(sol)
mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
fondo = mundo.node_tree.nodes["Background"]
fondo.inputs["Color"].default_value = (1, 1, 1, 1)
esc.world = mundo

r = esc.render
r.resolution_percentage = 100
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "BW"
r.image_settings.color_depth = "16"
esc.view_settings.view_transform = "Raw"     # lineal: el tono se decide después
esc.view_settings.look = "None"
cy = esc.cycles
try:
    pref = bpy.context.preferences.addons["cycles"].preferences
    pref.compute_device_type = "METAL"
    pref.get_devices()
    for d in pref.devices:
        d.use = True
    cy.device = "GPU"
except Exception as e:
    print("sin GPU:", e)
    cy.device = "CPU"
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.02
cy.use_denoising = True
cy.max_bounces = 2
cy.diffuse_bounces = 1          # un rebote basta para aclarar las sombras
cy.pixel_filter_type = "BLACKMAN_HARRIS"
cy.filter_width = 1.5

actual = (None, None)
for t in cfg["trabajos"]:
    if (t["z"], t["exag"]) != actual:
        z = np.load(t["z"]).astype(np.float32)
        co[..., 2] = z * (t["exag"] / 1000.0)
        malla.vertices.foreach_set("co", co.ravel())
        malla.update()
        actual = (t["z"], t["exag"])
    px = int(t["px"])
    if vis_x >= vis_y:
        r.resolution_x, r.resolution_y = px, int(round(px * vis_y / vis_x))
    else:
        r.resolution_x, r.resolution_y = int(round(px * vis_x / vis_y)), px
    if t["pase"] == "sol":
        az, el = math.radians(t["az"]), math.radians(t["el"])
        hacia = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
        sol.rotation_euler = (-hacia).to_track_quat("-Z", "Y").to_euler()
        sold.angle = math.radians(t["disco"])
        sold.energy = 3.0
        sol.hide_render = False
        fondo.inputs["Strength"].default_value = 0.0
    else:
        sol.hide_render = True
        fondo.inputs["Strength"].default_value = 1.0
    cy.samples = int(t.get("muestras", 48))
    r.filepath = t["salida"]
    bpy.ops.render.render(write_still=True)
    print("LISTO", t["salida"], flush=True)
