# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Colección Art Galápagos · paso 2: render del relieve rasante en Blender (Cycles CPU) para un spot.

Lee los parámetros del spot desde `spots.json` y `trabajo/<spot>_ajuste.json` y produce
los dos pases lineales `trabajo/renders/<spot>_sol.npy` y `trabajo/renders/<spot>_cielo.npy`.

Uso (siempre detrás del candado de Blender y con -t 4):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock nice -n 10 \
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 4 \
    -P arte-mapas/coleccion-galapagos/02_render_spot.py -- --spot islas-centrales
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

AQUI = Path(__file__).resolve().parent
TRABAJO = AQUI / "trabajo"

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--spot", required=True)
ap.add_argument("--lado", type=int, default=2000)
ap.add_argument("--paso", type=int, default=2)
ap.add_argument("--muestras", type=int, default=48)
a = ap.parse_args(argv)

sp = json.loads((AQUI / "spots.json").read_text())["spots"][a.spot]
aj = json.loads((TRABAJO / f"{a.spot}_ajuste.json").read_text())

W_rec, H_rec = aj["tamano_recorte"]
margen = int(aj["margen"])
mpp = float(aj["m_por_px"])

z_full = np.load(TRABAJO / f"{a.spot}_z.npy").astype(np.float32)


def gauss_fft(img, sigma_px):
    if sigma_px <= 0.05:
        return img
    ny, nx = img.shape
    pad = min(max(int(3.0 * sigma_px) + 2, 8), 256)
    p = np.pad(img, ((pad, pad), (pad, pad)), mode="constant", constant_values=0.0)
    ky = np.fft.fftfreq(p.shape[0])[:, None]
    kx = np.fft.rfftfreq(p.shape[1])[None, :]
    h = np.exp(-2.0 * (math.pi * sigma_px) ** 2 * (kx * kx + ky * ky))
    return np.fft.irfft2(np.fft.rfft2(p) * h, s=p.shape)[pad:pad + ny, pad:pad + nx].astype(np.float32)


tierra_raw = z_full > 0.5
z_limpio = np.where(tierra_raw, np.maximum(gauss_fft(z_full, 0.55), 0.0), 0.0)
bump = float(sp["bump"])
sigma_km = float(sp["sigma_km"])
if bump < 1.0:
    z_gen = gauss_fft(z_limpio, (sigma_km * 1000.0) / mpp)
    z_mod = np.where(tierra_raw, np.maximum(z_gen + bump * (z_limpio - z_gen), 0.0), 0.0)
else:
    z_mod = z_limpio

paso = int(a.paso)
z_mesh = z_mod[::paso, ::paso]
ny, nx = z_mesh.shape
U = 0.001
xs = (np.arange(nx, dtype=np.float32) * paso - margen) * U
ys = (np.arange(ny, dtype=np.float32) * paso - margen) * U
zs = (z_mesh * float(sp["exag"]) / mpp) * U

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene

mat = bpy.data.materials.new("yeso")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
diff.inputs["Color"].default_value = (0.82, 0.82, 0.82, 1.0)
out_n = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(diff.outputs["BSDF"], out_n.inputs["Surface"])

# Plano del mar
v_mar = np.array([
    [-1500 * U, 1500 * U, -0.00004],
    [(W_rec + 1500) * U, 1500 * U, -0.00004],
    [(W_rec + 1500) * U, -(H_rec + 1500) * U, -0.00004],
    [-1500 * U, -(H_rec + 1500) * U, -0.00004],
], dtype=np.float32)
me_m = bpy.data.meshes.new("mar")
me_m.vertices.add(4)
me_m.vertices.foreach_set("co", v_mar.ravel())
me_m.loops.add(4)
me_m.loops.foreach_set("vertex_index", np.array([0, 3, 2, 1], dtype=np.int32))
me_m.polygons.add(1)
me_m.polygons.foreach_set("loop_start", np.array([0], dtype=np.int32))
me_m.polygons.foreach_set("loop_total", np.array([4], dtype=np.int32))
me_m.update()
ob_m = bpy.data.objects.new("mar", me_m)
esc.collection.objects.link(ob_m)
me_m.materials.append(mat)

