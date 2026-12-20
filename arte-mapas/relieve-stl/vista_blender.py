# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Relieve en STL · foto de las piezas en yeso: lee los STL terminados y los alumbra en Blender (Cycles, sin ventana).

  blender -b -t 4 --factory-startup -P vista_blender.py -- '{"stl": […], "columnas": 3, "vista": "cenital", "lado_px": 6000, "salida": "x.npy"}'
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

p = {"columnas": 1, "hueco": 12.0, "vista": "cenital", "lado_px": 6000, "muestras": 96, "sol_altura": 25.0, "sol_tamano": 9.0,
     "tesela": 1500, "aire": 26.0, "lente": 85.0, "altura_camara": 38.0}
p.update(json.loads(sys.argv[sys.argv.index("--") + 1]))
U = .01                                                         # 1 unidad = 100 mm
bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene


def material(nombre, color, grano):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = .95
    b.inputs["Specular IOR Level"].default_value = .15
    if grano:                                                   # el grano fino del yeso, apenas visible
        co, ru, bu = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
        ru.inputs["Scale"].default_value = 160
        ru.inputs["Detail"].default_value = 3
        bu.inputs["Strength"].default_value = .10
        bu.inputs["Distance"].default_value = .0006
        l.new(co.outputs["Object"], ru.inputs["Vector"])
        l.new(ru.outputs["Fac"], bu.inputs["Height"])
        l.new(bu.outputs["Normal"], b.inputs["Normal"])
    return m


yeso, mesa = material("yeso", (.84, .825, .80), True), material("mesa", (.40, .385, .365), False)
obs = []
for r in p["stl"]:
    bpy.ops.wm.stl_import(filepath=r, global_scale=U)
    o = bpy.context.object
    o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
    o.data.set_sharp_from_angle(angle=math.radians(32))
    o.data.materials.clear()
    o.data.materials.append(yeso)
    obs.append(o)
dx, dy = max(o.dimensions.x for o in obs), max(o.dimensions.y for o in obs)
g, C = p["hueco"] * U, p["columnas"]
R = math.ceil(len(obs) / C)
W, H = C * dx + (C - 1) * g, R * dy + (R - 1) * g
for k, o in enumerate(obs):
    o.location = (k % C * (dx + g) - W / 2, H / 2 - dy - k // C * (dy + g), 0)
bpy.ops.mesh.primitive_plane_add(size=400)
bpy.context.object.data.materials.append(mesa)

cam = bpy.data.cameras.new("cam")
oc = bpy.data.objects.new("cam", cam)
esc.collection.objects.link(oc)
esc.camera = oc
cam.clip_start, cam.clip_end = .1, 1000
a = p["aire"] * U * (1 if p["vista"] == "cenital" else .25)
if p["vista"] == "cenital":
    cam.type = "ORTHO"
    an, al = W + 2 * a, H + 2 * a
    cam.ortho_scale = max(an, al)
    oc.location = (0, 0, 50)
else:
    an, al = 4, 3
    cam.lens = p["lente"]
    h, d = math.radians(p["altura_camara"]), 1.0
    u = Vector((.30, -1, 0)).normalized()                       # desde el sur, un poco al este
    hacia = Vector((u.x * math.cos(h), u.y * math.cos(h), math.sin(h)))
    oc.rotation_euler = hacia.to_track_quat("Z", "Y").to_euler()
    bpy.context.view_layer.update()
k = p["lado_px"] / max(an, al)
esc.render.resolution_x, esc.render.resolution_y = round(an * k), round(al * k)
esc.render.resolution_percentage = 100
if p["vista"] != "cenital":
    z = max(o.dimensions.z for o in obs)
    q = [c for s in (-1, 1) for t in (-1, 1) for e in (0, z) for c in (s * (W / 2 + a), t * (H / 2 + a), e)]
    oc.location, _ = oc.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), q)

sol = bpy.data.lights.new("sol", "SUN")
sol.angle, sol.energy, sol.color = math.radians(p["sol_tamano"]), 3.4, (1, .97, .92)
os_ = bpy.data.objects.new("sol", sol)
az, el = math.radians(315), math.radians(p["sol_altura"])
os_.rotation_euler = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(os_)
mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (.93, .96, 1, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = .30
esc.world = mundo

esc.render.engine = "CYCLES"
cy = esc.cycles
cy.device, cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = "CPU", int(p["muestras"]), True, .015
cy.use_denoising, cy.max_bounces, cy.diffuse_bounces = True, 4, 3
esc.render.use_persistent_data = True
esc.view_settings.view_transform = "Raw"
esc.render.image_settings.file_format = "OPEN_EXR"
esc.render.image_settings.color_depth = "32"
esc.render.use_border = esc.render.use_crop_to_border = True
X, Y, T, m = esc.render.resolution_x, esc.render.resolution_y, p["tesela"], 40
sal = np.lib.format.open_memmap(p["salida"], "w+", np.float16, (Y, X, 3))
for j in range(0, Y, T):                                        # por teselas con margen: la máquina es de 16 GB
    for i in range(0, X, T):
        j1, i1 = min(Y, j + T), min(X, i + T)
        ja, jb, ia, ib = max(0, j - m), min(Y, j1 + m), max(0, i - m), min(X, i1 + m)
        esc.render.border_min_x, esc.render.border_max_x = ia / X, ib / X
        esc.render.border_min_y, esc.render.border_max_y = 1 - jb / Y, 1 - ja / Y
        f = p["salida"] + ".exr"
        esc.render.filepath = f
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(f)
        v = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(v)
        v = v.reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
        bpy.data.images.remove(im)
        os.remove(f)
        sal[j:j1, i:i1] = v[j - ja:j - ja + j1 - j, i - ia:i - ia + i1 - i]
        print("tesela", j // T, i // T, flush=True)
sal.flush()
print("listo:", p["salida"], sal.shape)
