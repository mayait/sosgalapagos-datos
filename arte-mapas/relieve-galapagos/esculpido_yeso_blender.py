# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""La pieza en yeso blanco mate: lee el STL terminado y lo alumbra con luz rasante suave (Cycles, sin ventana).

    blender -b --factory-startup -P esculpido_yeso_blender.py -- '{"stl": "…_positivo.stl", "vista": "cenital", "px": 6400, "salida": "x.npy"}'

Escribe luz lineal (.npy); la revela `arte-mapas/relieve-stl/revelar.py`. La perspectiva usa la cámara de
`esculpido_blender.py` (desde el sur-suroeste, a 40°), sin desenfoque. `ventana`: recorte [x0, y0, x1, y1] de 0 a 1.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

p = {"vista": "cenital", "px": 6400, "muestras": 256, "sol_altura": 28.0, "sol_tamano": 8.0, "tesela": 1800, "ventana": None}
p.update(json.loads(sys.argv[sys.argv.index("--") + 1]))
U = .01                                                         # 1 unidad = 100 mm
bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene
COLOR = p["stl"].endswith(".obj")                               # la pieza a color, con su textura
if COLOR:
    bpy.ops.wm.obj_import(filepath=p["stl"], global_scale=U, forward_axis="Y", up_axis="Z")
else:
    bpy.ops.wm.stl_import(filepath=p["stl"], global_scale=U)
o = bpy.context.object
o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
o.data.set_sharp_from_angle(angle=math.radians(75))
W, H, Z = o.dimensions
o.location = (-W / 2, -H / 2, 0)


def material(nombre, color, aspereza):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = aspereza
    b.inputs["Specular IOR Level"].default_value = .12
    return m, b


yeso, b = material("yeso", (.86, .85, .83), .95)
n, l = yeso.node_tree.nodes, yeso.node_tree.links
co, previo = n.new("ShaderNodeNewGeometry"), None
px_u = max(W, H) / (p["px"] * .84)                              # un píxel, en unidades de la escena
for tam, hondo in ((2.6, .80), (8.0, 1.3)):                    # poro y grano del yeso, a escala de lo que se ve
    r, bu = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
    r.inputs["Scale"].default_value = 1 / (tam * px_u)
    r.inputs["Detail"].default_value = 2
    bu.inputs["Strength"].default_value = 1
    bu.inputs["Distance"].default_value = hondo * px_u
    l.new(co.outputs["Position"], r.inputs["Vector"])
    l.new(r.outputs["Fac"], bu.inputs["Height"])
    if previo:
        l.new(previo.outputs["Normal"], bu.inputs["Normal"])
    previo = bu
l.new(previo.outputs["Normal"], b.inputs["Normal"])
if COLOR:
    b = o.data.materials[0].node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value, b.inputs["Specular IOR Level"].default_value = .6, .3
else:
    o.data.materials.clear()
    o.data.materials.append(yeso)
bpy.ops.mesh.primitive_plane_add(size=400)
bpy.context.object.data.materials.append(material("mesa", (.42, .41, .395), 1.0)[0])

cam = bpy.data.cameras.new("cam")
oc = bpy.data.objects.new("cam", cam)
esc.collection.objects.link(oc)
esc.camera = oc
cam.clip_start, cam.clip_end = .1, 1000
r = esc.render
r.resolution_percentage = 100
if p["vista"] == "cenital":
    cam.type = "ORTHO"
    an, al = W * 1.16, H * 1.16 + .02 * W
    cam.ortho_scale = max(an, al)
    oc.location = (.01 * W, -.01 * W, 60)
    r.resolution_x, r.resolution_y = p["px"], round(p["px"] * al / an)
