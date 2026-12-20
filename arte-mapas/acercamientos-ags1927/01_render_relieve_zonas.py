# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).
"""Renderiza en Blender Cycles pases de relieve (sol y cielo) de alta definición (sub=1) por zona.

Reutiliza los DEM alineados `z_gal.npy` y `z_cont.npy` (escala 0.5 respecto a la litografía AGS 1927
de 8833x7751 px) y recorta la región de interés (`caja` en coordenadas de `z_*.npy`) para obtener
4x más polígonos por km² que el render de hoja entera, sin agotar la memoria ni saturar el Mac.

Produce `<salida>_sol.png` y `<salida>_cielo.png` en escala de grises lineal de 16 bits.

Uso (siempre detrás del candado común y con 4 hilos):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock \\
    /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup \\
    -P 01_render_relieve_zonas.py -- '<json>'
"""
import os
import json
import math
import sys
from pathlib import Path
import numpy as np
import bpy

def _expandir(x):
    """Expande ${ENTREGAS}, ${ARTE_TRABAJO} y demás variables de entorno en las rutas de la configuración."""
    if isinstance(x, str):
        return os.path.expandvars(x)
    if isinstance(x, list):
        return [_expandir(v) for v in x]
    if isinstance(x, dict):
        return {k: _expandir(v) for k, v in x.items()}
    return x



def gaussian_fft(z, sigma_px):
    """Filtro gaussiano por FFT con relleno de borde (sin depender de scipy dentro de Blender)."""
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
    cfg = _expandir(cfg)

    out_prefix = cfg["salida"]
    m_px = float(cfg["m_px"])
    exag_gal = float(cfg.get("exag_gal", 9.0))
    exag_cont = float(cfg.get("exag_cont", 2.8))
    az = float(cfg.get("azimut", 310.0))
    el = float(cfg.get("elevacion", 14.0))
    diam = float(cfg.get("diametro_sol", 2.6))
    muestras = int(cfg.get("muestras", 48))
    bump = float(cfg.get("bump", 0.55))
    sigma_m = float(cfg.get("sigma_m", 950.0))
    sub = int(cfg.get("sub", 1))
    caja = cfg.get("caja")  # [x0, y0, x1, y1] en coordenadas de z_*.npy

    z_gal = np.load(cfg["z_gal"]).astype(np.float32)
    z_cont = np.load(cfg["z_cont"]).astype(np.float32)
    if caja is not None:
        x0, y0, x1, y1 = [int(v) for v in caja]
        z_gal = z_gal[y0:y1, x0:x1]
        z_cont = z_cont[y0:y1, x0:x1]

    if sub > 1:
        h0, w0 = z_gal.shape
        h1, w1 = (h0 // sub) * sub, (w0 // sub) * sub
        z_gal = z_gal[:h1, :w1].reshape(h1 // sub, sub, w1 // sub, sub).mean(axis=(1, 3))
        z_cont = z_cont[:h1, :w1].reshape(h1 // sub, sub, w1 // sub, sub).mean(axis=(1, 3))
        m_px *= sub

    # Suavizado «resolution bumping» separado por capa para no contaminar la línea de costa
    sigma_px = sigma_m / m_px
    if bump < 1.0:
        for arr in (z_gal, z_cont):
            if np.any(arr > 0.5):
                g = gaussian_fft(arr, sigma_px)
                arr[:] = np.where(arr > 0.5, np.maximum(0.0, g + bump * (arr - g)), 0.0)

    alt = (z_gal * exag_gal + z_cont * exag_cont) / m_px
    H, W = alt.shape
    print(f"Malla Blender: {W}x{H} (m_px={m_px:.2f}, max_alt={alt.max():.2f} u, exag_gal={exag_gal}, exag_cont={exag_cont}, bump={bump}, sigma_m={sigma_m})")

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

    mat = bpy.data.materials.new("mate")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    for k in ("Specular IOR Level", "Specular"):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = 0.0
    ob.data.materials.append(mat)

    sol = bpy.data.lights.new("sol", "SUN")
    sol.energy = 3.2
    sol.angle = math.radians(diam)
    so = bpy.data.objects.new("sol", sol)
    sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(90.0 - el), 0.0, math.radians(-(az + 180.0)))

    w = bpy.data.worlds.new("cielo")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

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

    # Pase 2: solo cielo
    bg.inputs["Strength"].default_value = 1.0
    sol.energy = 0.0
    sc.render.filepath = f"{out_prefix}_cielo.png"
    bpy.ops.render.render(write_still=True)

    meta = {
        "caja_z": caja,
        "ancho_px": W,
        "alto_px": H,
        "m_px": m_px,
        "sub": sub,
        "exag_gal": exag_gal,
        "exag_cont": exag_cont,
        "azimut": az,
        "elevacion": el,
        "diametro_sol": diam,
        "muestras": muestras,
        "bump": bump,
        "sigma_m": sigma_m,
    }
    Path(f"{out_prefix}_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"Render completado: {out_prefix}_sol.png, _cielo.png y _meta.json")


if __name__ == "__main__":
    main()
