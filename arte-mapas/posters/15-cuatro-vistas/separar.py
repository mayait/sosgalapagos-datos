# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Separación de una ilustración base en planchas vectoriales SVG (potrace) para impresión mokuhanga."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.cluster.vq import kmeans2
from skimage import color, filters, morphology, restoration

from paletas import INDIGO_COMUN, hex_a_rgb

ESCALA_TRAZO = 2  # 832x1248 -> 1664x2496 para trazos Bezier suaves con potrace
HORIZONTE_OBJETIVO = 0.678  # 1/3 desde la base (67,8 % desde arriba)


def detectar_horizonte_mar(img_rgb: np.ndarray, esperado: float = HORIZONTE_OBJETIVO) -> float:
    """Detecta la fila del horizonte marino en los bordes laterales de la imagen."""
    h, w, _ = img_rgb.shape
    borde = max(24, int(w * 0.08))
    franja = np.concatenate([img_rgb[:, :borde], img_rgb[:, -borde:]], axis=1).mean(axis=(1, 2))
    dy = np.abs(np.diff(franja))
    y0 = int(h * max(0.55, esperado - 0.08))
    y1 = int(h * min(0.80, esperado + 0.08))
    idx = int(np.argmax(dy[y0:y1]) + y0)
    return idx / h


def alinear_horizonte(img_rgb: np.ndarray, y_actual: float, y_obj: float = HORIZONTE_OBJETIVO) -> np.ndarray:
    """Desplaza suavemente la imagen en vertical para igualar la línea de horizonte entre las cuatro láminas."""
    h, w, _ = img_rgb.shape
    desp = int(round((y_obj - y_actual) * h))
    if abs(desp) <= 2:
        return img_rgb
    out = np.empty_like(img_rgb)
    if desp > 0:
        out[desp:] = img_rgb[: h - desp]
        # Extiende la franja superior del cielo suavemente
        out[:desp] = img_rgb[0:1]
    else:
        d = -desp
        out[: h - d] = img_rgb[d:]
        out[h - d :] = img_rgb[-1:]
    return out


def _escribir_pbm(mascara: np.ndarray, ruta: Path) -> None:
    """Escribe una máscara booleana como PBM binario (P4): True = negro (tinta)."""
    h, w = mascara.shape
    packed = np.packbits(mascara.astype(np.uint8), axis=1)
    with open(ruta, "wb") as f:
        f.write(f"P4\n{w} {h}\n".encode("ascii"))
        f.write(packed.tobytes())