else:
    cam.lens = 70
    az, el, d = math.radians(200), math.radians(40), 2.75 * W
    pos = Vector((d * math.sin(az) * math.cos(el), d * math.cos(az) * math.cos(el), d * math.sin(el)))
    oc.location = pos
    oc.rotation_euler = (Vector((0, 0, 0)) - pos).to_track_quat("-Z", "Y").to_euler()
    r.resolution_x, r.resolution_y = p["px"], round(p["px"] * .66)
    bpy.context.view_layer.update()
    q = [world_to_camera_view(esc, oc, Vector((sx * W / 2, sy * H / 2, z))) for sx in (-1, 1) for sy in (-1, 1) for z in (0, Z * .6)]
    us, vs = [v.x for v in q], [v.y for v in q]                 # encuadre ceñido a la pieza, sin mover la cámara
    k = max((max(us) - min(us)) / .90, (max(vs) - min(vs)) / .86)
    cam.lens = 70 / k
    cam.shift_x, cam.shift_y = ((max(us) + min(us)) / 2 - .5) / k + .012, (((max(vs) + min(vs)) / 2 - .5) * .66) / k - .008

sol = bpy.data.lights.new("sol", "SUN")
sol.angle, sol.energy, sol.color = math.radians(p["sol_tamano"]), 3.4, (1, .975, .94)
os_ = bpy.data.objects.new("sol", sol)
az, el = math.radians(310), math.radians(p["sol_altura"])
os_.rotation_euler = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(os_)
rel = bpy.data.lights.new("relleno", "SUN")                     # muy suave, desde el lado contrario: da forma a las sombras
rel.angle, rel.energy, rel.color = math.radians(50), .42, (.95, .975, 1)
orel = bpy.data.objects.new("relleno", rel)
az, el = math.radians(100), math.radians(35)
orel.rotation_euler = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(orel)
mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (.94, .965, 1, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = .26
esc.world = mundo

r.engine = "CYCLES"
c = esc.cycles
c.samples, c.use_adaptive_sampling, c.adaptive_threshold = int(p["muestras"]), True, .006
c.use_denoising, c.denoising_input_passes, c.denoising_prefilter = True, "RGB_ALBEDO_NORMAL", "ACCURATE"
c.max_bounces, c.diffuse_bounces = 4, 3
c.pixel_filter_type, c.filter_width = "BLACKMAN_HARRIS", 1.1
r.use_persistent_data = True
pref = bpy.context.preferences.addons["cycles"].preferences
try:
    pref.compute_device_type = "METAL"
    pref.get_devices()
    for dv in pref.devices:
        dv.use = dv.type == "METAL"
    c.device = "GPU"
except Exception as e:
    print("sin GPU:", e)
esc.view_settings.view_transform = "Raw"
r.image_settings.file_format, r.image_settings.color_depth = "OPEN_EXR", "32"
r.use_border = r.use_crop_to_border = True
X, Y, T, m = r.resolution_x, r.resolution_y, p["tesela"], 48
v = p["ventana"] or [0, 0, 1, 1]
X0, Y0, X1, Y1 = round(v[0] * X), round(v[1] * Y), round(v[2] * X), round(v[3] * Y)
sal = np.lib.format.open_memmap(p["salida"], "w+", np.float16, (Y1 - Y0, X1 - X0, 3))
for j in range(Y0, Y1, T):                                      # por teselas con margen: la máquina es de 16 GB
    for i in range(X0, X1, T):
        j1, i1 = min(Y1, j + T), min(X1, i + T)
        ja, jb, ia, ib = max(0, j - m), min(Y, j1 + m), max(0, i - m), min(X, i1 + m)
        r.border_min_x, r.border_max_x = ia / X, ib / X
        r.border_min_y, r.border_max_y = 1 - jb / Y, 1 - ja / Y
        f = p["salida"] + ".exr"
        r.filepath = f
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(f)
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
        bpy.data.images.remove(im)
        os.remove(f)
        sal[j - Y0:j1 - Y0, i - X0:i1 - X0] = a[j - ja:j - ja + j1 - j, i - ia:i - ia + i1 - i]
sal.flush()
print("listo:", p["salida"], sal.shape)
