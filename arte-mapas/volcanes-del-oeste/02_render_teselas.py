# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Volcanes del oeste · paso 2b (impresión): render 1:1 por teselas en Blender (Cycles CPU).

Renderiza la luz lineal (pases `sol` y `cielo`) a resolución 1:1 nativa del escaneo
(3 100 × 4 384 px, malla fina paso=1) dividida en teselas de 1024 × 1024 px con 64 px
de solape para que OpenImageDenoise no deje ninguna costura.

Ajuste de luz natural («papel estampado y fotografiado», sin sombras digitales duras):
  - Sol del noroeste (310°) a 20° de altura con disco ancho de 8,0° para penumbras
    largas y aterciopeladas sobre el mar.
  - Exageración vertical moderada (3,2×) con resolution bumping (0,65; σ = 0,85 km)
    para preservar la silueta ancha de los volcanes escudo y el micro-relieve de coladas.
  - Cada tesela se guarda de forma atómica en `trabajo/teselas_final/t_FF_CC.npz`, por lo
    que el proceso es reanudable y usa poca memoria.

Uso (siempre detrás del candado común de Blender, usando todos los hilos de CPU):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
    -P arte-mapas/volcanes-del-oeste/02_render_teselas.py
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
ap.add_argument("--tesela", type=int, default=1024)
ap.add_argument("--solape", type=int, default=64)
ap.add_argument("--paso", type=int, default=1)
ap.add_argument("--exag", type=float, default=3.2)
ap.add_argument("--az", type=float, default=310.0)
ap.add_argument("--el", type=float, default=20.0)
ap.add_argument("--disco", type=float, default=8.0)
ap.add_argument("--bump", type=float, default=0.65)
ap.add_argument("--sigma-km", type=float, default=0.85)
ap.add_argument("--muestras", type=int, default=96)
a = ap.parse_args(argv)

aj = json.loads((TRABAJO / "ajuste.json").read_text())
Rx, Ry = int(aj["tamano_recorte"][0]), int(aj["tamano_recorte"][1])  # 3100, 4384
margen = int(aj["margen"])                                          # 250
mpp = float(aj["m_por_px"])                                         # 47.76 m/px

z_full = np.load(TRABAJO / "z_oeste.npy").astype(np.float32)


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
if a.bump < 1.0:
    z_gen = gauss_fft(z_limpio, (a.sigma_km * 1000.0) / mpp)
    z_mod = np.where(tierra_raw, np.maximum(z_gen + a.bump * (z_limpio - z_gen), 0.0), 0.0)
else:
    z_mod = z_limpio

paso = int(a.paso)
z_mesh = z_mod[::paso, ::paso]
ny, nx = z_mesh.shape
U = 0.001
xs = (np.arange(nx, dtype=np.float32) * paso - margen) * U
ys = (np.arange(ny, dtype=np.float32) * paso - margen) * U
zs = (z_mesh * a.exag / mpp) * U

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

