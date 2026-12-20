# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Pósters de zonas de FitzRoy · paso 2: la luz de una zona, en Blender (Cycles) y sin ventana.

    /usr/bin/lockf -k /tmp/art-galapagos-blender.lock blender -b --factory-startup \
        -P luz_blender.py -- '{"zona": "oeste", "exag": 8, "escala": 1.65}'

Igual que el paso 2 de la hoja entera (arcilla blanca, cámara cenital, sol y cielo por separado), pero
solo con la zona y a su tamaño, con más volumen. Si la zona trae fondo marino, también se modela.
Lee TRABAJO/zona_<zona>.npz y deja TRABAJO/luz_<salida>.npz con «sol» y «cielo», en franjas que se
guardan al terminar cada una.
"""
import json
import math
import os
import shutil
import sys

import bpy
import numpy as np
from mathutils import Vector

p = {"zona": "oeste", "salida": None, "escala": 1.65, "exag": 8.0, "exag_mar": 3.0, "bump": 0.65, "bump_px": 24.0,
     "suaviza_px": 1.6, "acimut": 315.0, "altura": 30.0, "disco": 34.0, "muestras": 96, "franjas": 6, "mar": True,
     "hilos": 0}
p.update(json.loads(sys.argv[sys.argv.index("--") + 1]))
W = os.environ["TRABAJO"]
sal = p["salida"] or p["zona"]
d = np.load(os.path.join(W, f"zona_{p['zona']}.npz"))
z, mpp, (X0, Y0, X1, Y1) = d["z"], float(d["mpp"]), d["caja"]
M, U = 260, 0.001

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene
arc = bpy.data.materials.new("arcilla")
arc.use_nodes = True
b = arc.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
b.inputs["Roughness"].default_value = 1.0
b.inputs["Specular IOR Level"].default_value = 0.0


def gauss(a, s):
    m = int(3 * s) + 1
    q = np.pad(a, m, mode="edge")
    fy, fx = np.fft.fftfreq(q.shape[0])[:, None], np.fft.rfftfreq(q.shape[1])[None, :]
    return np.fft.irfft2(np.fft.rfft2(q) * np.exp(-2 * (np.pi * s) ** 2 * (fx * fx + fy * fy)), s=q.shape)[m:-m, m:-m].astype(np.float32)


def malla(nombre, h, paso, filtro):
    """h en px del escaneo; (0, 0) = esquina de la caja ancha."""
    h = h[::paso, ::paso]
    ny, nx = h.shape
    Y, X = np.mgrid[0:ny, 0:nx].astype(np.float32) * paso + 0.5
    v = np.stack([X * U, -Y * U, h * U], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange((ny - 1) * (nx - 1), dtype=np.int32)
    a = i + i // (nx - 1)
    c = np.stack([a, a + nx, a + nx + 1, a + 1], -1).astype(np.int32)
    if filtro:
        c = c[(h.ravel()[c] > 0).any(1)]
    usa = np.zeros(len(v), bool)
    usa[c] = True
    nuevo = np.cumsum(usa, dtype=np.int32) - 1
    v, c = v[usa], nuevo[c]
    me = bpy.data.meshes.new(nombre)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(c.size)
    me.loops.foreach_set("vertex_index", c.ravel())
    me.polygons.add(len(c))
    me.polygons.foreach_set("loop_start", np.arange(0, c.size, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(c), 4, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(c), bool))
    me.update()
    me.materials.append(arc)
    esc.collection.objects.link(bpy.data.objects.new(nombre, me))
    print(nombre, f"{len(v) / 1e6:.1f} M de vértices", flush=True)


tierra = z > 0
zs = np.where(tierra, np.maximum(gauss(z, p["suaviza_px"]), 0.01), 0)
g = gauss(zs, p["bump_px"])
zs = np.where(tierra, np.maximum(g + p["bump"] * (zs - g), 0.01), 0)
malla("islas", zs / mpp * p["exag"], 1, True)
if p["mar"] and "fondo" in d:
    f = -d["fondo"] / mpp * p["exag_mar"] - 0.05
    f[tierra] = -0.05
    malla("mar", f, 2, False)
else:
    malla("mar", np.full(z.shape, -0.03, np.float32), 64, False)
    # borde que el paso de 64 px no alcanza a cubrir: un plano grande, apenas más abajo
bpy.ops.mesh.primitive_plane_add(size=40, location=(z.shape[1] / 2 * U, -z.shape[0] / 2 * U, -9 if (p["mar"] and "fondo" in d) else -0.0001))
bpy.context.object.data.materials.append(arc)

w, h = z.shape[1] - 2 * M, z.shape[0] - 2 * M
cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam.ortho_scale = max(w, h) * U
cam.clip_start, cam.clip_end = 0.1, 100
oc = bpy.data.objects.new("cam", cam)
oc.location = ((M + w / 2) * U, -(M + h / 2) * U, 20)
esc.collection.objects.link(oc)
esc.camera = oc
r = esc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = round(w * p["escala"]), round(h * p["escala"]), 100
sol = bpy.data.lights.new("sol", "SUN")
sol.angle = math.radians(p["disco"])
so = bpy.data.objects.new("sol", sol)
az, el = math.radians(p["acimut"]), math.radians(p["altura"])
so.rotation_euler = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))).to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(so)
mu = bpy.data.worlds.new("cielo")
mu.use_nodes = True
fo = mu.node_tree.nodes["Background"]
fo.inputs["Color"].default_value = (1, 1, 1, 1)
esc.world = mu
r.engine = "CYCLES"
cy = esc.cycles
cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = int(p["muestras"]), True, 0.012
cy.use_denoising, cy.max_bounces, cy.diffuse_bounces, cy.device = True, 2, 1, "CPU"
if p["hilos"]:
    r.threads_mode, r.threads = "FIXED", p["hilos"]
esc.view_settings.view_transform = "Raw"
r.image_settings.file_format, r.image_settings.color_depth = "OPEN_EXR", "32"
r.use_border = r.use_crop_to_border = r.use_persistent_data = True

Rx, Ry, n, mg = r.resolution_x, r.resolution_y, int(p["franjas"]), 40
cortes = [round(Ry * k / n) for k in range(n + 1)]
tmp = os.path.join(W, f"luz_{sal}_franjas")
os.makedirs(tmp, exist_ok=True)
r.border_min_x, r.border_max_x = 0, 1
todo = {"sol": [], "cielo": []}
for k in range(n):
    dest = os.path.join(tmp, f"f{k}.npz")
    if not os.path.exists(dest):
        ja, jb = max(0, cortes[k] - mg), min(Ry, cortes[k + 1] + mg)
        r.border_min_y, r.border_max_y = 1 - jb / Ry, 1 - ja / Ry
        cap = {}
        for pase, es, ec in (("sol", 3.0, 0.0), ("cielo", 0.0, 1.0)):
            sol.energy, fo.inputs["Strength"].default_value = es, ec
            r.filepath = os.path.join(tmp, "t.exr")
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(r.filepath)
            a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(im.size[1], im.size[0], 4)[::-1, :, 0]
            cap[pase] = a[cortes[k] - ja:cortes[k] - ja + cortes[k + 1] - cortes[k]].astype(np.float16)
            bpy.data.images.remove(im)
            os.remove(r.filepath)
        np.savez(dest, **cap)
        print("franja", k + 1, "de", n, flush=True)
    c = np.load(dest)
    for q in todo:
        todo[q].append(c[q])
np.savez_compressed(os.path.join(W, f"luz_{sal}.npz"), **{q: np.concatenate(v) for q, v in todo.items()},
                    escala=p["escala"], param=json.dumps(p))
shutil.rmtree(tmp)                                           # otra corrida puede traer otros parámetros
print("listo:", sal, (Ry, Rx), flush=True)