# Malla solo en píxeles con tierra
X, Y = np.meshgrid(xs, ys)
v = np.stack([X, -Y, zs], axis=-1).reshape(-1, 3).astype(np.float32)
idx = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)
caras = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], axis=-1).reshape(-1, 4)
act = (z_mesh.ravel()[caras] > 0.05).any(axis=1)
caras = caras[act]
usados, inv = np.unique(caras.ravel(), return_inverse=True)
v_comp = v[usados]
caras_comp = inv.reshape(-1, 4).astype(np.int32)
nc = len(caras_comp)
print(f"Malla tierra ({a.spot}, paso={paso}): {len(v_comp):,} vértices, {nc:,} caras", flush=True)

me = bpy.data.meshes.new("islas")
me.vertices.add(len(v_comp))
me.vertices.foreach_set("co", v_comp.ravel())
me.loops.add(nc * 4)
me.loops.foreach_set("vertex_index", caras_comp.ravel())
me.polygons.add(nc)
me.polygons.foreach_set("loop_start", np.arange(0, nc * 4, 4, dtype=np.int32))
me.polygons.foreach_set("loop_total", np.full(nc, 4, dtype=np.int32))
me.polygons.foreach_set("use_smooth", np.ones(nc, dtype=bool))
me.update(calc_edges=True)
ob = bpy.data.objects.new("islas", me)
esc.collection.objects.link(ob)
me.materials.append(mat)

# Cámara cenital ortográfica
escala = a.lado / float(max(W_rec, H_rec))
rx = int(round(W_rec * escala))
ry = int(round(H_rec * escala))

cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam.ortho_scale = max(W_rec, H_rec) * U
cam.clip_start = 0.01
cam.clip_end = 50.0
oc = bpy.data.objects.new("cam", cam)
oc.location = (W_rec * 0.5 * U, -H_rec * 0.5 * U, 10.0)
oc.rotation_euler = (0.0, 0.0, 0.0)
esc.collection.objects.link(oc)
esc.camera = oc

esc.render.resolution_x = rx
esc.render.resolution_y = ry
esc.render.resolution_percentage = 100

sol = bpy.data.lights.new("sol", "SUN")
sol.angle = math.radians(float(sp["disco"]))
os_ = bpy.data.objects.new("sol", sol)
az = math.radians(float(sp["az"]))
el = math.radians(float(sp["el"]))
hacia_sol = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
os_.rotation_euler = hacia_sol.to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(os_)

mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
fondo = mundo.node_tree.nodes["Background"]
fondo.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
esc.world = mundo

esc.render.engine = "CYCLES"
cy = esc.cycles
cy.device = "CPU"
cy.samples = a.muestras
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
cy.max_bounces = 2
cy.diffuse_bounces = 1
esc.view_settings.view_transform = "Raw"
esc.render.image_settings.file_format = "OPEN_EXR"
esc.render.image_settings.color_depth = "32"

sal_dir = TRABAJO / "renders"
sal_dir.mkdir(parents=True, exist_ok=True)


def exr_a_npy(ruta_exr):
    im = bpy.data.images.load(str(ruta_exr))
    arr = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
    im.pixels.foreach_get(arr)
    arr = arr.reshape(im.size[1], im.size[0], 4)[::-1, :, 0].copy()
    bpy.data.images.remove(im)
    os.remove(ruta_exr)
    return arr


for pase, e_sol, e_cielo in (("sol", 3.0, 0.0), ("cielo", 0.0, 1.0)):
    sol.energy = e_sol
    fondo.inputs["Strength"].default_value = e_cielo
    exr_p = sal_dir / f"{a.spot}_{pase}.exr"
    esc.render.filepath = str(exr_p)
    bpy.ops.render.render(write_still=True)
    arr = exr_a_npy(exr_p)
    out_npy = sal_dir / f"{a.spot}_{pase}.npy"
    np.save(out_npy, arr.astype(np.float16))
    print(f"OK {out_npy.name}: {arr.shape}, mediana={float(np.median(arr)):.4f}, max={float(arr.max()):.4f}", flush=True)
