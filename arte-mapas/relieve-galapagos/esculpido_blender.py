# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Fotografía de estudio de la placa esculpida (Cycles, sin ventana).

Lo lanza `esculpido.py`:
    blender -b --factory-startup -P esculpido_blender.py -- '<json>'

Recibe las alturas ya esculpidas (.npy, km de maqueta, fila 0 al norte) y las texturas de
pintura, brillo, grano fino y recorte. Monta la malla con un material de pasta pintada y
barnizada, luz de estudio (una ventana grande arriba a la izquierda y un relleno), y saca
un PNG con fondo transparente y la sombra propia de la placa.
Vistas: «cenital» (ortográfica, para imprimir) y «trescuartos» (perspectiva).
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

p = json.loads(sys.argv[sys.argv.index("--") + 1])
h = np.load(p["h"]).astype(np.float32)
dentro = np.load(p["dentro"])
ny, nx = h.shape
ancho = float(p["ancho_km"])
alto = ancho * ny / nx
base = float(p["base"])

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene
esc.render.engine = "CYCLES"

# ---------- malla (solo las caras de dentro de la placa) ----------
xs = (np.arange(nx, dtype=np.float32) + 0.5) / nx * ancho - ancho / 2
ys = alto / 2 - (np.arange(ny, dtype=np.float32) + 0.5) / ny * alto
co = np.empty((ny, nx, 3), dtype=np.float32)
co[..., 0] = xs[None, :]
co[..., 1] = ys[:, None]
co[..., 2] = h - base
idx = np.arange(ny * nx, dtype=np.int32).reshape(ny, nx)
quads = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], axis=-1).reshape(-1, 4)
vale = (dentro[:-1, :-1] | dentro[1:, :-1] | dentro[1:, 1:] | dentro[:-1, 1:]).reshape(-1)
quads = quads[vale]
nq = len(quads)
malla = bpy.data.meshes.new("placa")
malla.vertices.add(ny * nx)
malla.vertices.foreach_set("co", co.reshape(-1))
malla.loops.add(nq * 4)
malla.loops.foreach_set("vertex_index", quads.reshape(-1))
malla.polygons.add(nq)
malla.polygons.foreach_set("loop_start", np.arange(0, nq * 4, 4, dtype=np.int32))
malla.polygons.foreach_set("loop_total", np.full(nq, 4, dtype=np.int32))
malla.polygons.foreach_set("use_smooth", np.ones(nq, dtype=bool))
uv = malla.uv_layers.new(name="uv")
uu = ((np.arange(nx, dtype=np.float32) + 0.5) / nx)[None, :].repeat(ny, 0).reshape(-1)
vv = (1 - (np.arange(ny, dtype=np.float32) + 0.5) / ny)[:, None].repeat(nx, 1).reshape(-1)
q = quads.reshape(-1)
uvs = np.stack([uu[q], vv[q]], axis=-1).reshape(-1)
uv.data.foreach_set("uv", uvs)
malla.update(calc_edges=True)
del co, quads, idx, uvs
obj = bpy.data.objects.new("placa", malla)
esc.collection.objects.link(obj)
alt_max = float(h.max() - base)

# ---------- material: pasta pintada y barnizada ----------
mat = bpy.data.materials.new("pintura")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
N = nt.nodes.new


def imagen(ruta, espacio):
    n = N("ShaderNodeTexImage")
    n.image = bpy.data.images.load(ruta)
    n.image.colorspace_settings.name = espacio
    n.interpolation = "Cubic"
    n.extension = "EXTEND"
    return n


