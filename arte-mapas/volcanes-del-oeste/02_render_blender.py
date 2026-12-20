# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Volcanes del oeste · paso 2: render del relieve rasante en Blender (Cycles, CPU).

Genera dos pases lineales de luz (sol rasante del NO y cielo difuso) con cámara
cenital ortográfica sobre la rejilla alineada en `trabajo/z_oeste.npy`.
Solo construye malla en los píxeles de tierra (sobre una hoja plana en el mar),
por lo que usa poca memoria incluso a paso=1 (resolución nativa de 47,8 m/px).

Modos:
  --modo vista   Vista completa de la lámina (lado largo 2000 px, 1414 × 2000)
  --modo recorte Recorte al 100 % nativo (p. ej. 1500 × 1000 px) con malla paso=1

Uso (siempre detrás del candado de Blender y con -t 4):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 4 \
    -P arte-mapas/volcanes-del-oeste/02_render_blender.py -- --modo vista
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
ap.add_argument("--modo", choices=["vista", "recorte"], default="vista")
ap.add_argument("--nombre", default="vista")
ap.add_argument("--caja", default="", help="x0,y0,x1,y1 en px del recorte (0..3100, 0..4384)")
ap.add_argument("--lado", type=int, default=2000, help="lado largo en modo vista")
ap.add_argument("--paso", type=int, default=0, help="diezmado de malla (0=auto: 2 vista, 1 recorte)")
ap.add_argument("--exag", type=float, default=3.5, help="exageración vertical moderada para escudos")
ap.add_argument("--az", type=float, default=310.0, help="acimut del sol (NO)")
ap.add_argument("--el", type=float, default=18.0, help="elevación muy rasante del sol (grados)")
ap.add_argument("--disco", type=float, default=4.5, help="tamaño angular del sol (sombra suave)")
ap.add_argument("--bump", type=float, default=0.65, help="peso del detalle fino (resolution bumping)")
ap.add_argument("--sigma-km", type=float, default=0.85, help="suavizado del modelo general (km)")
ap.add_argument("--muestras", type=int, default=64)
a = ap.parse_args(argv)

aj = json.loads((TRABAJO / "ajuste.json").read_text())
W_rec, H_rec = aj["tamano_recorte"]     # 3100, 4384
margen = int(aj["margen"])              # 250
mpp = float(aj["m_por_px"])             # ~47.76 m/px
paso = a.paso if a.paso > 0 else (2 if a.modo == "vista" else 1)

z_full = np.load(TRABAJO / "z_oeste.npy").astype(np.float32)  # (H_rec + 2*margen, W_rec + 2*margen)
Hp, Wp = z_full.shape


def gauss_fft(img, sigma_px):
    """Filtro gaussiano exacto por FFT (sin scipy dentro de Blender)."""
    if sigma_px <= 0.05:
        return img
    ny, nx = img.shape
    pad = min(max(int(3.0 * sigma_px) + 2, 8), 256)
    p = np.pad(img, ((pad, pad), (pad, pad)), mode="constant", constant_values=0.0)
    ky = np.fft.fftfreq(p.shape[0])[:, None]
    kx = np.fft.rfftfreq(p.shape[1])[None, :]
    h = np.exp(-2.0 * (math.pi * sigma_px) ** 2 * (kx * kx + ky * ky))
    out = np.fft.irfft2(np.fft.rfft2(p) * h, s=p.shape)[pad:pad + ny, pad:pad + nx]
    return out.astype(np.float32)


# Determina ventana visible (en coordenadas del recorte 0..W_rec, 0..H_rec)
if a.modo == "vista":
    vx0, vy0, vx1, vy1 = 0, 0, W_rec, H_rec
    escala = a.lado / float(max(W_rec, H_rec))
    rx = int(round(W_rec * escala))
    ry = int(round(H_rec * escala))
else:
    vx0, vy0, vx1, vy1 = [int(v) for v in a.caja.split(",")]
    rx, ry = vx1 - vx0, vy1 - vy0

# Extrae sub-rejilla con suficiente margen alrededor de la ventana visible para sombras rasantes
sombra_pad = 320  # px hacia el NO/SE para capturar sombras largas de volcanes vecinos
sx0 = max(0, vx0 + margen - sombra_pad)
sy0 = max(0, vy0 + margen - sombra_pad)
sx1 = min(Wp, vx1 + margen + sombra_pad)
sy1 = min(Hp, vy1 + margen + sombra_pad)

z_sub = z_full[sy0:sy1, sx0:sx1].copy()