# Plano del mar (ligeramente debajo de z=0)
v_mar = np.array([
    [-1500 * U, 1500 * U, -0.00004],
    [(Rx + 1500) * U, 1500 * U, -0.00004],
    [(Rx + 1500) * U, -(Ry + 1500) * U, -0.00004],
    [-1500 * U, -(Ry + 1500) * U, -0.00004],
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

# Malla fina paso=1 compactada solo en los píxeles de tierra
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
print(f"Malla fina 1:1 (paso={paso}): {len(v_comp):,} vértices, {nc:,} caras", flush=True)

me = bpy.data.meshes.new("volcanes")
me.vertices.add(len(v_comp))
me.vertices.foreach_set("co", v_comp.ravel())
me.loops.add(nc * 4)
me.loops.foreach_set("vertex_index", caras_comp.ravel())
me.polygons.add(nc)
me.polygons.foreach_set("loop_start", np.arange(0, nc * 4, 4, dtype=np.int32))
me.polygons.foreach_set("loop_total", np.full(nc, 4, dtype=np.int32))
me.polygons.foreach_set("use_smooth", np.ones(nc, dtype=bool))
me.update(calc_edges=True)
ob = bpy.data.objects.new("volcanes", me)
esc.collection.objects.link(ob)
me.materials.append(mat)

# Cámara cenital ortográfica cubriendo exactamente [0..Rx, 0..Ry]
cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam.ortho_scale = max(Rx, Ry) * U
cam.clip_start = 0.01
cam.clip_end = 50.0
oc = bpy.data.objects.new("cam", cam)
oc.location = (Rx * 0.5 * U, -Ry * 0.5 * U, 10.0)
oc.rotation_euler = (0.0, 0.0, 0.0)
esc.collection.objects.link(oc)
esc.camera = oc

esc.render.resolution_x = Rx
esc.render.resolution_y = Ry
esc.render.resolution_percentage = 100
esc.render.use_border = True
esc.render.use_crop_to_border = True
esc.render.use_persistent_data = True

# Sol rasante con penumbra ancha (disco 8°)
sol = bpy.data.lights.new("sol", "SUN")
sol.angle = math.radians(a.disco)
os_ = bpy.data.objects.new("sol", sol)
az = math.radians(a.az)
el = math.radians(a.el)
hacia_sol = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
os_.rotation_euler = hacia_sol.to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(os_)

mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
fondo = mundo.node_tree.nodes["Background"]
fondo.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
esc.world = mundo

# Cycles CPU a fondo (todos los hilos disponibles detrás del candado de Blender)
esc.render.engine = "CYCLES"
cy = esc.cycles
cy.device = "CPU"
cy.samples = a.muestras
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.008
cy.use_denoising = True
cy.max_bounces = 2
cy.diffuse_bounces = 1
esc.view_settings.view_transform = "Raw"
esc.render.image_settings.file_format = "OPEN_EXR"
esc.render.image_settings.color_depth = "32"

dt = TRABAJO / "teselas_final"
dt.mkdir(parents=True, exist_ok=True)


def exr_a_arr(ruta_exr):
    im = bpy.data.images.load(str(ruta_exr))
    arr = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
    im.pixels.foreach_get(arr)
    arr = arr.reshape(im.size[1], im.size[0], 4)[::-1, :, 0].copy()
    bpy.data.images.remove(im)
    os.remove(ruta_exr)
    return arr


T, mg = int(a.tesela), int(a.solape)
filas = list(range(0, Ry, T))
cols = list(range(0, Rx, T))
total = len(filas) * len(cols)

# Máscara aproximada de dónde hay tierra o puede caer sombra desde el NO
alcance = int(math.ceil(a.exag * 1750.0 / math.tan(max(el - math.radians(a.disco * 0.5), 0.1)) / mpp)) + 40
tierra_rec = z_full[margen:margen + Ry, margen:margen + Rx] > 0.5

hechas = 0
for r_idx, j in enumerate(filas):
    for c_idx, i in enumerate(cols):
        j1, i1 = min(Ry, j + T), min(Rx, i + T)
        dest = dt / f"t_{r_idx:02d}_{c_idx:02d}.npz"
        if dest.exists():
            hechas += 1
            continue

        # Siempre renderiza (0, 0) para medir el plano de mar libre exacto; el resto solo si tiene tierra o sombra posible
        y_src0 = max(0, j - alcance)
        x_src0 = max(0, i - alcance)
        hay_relieve = bool(tierra_rec[y_src0:min(Ry, j1 + 40), x_src0:min(Rx, i1 + 40)].any())
        if not hay_relieve and not (r_idx == 0 and c_idx == 0):
            # Tesela de mar abierto puro: se marcará para rellenar con la referencia exacta de (0, 0)
            np.savez_compressed(dest, mar_abierto=np.array([1], dtype=np.uint8), shape=np.array([j1 - j, i1 - i], dtype=np.int32))
            hechas += 1
            print(f"[{hechas:02d}/{total:02d}] tesela {r_idx:02d}_{c_idx:02d}: mar abierto (omitida)", flush=True)
            continue

        ja, jb = max(0, j - mg), min(Ry, j1 + mg)
        ia, ib = max(0, i - mg), min(Rx, i1 + mg)
        # Borde de Blender (y=0 abajo, y=1 arriba)
        esc.render.border_min_x = ia / Rx
        esc.render.border_max_x = ib / Rx
        esc.render.border_min_y = 1.0 - jb / Ry
        esc.render.border_max_y = 1.0 - ja / Ry

        capas = {}
        for pase, e_sol, e_cielo in (("sol", 3.0, 0.0), ("cielo", 0.0, 1.0)):
            sol.energy = e_sol
            fondo.inputs["Strength"].default_value = e_cielo
            exr_p = dt / f"tmp_{r_idx:02d}_{c_idx:02d}_{pase}.exr"
            esc.render.filepath = str(exr_p)
            bpy.ops.render.render(write_still=True)
            a_full = exr_a_arr(exr_p)
            # Recorta exactamente la región útil [j..j1, i..i1] quitando el solape
            oj = j - ja
            oi = i - ia
            rec = a_full[oj:oj + (j1 - j), oi:oi + (i1 - i)]
            # Ajuste defensivo de ±1 px por redondeo del border crop de Blender
            if rec.shape != (j1 - j, i1 - i):
                out_c = np.empty((j1 - j, i1 - i), dtype=np.float32)
                hh = min(rec.shape[0], j1 - j)
                ww = min(rec.shape[1], i1 - i)
                out_c[:hh, :ww] = rec[:hh, :ww]
                if hh < j1 - j:
                    out_c[hh:, :ww] = rec[hh - 1:hh, :ww]
                if ww < i1 - i:
                    out_c[:, ww:] = out_c[:, ww - 1:ww]
                rec = out_c
            capas[pase] = rec.astype(np.float16)

        tmp_npz = dt / f"t_{r_idx:02d}_{c_idx:02d}.tmp.npz"
        np.savez_compressed(tmp_npz, **capas)
        os.replace(tmp_npz, dest)
        hechas += 1
        print(f"[{hechas:02d}/{total:02d}] tesela {r_idx:02d}_{c_idx:02d} lista ({j1-j}x{i1-i})", flush=True)

meta = {
    "ancho": Rx, "alto": Ry, "tesela": T, "solape": mg,
    "exag": a.exag, "az": a.az, "el": a.el, "disco": a.disco,
    "bump": a.bump, "sigma_km": a.sigma_km, "muestras": a.muestras,
}
(dt / "teselas.json").write_text(json.dumps(meta, indent=2))
print("Todas las teselas listas en:", dt, flush=True)