t_color = imagen(p["color"], "sRGB")
t_rug = imagen(p["rugosidad"], "Non-Color")
t_fino = imagen(p["fino"], "Non-Color")
t_alfa = imagen(p["alfa"], "Non-Color")
pr = N("ShaderNodeBsdfPrincipled")
nt.links.new(t_color.outputs["Color"], pr.inputs["Base Color"])
nt.links.new(t_rug.outputs["Color"], pr.inputs["Roughness"])
pr.inputs["Coat Weight"].default_value = 0.35
pr.inputs["Coat Roughness"].default_value = 0.22
pr.inputs["Specular IOR Level"].default_value = 0.45
bump = N("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.55
bump.inputs["Distance"].default_value = 0.35
nt.links.new(t_fino.outputs["Color"], bump.inputs["Height"])
nt.links.new(bump.outputs["Normal"], pr.inputs["Normal"])
nt.links.new(bump.outputs["Normal"], pr.inputs["Coat Normal"])
transp = N("ShaderNodeBsdfTransparent")
mez = N("ShaderNodeMixShader")
nt.links.new(t_alfa.outputs["Color"], mez.inputs["Fac"])
nt.links.new(transp.outputs["BSDF"], mez.inputs[1])
nt.links.new(pr.outputs["BSDF"], mez.inputs[2])
sal = N("ShaderNodeOutputMaterial")
nt.links.new(mez.outputs["Shader"], sal.inputs["Surface"])
malla.materials.append(mat)

# ---------- mesa: solo recoge la sombra ----------
bpy.ops.mesh.primitive_plane_add(size=ancho * 8, location=(0, 0, -0.02))
mesa = bpy.context.active_object
mesa.is_shadow_catcher = True

# ---------- luz de estudio ----------
def ventana(nombre, pos, tam, potencia, col=(1, 1, 1)):
    l = bpy.data.lights.new(nombre, "AREA")
    l.shape = "RECTANGLE"
    l.size, l.size_y = tam
    l.energy = potencia
    l.color = col
    o = bpy.data.objects.new(nombre, l)
    o.location = pos
    o.rotation_euler = (Vector((0, 0, alt_max * 0.3)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    esc.collection.objects.link(o)
    return o


A = ancho
ventana("principal", (-0.95 * A, 0.80 * A, 0.62 * A), (0.9 * A, 0.6 * A), 5.6e6 * (A / 417) ** 2, (1.0, 0.975, 0.94))
ventana("relleno", (1.0 * A, -0.45 * A, 0.75 * A), (1.2 * A, 1.2 * A), 1.25e6 * (A / 417) ** 2, (0.93, 0.96, 1.0))
mundo = bpy.data.worlds.new("mundo")
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.22
esc.world = mundo

# ---------- cámara ----------
cam = bpy.data.cameras.new("cam")
ocam = bpy.data.objects.new("cam", cam)
esc.collection.objects.link(ocam)
esc.camera = ocam
r = esc.render
if p["vista"] == "cenital":
    cam.type = "ORTHO"
    cam.ortho_scale = ancho * float(p["lienzo"])
    cam.clip_start, cam.clip_end = 1, 5000
    ocam.location = (0.012 * ancho, -0.012 * ancho, 2000)     # deja un poco más de sitio a la sombra
    r.resolution_x = r.resolution_y = int(p["px"])
else:
    cam.type = "PERSP"
    cam.lens = 70
    cam.clip_start, cam.clip_end = 1, 20000
    d = 2.75 * ancho
    az, el = math.radians(200), math.radians(40)              # desde el sur-suroeste, a 40° sobre la mesa
    pos = Vector((d * math.sin(az) * math.cos(el), d * math.cos(az) * math.cos(el), d * math.sin(el)))
    ocam.location = pos
    ocam.rotation_euler = (Vector((0, 0.02 * ancho, 0)) - pos).to_track_quat("-Z", "Y").to_euler()
    cam.dof.use_dof = True
    cam.dof.focus_distance = d
    cam.dof.aperture_fstop = 16
    r.resolution_x = int(p["px"])
    r.resolution_y = int(p["px"] * 0.72)

r.resolution_percentage = 100
r.film_transparent = True
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
r.image_settings.color_depth = "8"
r.image_settings.compression = 60
c = esc.cycles
c.samples = int(p.get("muestras", 96))
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.008
c.use_denoising = True
c.max_bounces = 6
c.transparent_max_bounces = 8
esc.view_settings.view_transform = "Standard"
esc.view_settings.look = "None"
try:
    pref = bpy.context.preferences.addons["cycles"].preferences
    pref.compute_device_type = "METAL"
    pref.get_devices()
    for dv in pref.devices:
        dv.use = True
    c.device = "GPU"
except Exception as e:
    print("sin GPU:", e)
r.filepath = p["salida"]
bpy.ops.render.render(write_still=True)
if p.get("tif16"):          # el mismo render, sin pérdida y a 16 bits por canal (máster contra las bandas)
    r.image_settings.file_format = "TIFF"
    r.image_settings.color_depth = "16"
    r.image_settings.tiff_codec = "DEFLATE"
    bpy.data.images["Render Result"].save_render(p["tif16"], scene=esc)
print("LISTO")
