# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Paso 3: render de luz en Blender Cycles (dos pases lineales de 16 bits: sol y cielo).

Reutiliza la receta probada del banco de relieve de Art Galápagos (PR #157 y #158):
  - Resolution bumping (Tom Patterson, sigma = 1,2 km, peso fino = 0,50) para que se lea
    tanto la forma monumental del volcán como sus cráteres y escarpes.
  - Sol rasante desde el noroeste (315°, altura 24°, disco solar 3,0°) y pase de cielo
    difuso independiente, renderizados en Cycles CPU con 4 hilos detrás del candado común.
  - Cámara ortográfica cenital encuadrada exactamente en el marco interior del cuadrángulo
    (recortando el 10 % de margen exterior del DEM, que solo sirve para proyectar sombras).
  - Admite --subventana u0,v0,u1,v1 (en fracciones [0,1] del marco interior) para renderizar
    recortes exactos al 100 % del tamaño de impresión sin renderizar la lámina entera.

Uso (siempre detrás del candado común y con 4 hilos):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 4 \
    -P 03_relieve_blender.py -- --dem datos/dem/santa_cruz_dem.npy --m-px 31.0 \
    --margen 0.10 --exag 4.2 --ancho 1202 --alto 1568 --salida render/santa_cruz_2000
"""
import argparse
import math
import sys

import bpy
import numpy as np


def gauss_fft(img, sig):
    ny, nx = img.shape
    p = max(4, min(int(3 * sig) + 1, min(ny, nx) // 2))
    zp = np.pad(img, p, mode="edge")
    ky = np.fft.fftfreq(zp.shape[0])[:, None]
    kx = np.fft.rfftfreq(zp.shape[1])[None, :]
    h = np.exp(-2.0 * (math.pi * sig) ** 2 * (kx * kx + ky * ky))
    return np.fft.irfft2(np.fft.rfft2(zp) * h, s=zp.shape)[p:-p, p:-p].astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dem", required=True)
    ap.add_argument("--m-px", type=float, required=True)
    ap.add_argument("--margen", type=float, default=0.10)
    ap.add_argument("--exag", type=float, default=4.2)
    ap.add_argument("--az", type=float, default=315.0)
    ap.add_argument("--el", type=float, default=24.0)
    ap.add_argument("--disco", type=float, default=3.0)
    ap.add_argument("--bump", type=float, default=0.50)
    ap.add_argument("--sigma-km", type=float, default=1.2)
    ap.add_argument("--ancho", type=int, required=True)
    ap.add_argument("--alto", type=int, required=True)
    ap.add_argument("--muestras", type=int, default=64)
    ap.add_argument("--subventana", default=None, help="u0,v0,u1,v1 en [0,1] del marco interior (v=0 arriba)")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])

    z = np.load(a.dem).astype(np.float32)
    z[z < 0] = 0.0
    tierra = z > 0.5

    # Resolution bumping (Tom Patterson): forma grande + textura volcánica controlada
    if a.bump < 1.0:
        sig_px = (a.sigma_km * 1000.0) / a.m_px
        gen = gauss_fft(z, sig_px)
        z = np.where(tierra, np.maximum(0.0, gen + a.bump * (z - gen)), 0.0).astype(np.float32)

    # Malla en kilómetros (1 unidad Blender = 1 km)
    ny, nx = z.shape
    km_px = a.m_px / 1000.0
    W_tot = (nx - 1) * km_px
    H_tot = (ny - 1) * km_px

    co = np.zeros((ny, nx, 3), np.float32)
    co[..., 0] = np.linspace(-W_tot / 2.0, W_tot / 2.0, nx)[None, :]
    co[..., 1] = np.linspace(H_tot / 2.0, -H_tot / 2.0, ny)[:, None]
    co[..., 2] = z * a.exag / 1000.0

    idx = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)
    quads = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).ravel()
    nq = (ny - 1) * (nx - 1)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    me = bpy.data.meshes.new("relieve")
    me.vertices.add(nx * ny)
    me.vertices.foreach_set("co", co.ravel())
    me.loops.add(nq * 4)
    me.loops.foreach_set("vertex_index", quads)
    me.polygons.add(nq)
    me.polygons.foreach_set("loop_start", np.arange(0, nq * 4, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(nq, 4, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(nq, bool))
    me.update(calc_edges=True)
    ob = bpy.data.objects.new("relieve", me)
    sc.collection.objects.link(ob)

    # Material yeso difuso puro (sin especular = aspecto papel/talla)
    mat = bpy.data.materials.new("yeso")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
    dif.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1.0)
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(dif.outputs["BSDF"], out_n.inputs["Surface"])
    ob.data.materials.append(mat)

    # Sol bajo desde el noroeste
    sol = bpy.data.lights.new("sol", "SUN")
    sol.energy = 3.0
    sol.angle = math.radians(a.disco)
    so = bpy.data.objects.new("sol", sol)
    sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(90.0 - a.el), 0.0, math.radians(-(a.az + 180.0)))

    # Mundo blanco (cielo difuso)
    w = bpy.data.worlds.new("cielo")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    bg.inputs["Strength"].default_value = 0.0

    # Marco interior (sin el padding de sombras)
    W_in = W_tot / (1.0 + 2.0 * a.margen)
    H_in = H_tot / (1.0 + 2.0 * a.margen)

    if a.subventana:
        u0, v0, u1, v1 = [float(v) for v in a.subventana.split(",")]
        cx = (-W_in / 2.0) + ((u0 + u1) / 2.0) * W_in
        cy = (H_in / 2.0) - ((v0 + v1) / 2.0) * H_in
        vis_w = (u1 - u0) * W_in
        vis_h = (v1 - v0) * H_in
    else:
        cx, cy = 0.0, 0.0
        vis_w, vis_h = W_in, H_in

    cam_d = bpy.data.cameras.new("cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = max(vis_w, vis_h)
    cam_d.clip_start = 0.1
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("cam", cam_d)
    cam.location = (cx, cy, 500.0)
    sc.collection.objects.link(cam)
    sc.camera = cam

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = a.muestras
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2
    sc.render.resolution_x = a.ancho
    sc.render.resolution_y = a.alto
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "BW"

    # Pase 1: sol directo
    bg.inputs["Strength"].default_value = 0.0
    sol.energy = 3.0
    sc.render.filepath = a.salida + "_sol.png"
    bpy.ops.render.render(write_still=True)

    # Pase 2: cielo (oclusión ambiental)
    sol.energy = 0.0
    bg.inputs["Strength"].default_value = 1.0
    sc.render.filepath = a.salida + "_cielo.png"
    bpy.ops.render.render(write_still=True)

    print("OK Blender:", a.salida, a.ancho, "x", a.alto)


if __name__ == "__main__":
    main()