# Suavizado subpíxel mínimo para evitar facetas de rejilla al 300 % + resolution bumping
tierra_raw = z_sub > 0.5
z_limpio = gauss_fft(z_sub, 0.55)
z_limpio = np.where(tierra_raw, np.maximum(z_limpio, 0.0), 0.0)
if a.bump < 1.0:
    sig_px = (a.sigma_km * 1000.0) / mpp
    z_gen = gauss_fft(z_limpio, sig_px)
    z_mod = np.where(tierra_raw, np.maximum(z_gen + a.bump * (z_limpio - z_gen), 0.0), 0.0)
else:
    z_mod = z_limpio

# Diezmado de malla si paso > 1
z_mesh = z_mod[::paso, ::paso]
ny, nx = z_mesh.shape

# Coordenadas en unidades de Blender (1 unidad = 1000 px del escaneo)
U = 0.001
xs = (np.arange(nx, dtype=np.float32) * paso + sx0 - margen) * U
ys = (np.arange(ny, dtype=np.float32) * paso + sy0 - margen) * U
zs = (z_mesh * a.exag / mpp) * U

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene

# Material difuso puro (yeso mate, sin brillo especular)
mat = bpy.data.materials.new("yeso")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
diff.inputs["Color"].default_value = (0.82, 0.82, 0.82, 1.0)
out_n = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(diff.outputs["BSDF"], out_n.inputs["Surface"])


def crear_plano_mar():
    m = 3.0
    v = np.array([
        [(vx0 - 1500) * U, -(vy0 - 1500) * U, -0.00004],
        [(vx1 + 1500) * U, -(vy0 - 1500) * U, -0.00004],
        [(vx1 + 1500) * U, -(vy1 + 1500) * U, -0.00004],
        [(vx0 - 1500) * U, -(vy1 + 1500) * U, -0.00004],
    ], dtype=np.float32)
    me = bpy.data.meshes.new("mar")
    me.vertices.add(4)
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(4)
    me.loops.foreach_set("vertex_index", np.array([0, 3, 2, 1], dtype=np.int32))
    me.polygons.add(1)
    me.polygons.foreach_set("loop_start", np.array([0], dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.array([4], dtype=np.int32))
    me.update()
    ob = bpy.data.objects.new("mar", me)
    esc.collection.objects.link(ob)
    me.materials.append(mat)


def crear_malla_tierra():
    X, Y = np.meshgrid(xs, ys)
    v = np.stack([X, -Y, zs], axis=-1).reshape(-1, 3).astype(np.float32)
    idx = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)
    caras = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], axis=-1).reshape(-1, 4)
    # Conserva únicamente caras con tierra (o adyacentes inmediatas)
    zc = z_mesh.ravel()[caras]
    act = (zc > 0.05).any(axis=1)
    caras = caras[act]
    # Compacta vértices usados para ahorrar memoria
    usados, inv = np.unique(caras.ravel(), return_inverse=True)
    v_comp = v[usados]
    caras_comp = inv.reshape(-1, 4).astype(np.int32)
    nc = len(caras_comp)
    print(f"Malla tierra ({a.nombre}, paso={paso}): {len(v_comp):,} vértices, {nc:,} caras", flush=True)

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


crear_plano_mar()
crear_malla_tierra()

# Cámara cenital ortográfica exacta sobre [vx0..vx1, vy0..vy1]
cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam.ortho_scale = max(vx1 - vx0, vy1 - vy0) * U
cam.clip_start = 0.01
cam.clip_end = 50.0
oc = bpy.data.objects.new("cam", cam)
oc.location = ((vx0 + vx1) * 0.5 * U, -(vy0 + vy1) * 0.5 * U, 10.0)
oc.rotation_euler = (0.0, 0.0, 0.0)
esc.collection.objects.link(oc)
esc.camera = oc

esc.render.resolution_x = rx
esc.render.resolution_y = ry
esc.render.resolution_percentage = 100

# Sol rasante desde el noroeste
sol = bpy.data.lights.new("sol", "SUN")
sol.angle = math.radians(a.disco)
os_ = bpy.data.objects.new("sol", sol)
az = math.radians(a.az)
el = math.radians(a.el)
hacia_sol = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
os_.rotation_euler = hacia_sol.to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(os_)

# Cielo uniforme blanco (pase de oclusión ambiental)
mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
fondo = mundo.node_tree.nodes["Background"]
fondo.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
esc.world = mundo

# Cycles CPU (estable en 16 GB compartidos)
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
    exr_p = sal_dir / f"{a.nombre}_{pase}.exr"
    esc.render.filepath = str(exr_p)
    bpy.ops.render.render(write_still=True)
    arr = exr_a_npy(exr_p)
    out_npy = sal_dir / f"{a.nombre}_{pase}.npy"
    np.save(out_npy, arr.astype(np.float16))
    print(f"OK {out_npy.name}: {arr.shape}, mediana={float(np.median(arr)):.4f}, max={float(arr.max()):.4f}", flush=True)
