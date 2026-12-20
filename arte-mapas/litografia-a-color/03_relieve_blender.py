# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).
"""Renderiza en Blender Cycles el sombreado del relieve (dos pases: solo sol y solo cielo).

Recibe `z_gal.npy` y `z_cont.npy` (o un único `z.npy`) alineados a la hoja entera y produce
`<prefijo>_sol.png` y `<prefijo>_cielo.png` en gris lineal de 16 bits, listos para componerse en
luz lineal sobre la litografía original sin tocar la tinta.

Uso (siempre detrás del candado común y con 4 hilos):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
    /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup \
    -P 03_relieve_blender.py -- <cfg_json>
"""
import json
import math
import sys
from pathlib import Path
import numpy as np
import bpy


def gaussian_fft(z, sigma_px):
    """Filtro gaussiano por FFT con relleno de borde (sin depender de scipy en el Python de Blender)."""
    if sigma_px <= 0.1:
        return z
    p = min(max(int(3 * sigma_px) + 1, 1), max(z.shape) // 4)
    zp = np.pad(z, p, mode="edge")
    fy = np.fft.fftfreq(zp.shape[0])[:, None]
    fx = np.fft.rfftfreq(zp.shape[1])[None, :]
    k = np.exp(-2.0 * (np.pi * sigma_px) ** 2 * (fx * fx + fy * fy))
    g = np.fft.irfft2(np.fft.rfft2(zp) * k, s=zp.shape)
    return g[p:-p, p:-p].astype(np.float32)


def main():
    raw_arg = sys.argv[sys.argv.index("--") + 1]
    cfg = json.loads(raw_arg) if raw_arg.strip().startswith("{") else json.loads(Path(raw_arg).read_text())

    out_prefix = cfg["salida"]
    m_px = float(cfg["m_px"])
    exag_gal = float(cfg.get("exag_gal", 8.0))
    exag_cont = float(cfg.get("exag_cont", 3.5))
    az = float(cfg.get("azimut", 315.0))
    el = float(cfg.get("elevacion", 18.0))
    diam = float(cfg.get("diametro_sol", 3.5))
    muestras = int(cfg.get("muestras", 48))
    bump = float(cfg.get("bump", 0.45))
    sigma_m = float(cfg.get("sigma_m", 1400.0))
    sub = int(cfg.get("sub", 1))
    modo_malla = cfg.get("modo", "completo")  # "completo" o "recorte"
    caja = cfg.get("caja")  # opcional: [x0, y0, x1, y1] en coordenadas de z_*.npy

    z_gal = np.load(cfg["z_gal"]).astype(np.float32)
    z_cont = np.load(cfg["z_cont"]).astype(np.float32)
    if caja is not None:
        x0, y0, x1, y1 = [int(v) for v in caja]
        z_gal = z_gal[y0:y1, x0:x1]
        z_cont = z_cont[y0:y1, x0:x1]

    if sub > 1:
        # Submuestreo con promedio por bloque para evitar escalones/aliasing
        h0, w0 = z_gal.shape
        h1, w1 = (h0 // sub) * sub, (w0 // sub) * sub
        z_gal = z_gal[:h1, :w1].reshape(h1 // sub, sub, w1 // sub, sub).mean(axis=(1, 3))
        z_cont = z_cont[:h1, :w1].reshape(h1 // sub, sub, w1 // sub, sub).mean(axis=(1, 3))
        m_px *= sub

    # Suavizado «resolution bumping» (Patterson) separado por región para que la costa no se difumine con ceros del otro lado
    sigma_px = sigma_m / m_px
    if bump < 1.0:
        for arr in (z_gal, z_cont):
            g = gaussian_fft(arr, sigma_px)
            arr[:] = np.where(arr > 0.5, np.maximum(0.0, g + bump * (arr - g)), 0.0)

    # Altura en unidades de Blender (1 px = 1 unidad)
    alt = (z_gal * exag_gal + z_cont * exag_cont) / m_px
    H, W = alt.shape
    print(f"Malla Blender: {W}x{H} (m_px={m_px:.1f}, max_alt={alt.max():.2f} u, exag_gal={exag_gal}, exag_cont={exag_cont})")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    xs = np.arange(W, dtype=np.float32) - (W - 1) / 2.0
    ys = (H - 1) / 2.0 - np.arange(H, dtype=np.float32)
    X, Y = np.meshgrid(xs, ys)
    verts = np.stack([X, Y, alt], axis=-1).reshape(-1, 3)
    ii = np.arange(H * W, dtype=np.int32).reshape(H, W)
    q = np.stack([ii[:-1, :-1], ii[1:, :-1], ii[1:, 1:], ii[:-1, 1:]], axis=-1).reshape(-1, 4)

    me = bpy.data.meshes.new("relieve")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(q.size)
    me.loops.foreach_set("vertex_index", q.ravel())
    me.polygons.add(len(q))
    me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(q), 4, dtype=np.int32))
    me.update()
    me.polygons.foreach_set("use_smooth", np.ones(len(q), dtype=bool))
    ob = bpy.data.objects.new("relieve", me)
    sc.collection.objects.link(ob)

    # Material mate blanco puro
    mat = bpy.data.materials.new("mate")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    for k in ("Specular IOR Level", "Specular"):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = 0.0
    ob.data.materials.append(mat)

    # Sol direccional desde el noroeste
    sol = bpy.data.lights.new("sol", "SUN")
    sol.energy = 3.2
    sol.angle = math.radians(diam)
    so = bpy.data.objects.new("sol", sol)
    sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(90.0 - el), 0.0, math.radians(-(az + 180.0)))

    # Mundo blanco uniforme para pase de oclusión ambiental / cielo
    w = bpy.data.worlds.new("cielo")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

    # Cámara ortográfica cenital exactamente ajustada al raster
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = max(W, H)
    cd.clip_end = 100000.0
    co = bpy.data.objects.new("cam", cd)
    co.location = (0.0, 0.0, 8000.0)
    sc.collection.objects.link(co)
    sc.camera = co

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 4
    sc.cycles.samples = muestras
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.015
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 2
    sc.cycles.diffuse_bounces = 1

    sc.render.resolution_x = W
    sc.render.resolution_y = H
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Raw"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "BW"
    sc.render.image_settings.color_depth = "16"

    # Pase 1: solo sol
    bg.inputs["Strength"].default_value = 0.0
    sol.energy = 3.2
    sc.render.filepath = f"{out_prefix}_sol.png"
    bpy.ops.render.render(write_still=True)

    # Pase 2: solo cielo (oclusión / relleno suave)
    bg.inputs["Strength"].default_value = 1.0
    sol.energy = 0.0
    sc.render.filepath = f"{out_prefix}_cielo.png"
    bpy.ops.render.render(write_still=True)
    print(f"Render completado: {out_prefix}_sol.png y _cielo.png")


if __name__ == "__main__":
    main()
