# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""RECETA MÍNIMA de relieve «vintage» para volcanes de escudo (Galápagos). Copiable.

Hace dos pases de luz en gris, lineales, de 16 bits; luego `componer.py` los
multiplica sobre la piel del mapa (papel, curvas, textos). Uso, siempre en cola:

  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 4 \
    -P receta_blender.py -- --dem isla.npy --km-px 0.0334 --px 2000 --salida render/isla

  .venv/bin/python -I componer.py --sol render/isla_sol.png --cielo render/isla_cielo.png \
      --piel piel.png --tierra tierra.png --salida isla.png

  --dem     .npy float32 en METROS, fila 0 = norte, mar = 0 (o batimetría negativa).
            Ponle un margen de ~8 % alrededor del área visible: las sombras largas
            deben poder entrar desde fuera del cuadro. --margen dice cuánto es.
  --km-px   tamaño del píxel en km (1″ = 0,0309 km; en el ecuador 0,0003° = 0,0334 km).

Valores recomendados (banco de pruebas, dic. 2026):
  una isla:      --exag 4 --el 25 --az 315 --disco 3 --bump 0.5             (los de fábrica)
  archipiélago:  --exag 5 --el 25 --az 315 --disco 3 --bump 0.5 --mar 0.5
  y después componer.py (archipiélago: --cielo-peso 0.45).
Salen <salida>_sol.png y <salida>_cielo.png.
"""
import argparse
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--dem", required=True)
ap.add_argument("--km-px", type=float, required=True)
ap.add_argument("--margen", type=float, default=0.08)   # fracción a cada lado, fuera de cuadro
ap.add_argument("--exag", type=float, default=4.0)      # exageración vertical (6× ya tapa los flancos de sombra)
ap.add_argument("--az", type=float, default=315)        # de dónde viene el sol (315 = NO)
ap.add_argument("--el", type=float, default=25)         # altura del sol en grados
ap.add_argument("--disco", type=float, default=3.0)     # tamaño del sol: 3° = borde de sombra nítido pero no cortado
ap.add_argument("--bump", type=float, default=0.5)      # resolution bumping: peso del modelo fino
ap.add_argument("--sigma-km", type=float, default=1.2)  # suavizado del modelo general
ap.add_argument("--mar", type=float, default=1.0)       # factor de las profundidades (0,5 = mar a la mitad)
ap.add_argument("--px", type=int, default=2000)         # lado largo de la vista previa
ap.add_argument("--muestras", type=int, default=64)
ap.add_argument("--salida", required=True)
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])

# ---- 1. alturas: resolution bumping (Tom Patterson) -------------------------
# El modelo de 30 m de un volcán de escudo es casi todo rugosidad de lava; la
# forma del volcán, muy tendida, se pierde. Se mezcla con una versión muy suave
# (gaussiana de 1,2 km): la forma grande manda y la textura queda encima.
z = np.load(a.dem).astype(np.float32)
z = np.where(z < 0, z * a.mar, z)


def gauss(img, sig):
    """Gaussiano por FFT (el Python de Blender trae numpy pero no scipy)."""
    ny, nx = img.shape
    p = np.pad(img, ((0, ny), (0, nx)), mode="symmetric")
    ky = np.fft.fftfreq(p.shape[0])[:, None]
    kx = np.fft.rfftfreq(p.shape[1])[None, :]
    h = np.exp(-2 * (math.pi * sig) ** 2 * (kx * kx + ky * ky))
    return np.fft.irfft2(np.fft.rfft2(p) * h, s=p.shape)[:ny, :nx].astype(np.float32)


if a.bump < 1:
    gen = gauss(z, a.sigma_km / a.km_px)
    z = gen + a.bump * (z - gen)

# ---- 2. malla: una rejilla con un vértice por píxel (1 unidad = 1 km) -------
ny, nx = z.shape
W, H = (nx - 1) * a.km_px, (ny - 1) * a.km_px
co = np.zeros((ny, nx, 3), np.float32)
co[..., 0] = np.linspace(-W / 2, W / 2, nx)[None, :]
co[..., 1] = np.linspace(H / 2, -H / 2, ny)[:, None]
co[..., 2] = z * a.exag / 1000.0
idx = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)
quads = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).ravel()
nq = (ny - 1) * (nx - 1)
bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene
m = bpy.data.meshes.new("relieve")
m.vertices.add(nx * ny)
m.vertices.foreach_set("co", co.ravel())
m.loops.add(nq * 4)
m.loops.foreach_set("vertex_index", quads)
m.polygons.add(nq)
m.polygons.foreach_set("loop_start", np.arange(0, nq * 4, 4, dtype=np.int32))
m.polygons.foreach_set("loop_total", np.full(nq, 4, np.int32))
m.polygons.foreach_set("use_smooth", np.ones(nq, bool))
m.update(calc_edges=True)
esc.collection.objects.link(bpy.data.objects.new("relieve", m))

# material: difuso puro (Diffuse BSDF), gris claro. Sin especular = nada de «plástico».
mat = bpy.data.materials.new("yeso")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
dif.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
nt.links.new(dif.outputs["BSDF"], nt.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
m.materials.append(mat)

# ---- 3. cámara ortográfica cenital, solo sobre el área visible ---------------
cd = bpy.data.cameras.new("cam")
cd.type = "ORTHO"
vis_w, vis_h = W / (1 + 2 * a.margen), H / (1 + 2 * a.margen)
cd.ortho_scale = max(vis_w, vis_h)
cd.clip_end = 1000
cam = bpy.data.objects.new("cam", cd)
cam.location = (0, 0, 200)
esc.collection.objects.link(cam)
esc.camera = cam
r = esc.render
r.engine = "CYCLES"
r.resolution_x = a.px if vis_w >= vis_h else round(a.px * vis_w / vis_h)
r.resolution_y = a.px if vis_h > vis_w else round(a.px * vis_h / vis_w)
r.image_settings.color_mode = "BW"
r.image_settings.color_depth = "16"
esc.view_settings.view_transform = "Raw"          # lineal: el tono se pone en componer.py
cy = esc.cycles
try:
    pref = bpy.context.preferences.addons["cycles"].preferences
    pref.compute_device_type = "METAL"
    pref.get_devices()
    for d in pref.devices:
        d.use = True
    cy.device = "GPU"
except Exception:
    cy.device = "CPU"
cy.samples = a.muestras
cy.use_denoising = True
cy.diffuse_bounces = 1

# ---- 4. luces: sol bajo y cielo blanco, en pases separados ---------------------
sd = bpy.data.lights.new("sol", "SUN")
sd.angle = math.radians(a.disco)
sd.energy = 3.0
sol = bpy.data.objects.new("sol", sd)
az, el = math.radians(a.az), math.radians(a.el)
hacia = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
sol.rotation_euler = (-hacia).to_track_quat("-Z", "Y").to_euler()
esc.collection.objects.link(sol)
w = bpy.data.worlds.new("cielo")
w.use_nodes = True
fondo = w.node_tree.nodes["Background"]
esc.world = w

for pase, sol_vis, cielo in (("sol", True, 0.0), ("cielo", False, 1.0)):
    sol.hide_render = not sol_vis
    fondo.inputs["Strength"].default_value = cielo
    r.filepath = f"{a.salida}_{pase}.png"
    bpy.ops.render.render(write_still=True)