def _vectorizar_pbm(args: tuple[np.ndarray, Path, int, float, float]) -> str:
    mascara, ruta_svg, turdsize, alphamax, opttol = args
    with tempfile.NamedTemporaryFile(suffix=".pbm", delete=False) as tf:
        pbm = Path(tf.name)
    try:
        _escribir_pbm(mascara, pbm)
        cmd = [
            "potrace",
            str(pbm),
            "-s",
            "-o",
            str(ruta_svg),
            "--turdsize",
            str(turdsize),
            "--alphamax",
            f"{alphamax:.2f}",
            "--opttolerance",
            f"{opttol:.2f}",
            "--unit",
            "10",
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        if pbm.exists():
            pbm.unlink()
    return ruta_svg.name


def _limpiar_etiquetas(etiquetas: np.ndarray, mascara_valida: np.ndarray, area_min: int = 18) -> np.ndarray:
    """Elimina motas diminutas asignándolas a la clase vecina mayoritaria."""
    out = etiquetas.copy()
    k_vals = [k for k in np.unique(out[mascara_valida]) if k >= 0]
    for k in k_vals:
        m = (out == k) & mascara_valida
        limpia = morphology.remove_small_objects(m, max_size=area_min)
        peq = m & (~limpia)
        if np.any(peq):
            out[peq] = -2  # marcar para relleno por vecino más cercano
    huecos = (out == -2) & mascara_valida
    if np.any(huecos):
        buenos = (out >= 0) & mascara_valida
        if np.any(buenos):
            _, indices = ndimage.distance_transform_edt(~buenos, return_indices=True)
            out[huecos] = out[indices[0][huecos], indices[1][huecos]]
    return out


def _extraer_cielo(lab: np.ndarray, L: np.ndarray, y_h: int, modo: str) -> np.ndarray:
    """Detecta la zona lisa de cielo / niebla superior que se imprimirá con degradado bokashi."""
    h, w = L.shape
    grad = filters.sobel(L)
    blackhat = ndimage.grey_closing(L, size=7) - L

    # Perfil de referencia del cielo a partir de los bordes limpios y filas superiores
    cielo_ref = np.zeros((y_h, 3), dtype=np.float32)
    borde = max(16, int(w * 0.04))
    for y in range(y_h):
        muestras = np.concatenate([lab[y, :borde], lab[y, -borde:]], axis=0)
        cielo_ref[y] = np.median(muestras, axis=0)
    # Suaviza el perfil vertical para evitar saltos si una roca o árbol toca el borde
    for c in range(3):
        cielo_ref[:, c] = ndimage.gaussian_filter1d(cielo_ref[:, c], sigma=max(8, h // 90))

    d_cielo = np.linalg.norm(lab[:y_h] - cielo_ref[:, None, :], axis=2)

    if modo == "bosque_niebla":
        # En Santa Cruz el cielo y la garúa se filtran entre las copas de Scalesia
        # Buscamos píxeles claros, lisos y poco saturados arriba del horizonte
        chroma = np.hypot(lab[:y_h, :, 1], lab[:y_h, :, 2])
        cand = (L[:y_h] > 76.0) & (chroma < 14.0) & (blackhat[:y_h] < 5.5) & (grad[:y_h] < 4.5)
        # También el cielo puro en la parte superior aunque sea algo más azul-gris
        cand |= (d_cielo < 11.0) & (L[:y_h] > 68.0) & (blackhat[:y_h] < 4.5) & (grad[:y_h] < 3.5)
        # Limpiar pequeñas islas
        cand = morphology.opening(cand, morphology.disk(1))
        cand = morphology.remove_small_objects(cand, max_size=120)
        cand = morphology.remove_small_holes(cand, max_size=90)
        mascara = np.zeros((h, w), dtype=bool)
        mascara[:y_h] = cand
        return mascara

    if modo == "noche_luna":
        # En Fernandina el cielo nocturno es índigo oscuro liso (excluimos la luna brillante y el horizonte)
        cand = (d_cielo < 12.0) & (blackhat[:y_h] < 4.5) & (grad[:y_h] < 3.2)
        # Flood-fill conectado con la parte superior del cielo
        etq, _ = ndimage.label(cand)
        semillas = np.unique(etq[: max(10, h // 80), :])
        semillas = semillas[semillas > 0]
        cielo = np.isin(etq, semillas)
        cielo = morphology.remove_small_holes(cielo, max_size=40)
        mascara = np.zeros((h, w), dtype=bool)
        mascara[:y_h] = cielo
        return mascara

    # mar_abierto (León Dormido, Bartolomé): cielo liso conectado a la parte superior
    cand = (d_cielo < 13.5) & (blackhat[:y_h] < 4.8) & (grad[:y_h] < 3.8)
    etq, _ = ndimage.label(cand)
    semillas = np.unique(etq[: max(12, h // 60), :])
    semillas = semillas[semillas > 0]
    cielo = np.isin(etq, semillas)
    # Rellena micro-agujeros de ruido pero conserva aves (que son oscuras)
    peq_agujeros = morphology.remove_small_holes(cielo, max_size=35) & (~cielo)
    oscuro = L[:y_h] < 55.0
    cielo = cielo | (peq_agujeros & (~oscuro))
    mascara = np.zeros((h, w), dtype=bool)
    mascara[:y_h] = cielo
    return mascara


def _extraer_agua_base(lab: np.ndarray, L: np.ndarray, y_h: int, modo: str) -> np.ndarray:
    """Detecta el agua lisa de fondo debajo del horizonte (base para bokashi de agua)."""
    h, w = L.shape
    mascara = np.zeros((h, w), dtype=bool)
    if modo == "bosque_niebla":
        return mascara  # En Santa Cruz debajo del horizonte hay pradera, helechos y tortuga

    grad = filters.sobel(L)
    blackhat = ndimage.grey_closing(L, size=7) - L
    sub = lab[y_h:]
    borde = max(20, int(w * 0.06))
    # El agua abierta sin reflejos de roca está típicamente en los bordes laterales o en la mediana clara
    ref = np.zeros((h - y_h, 3), dtype=np.float32)
    for dy in range(h - y_h):
        muestras = np.concatenate([sub[dy, :borde], sub[dy, -borde:]], axis=0)
        ref[dy] = np.median(muestras, axis=0)
    for c in range(3):
        ref[:, c] = ndimage.gaussian_filter1d(ref[:, c], sigma=max(10, h // 80))

    d_agua = np.linalg.norm(sub - ref[:, None, :], axis=2)
    # Agua lisa cerca del tono base (deja reflejos oscuros, reflejos cálidos y lava fuera para vectorizarlos)
    umbral = 10.5 if modo == "mar_abierto" else 9.0
    agua = (d_agua < umbral) & (blackhat[y_h:] < 5.0) & (grad[y_h:] < 4.5)
    agua = morphology.remove_small_objects(agua, max_size=120)
    mascara[y_h:] = agua
    return mascara


def _extraer_clave(L: np.ndarray, mascara_cielo: np.ndarray, modo: str) -> np.ndarray:
    """Extrae la plancha clave (sumi-han): líneas finas oscuras de tinta gris azulada."""
    # Black-hat multiescala: resalta trazos finos y medios oscuros sin manchar planos oscuros uniformes
    bh_fino = ndimage.grey_closing(L, size=5) - L
    bh_medio = ndimage.grey_closing(L, size=11) - L

    # En la noche la luminancia general es más baja, ajustamos el techo de luminancia
    L_techo = 54.0 if modo != "noche_luna" else 40.0
    t_fino = 10.5 if modo != "noche_luna" else 8.0
    t_medio = 16.5 if modo != "noche_luna" else 12.5

    lineas = ((bh_fino > t_fino) & (L < L_techo)) | ((bh_medio > t_medio) & (L < L_techo - 8.0))
    # También siluetas ultrafinamente oscuras (p. ej. aves en el cielo o pupilas/grietas muy marcadas)
    aves_cielo = mascara_cielo & (L < 55.0) & (bh_medio > 12.0)
    lineas = (lineas & (~mascara_cielo)) | aves_cielo

    # Eliminar micro-motas aisladas
    lineas = morphology.remove_small_objects(lineas, max_size=10)
    return lineas


def _clusterizar_region(
    rgb: np.ndarray,
    lab: np.ndarray,
    mascara: np.ndarray,
    k: int,
    semilla: int,
    armonizar_indigo: float,
) -> list[dict]:
    """Agrupa los píxeles de una región en k tintas planas CIELAB y devuelve máscaras ordenadas de clara a oscura."""
    coords = np.nonzero(mascara)
    n_pix = len(coords[0])
    if n_pix < 200 or k <= 0:
        return []

    datos_lab = lab[coords]
    # Submuestreo determinista para kmeans2 rápido y reproducible
    rng = np.random.default_rng(semilla)
    if n_pix > 80_000:
        sel = rng.choice(n_pix, size=80_000, replace=False)
        muestra = datos_lab[sel]
    else:
        muestra = datos_lab

    # Inicialización determinista por cuantiles de luminancia
    L_m = muestra[:, 0]
    qs = np.linspace(0.05, 0.95, k)
    init = np.zeros((k, 3), dtype=np.float32)
    for i, q in enumerate(qs):
        target = np.quantile(L_m, q)
        idx = int(np.argmin(np.abs(L_m - target)))
        init[i] = muestra[idx]

    centroides, _ = kmeans2(muestra.astype(np.float32), init, iter=25, minit="matrix")
    # Asigna todos los píxeles al centroide más cercano en CIELAB
    dists = np.linalg.norm(datos_lab[:, None, :] - centroides[None, :, :], axis=2)
    asign = np.argmin(dists, axis=1)

    mapa = np.full(mascara.shape, -1, dtype=np.int32)
    mapa[coords] = asign
    mapa = _limpiar_etiquetas(mapa, mascara, area_min=22)

    indigo_rgb = np.array(hex_a_rgb(INDIGO_COMUN), dtype=np.float32)
    planchas = []
    for cid in range(k):
        m = mapa == cid
        if np.count_nonzero(m) < 40:
            continue
        rgb_med = np.median(rgb[m], axis=0).astype(np.float32)
        L_med = float(np.median(lab[m, 0]))
        # Armonización sutil con el índigo común #2F4A63 en los tonos medios-oscuros (cohesión de serie)
        peso_ind = armonizar_indigo * float(np.clip((75.0 - L_med) / 60.0, 0.0, 1.0))
        rgb_arm = rgb_med * (1.0 - peso_ind) + indigo_rgb * peso_ind
        planchas.append(
            {
                "mascara": m,
                "rgb": [float(x) for x in np.clip(rgb_arm, 0.0, 1.0)],
                "luminancia": L_med,
            }
        )

    # Ordena de más clara a más oscura (orden real de impresión en madera)
    planchas.sort(key=lambda p: p["luminancia"], reverse=True)
    # Normaliza rango de luminancia 0..1 dentro del grupo (0 = más oscura, 1 = más clara)
    if len(planchas) > 1:
        L_min = min(p["luminancia"] for p in planchas)
        L_max = max(p["luminancia"] for p in planchas)
        for p in planchas:
            p["nivel_luz"] = (p["luminancia"] - L_min) / max(1e-5, L_max - L_min)
    elif planchas:
        planchas[0]["nivel_luz"] = 0.5
    return planchas


def separar_escena(
    ruta_imagen: Path,
    dir_salida: Path,
    clave_escena: str,
    receta: dict,
    forzar: bool = False,
) -> Path:
    """Separa una ilustración en planchas SVG vectoriales con potrace y guarda planchas.json."""
    dir_salida.mkdir(parents=True, exist_ok=True)
    manifiesto_path = dir_salida / "planchas.json"
    if manifiesto_path.exists() and not forzar:
        return manifiesto_path

    im_orig = Image.open(ruta_imagen).convert("RGB")
    w0, h0 = im_orig.size
    arr0 = np.asarray(im_orig, dtype=np.float32) / 255.0

    modo = receta["modo_cielo"]
    if modo in ("mar_abierto", "noche_luna"):
        y_det = detectar_horizonte_mar(arr0, receta.get("horizonte", HORIZONTE_OBJETIVO))
        arr0 = alinear_horizonte(arr0, y_det, HORIZONTE_OBJETIVO)
    else:
        y_det = HORIZONTE_OBJETIVO

    # Reescalado 2x para trazado Bezier fino + filtrado TV que elimina ruido JPEG y conserva bordes
    w, h = w0 * ESCALA_TRAZO, h0 * ESCALA_TRAZO
    im_2x = Image.fromarray((np.clip(arr0, 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
    rgb_raw = np.asarray(im_2x, dtype=np.float32) / 255.0
    rgb_suave = restoration.denoise_tv_chambolle(rgb_raw, weight=0.045, channel_axis=-1).astype(np.float32)

    lab_suave = color.rgb2lab(rgb_suave).astype(np.float32)
    lab_raw = color.rgb2lab(rgb_raw).astype(np.float32)
    L_suave = lab_suave[:, :, 0]
    L_raw = lab_raw[:, :, 0]
    y_h = int(round(HORIZONTE_OBJETIVO * h))

    # 1. Máscaras de cielo y agua lisa (bokashi por código)
    mascara_cielo = _extraer_cielo(lab_suave, L_suave, y_h, modo)
    mascara_agua_base = _extraer_agua_base(lab_suave, L_suave, y_h, modo)

    # 2. Plancha clave (sumi-han) sobre la imagen sin suavizar excesivamente para mantener líneas finísimas
    mascara_clave = _extraer_clave(L_raw, mascara_cielo, modo)

    # 3. Separación en planchas de color (sujeto y reflejos por separado cuando hay mar abierto)
    k_total = int(receta.get("num_planchas", 10))
    arm = float(receta.get("armonizar_indigo", 0.12))
    tareas_svg: list[tuple[np.ndarray, Path, int, float, float]] = []
    planchas_meta: list[dict] = []

    if modo in ("mar_abierto", "noche_luna"):
        # Separamos sujeto (rocas/pináculo/lava/iguanas) y reflejos en el agua
        # El sujeto es todo lo que no es cielo arriba del horizonte (+ posible roca/lava saliendo del horizonte)
        m_sujeto = (~mascara_cielo) & (~mascara_agua_base)
        m_arriba = np.zeros((h, w), dtype=bool)
        m_arriba[: y_h + int(h * 0.025)] = True
        if modo == "noche_luna":
            # En Fernandina la lava e iguanas están abajo; distinguimos reflejos de agua vs roca/lava por posición/luminancia
            m_suj = m_sujeto
            m_ref = np.zeros((h, w), dtype=bool)
            k_suj, k_ref = k_total, 0
        else:
            m_suj = m_sujeto & m_arriba
            m_ref = m_sujeto & (~m_arriba)
            k_suj = max(6, k_total - 3)
            k_ref = k_total - k_suj
    else:
        m_suj = ~mascara_cielo
        m_ref = np.zeros((h, w), dtype=bool)
        k_suj, k_ref = k_total, 0

    planchas_suj = _clusterizar_region(rgb_suave, lab_suave, m_suj, k_suj, semilla=42, armonizar_indigo=arm)
    planchas_ref = _clusterizar_region(rgb_suave, lab_suave, m_ref, k_ref, semilla=99, armonizar_indigo=arm)

    # Atrapado (trapping) sin rendijas blancas:
    # - Primero guardamos una plancha base del sujeto en su tono más claro (cubre 100 % de la silueta)
    # - Cada plancha posterior se dilata 1 px dentro de su región para solapar ligeramente bajo la plancha siguiente/clave
    disco_trap = morphology.disk(1)

    # Máscara de cielo (vectorizada para borde nítido entre cielo bokashi y rocas/árboles)
    tareas_svg.append((mascara_cielo, dir_salida / "mascara_cielo.svg", 6, 1.0, 0.2))
    # Silueta total del sujeto erosionada 1 px para que nunca asome un borde claro fuera del contorno clave
    if np.any(m_suj):
        m_sil_in = morphology.erosion(m_suj, disco_trap)
        tareas_svg.append((m_sil_in, dir_salida / "silueta_sujeto.svg", 6, 1.0, 0.2))

    idx_plancha = 1
    for grupo, lista, region_mask in [("sujeto", planchas_suj, m_suj), ("reflejo", planchas_ref, m_ref)]:
        # Atrapado jerárquico limpio: cada plancha i solo se dilata hacia las planchas posteriores (> i),
        # que luego la cubren limpiamente: CERO rendijas blancas y CERO halos dobles en los bordes.
        for i, p in enumerate(lista):
            m = p["mascara"]
            if i < len(lista) - 1:
                posteriores = np.zeros_like(m)
                for q in lista[i + 1 :]:
                    posteriores |= q["mascara"]
                m_trap = m | (morphology.dilation(m, disco_trap) & posteriores)
            else:
                m_trap = m
            nombre = f"plancha_{idx_plancha:02d}_{grupo}.svg"
            tareas_svg.append((m_trap, dir_salida / nombre, 5, 1.0, 0.2))
            planchas_meta.append(
                {
                    "archivo": nombre,
                    "grupo": grupo,
                    "rgb": p["rgb"],
                    "luminancia": p["luminancia"],
                    "nivel_luz": p["nivel_luz"],
                }
            )
            idx_plancha += 1

    # Plancha clave (sumi-han) con mayor fidelidad en curvas finas
    tareas_svg.append((mascara_clave, dir_salida / "plancha_clave.svg", 3, 1.1, 0.15))

    # Vectorización en paralelo usando todos los núcleos de la Mac
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 8) as pool:
        list(pool.map(_vectorizar_pbm, tareas_svg))

    manifiesto = {
        "escena": clave_escena,
        "fuente": str(ruta_imagen),
        "tam_trazo": [w, h],
        "horizonte_frac": HORIZONTE_OBJETIVO,
        "horizonte_detectado_orig": float(y_det),
        "modo_cielo": modo,
        "tiene_silueta_sujeto": bool(np.any(m_suj)),
        "rgb_base_sujeto": planchas_suj[0]["rgb"] if planchas_suj else [0.85, 0.82, 0.78],
        "num_planchas_color": len(planchas_meta),
        "planchas": planchas_meta,
    }
    manifiesto_path.write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifiesto_path
