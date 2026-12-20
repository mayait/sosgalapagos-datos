# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).
"""Detecta al píxel las líneas de retícula y marcos de la hoja AGS 1927 (Rio Mira – Islas Galápagos)."""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def encontrar_linea_v(gris, x_aprox, y0, y1, radio=90):
    banda = gris[y0:y1, max(0, x_aprox - radio):x_aprox + radio]
    perfil = np.median(banda, axis=0)
    idx = int(np.argmin(perfil))
    return max(0, x_aprox - radio) + idx, float(perfil[idx])


def encontrar_linea_h(gris, y_aprox, x0, x1, radio=90):
    banda = gris[max(0, y_aprox - radio):y_aprox + radio, x0:x1]
    perfil = np.median(banda, axis=1)
    idx = int(np.argmin(perfil))
    return max(0, y_aprox - radio) + idx, float(perfil[idx])


def main():
    img_path = Path(sys.argv[1])
    out_json = Path(sys.argv[2])
    im = Image.open(img_path).convert("L")
    W, H = im.size
    gris = np.asarray(im, dtype=np.float32)

    def refinar_v_en_tramos(x_ap, tramos, radio=100):
        return [[y0, y1, *encontrar_linea_v(gris, x_ap, y0, y1, radio=radio)] for y0, y1 in tramos]

    def refinar_h_en_tramos(y_ap, tramos, radio=100):
        return [[x0, x1, *encontrar_linea_h(gris, y_ap, x0, x1, radio=radio)] for x0, x1 in tramos]

    def detectar_borde_marco_v(x0, x1, y0, y1):
        perfil = np.median(gris[y0:y1, x0:x1], axis=0)
        return (np.where(perfil < np.median(perfil) - 35)[0] + x0).tolist()

    def detectar_borde_marco_h(y0, y1, x0, x1):
        perfil = np.median(gris[y0:y1, x0:x1], axis=1)
        return (np.where(perfil < np.median(perfil) - 35)[0] + y0).tolist()

    # Galápagos inset: meridianos -91, -90 y paralelos +1, 0, -1 (leídos de la cuadrícula)
    gal_mer = {
        "-91.0": refinar_v_en_tramos(2100, [(1400, 2600), (2600, 3800), (3800, 5000)], radio=120),
        "-90.0": refinar_v_en_tramos(3310, [(1400, 2600), (2600, 3800), (3800, 5000)], radio=120),
    }
    gal_par = {
        "1.0": refinar_h_en_tramos(2050, [(1100, 2300), (2300, 3500), (3500, 4400)], radio=120),
        "0.0": refinar_h_en_tramos(3175, [(1100, 2300), (2300, 3500), (3500, 4400)], radio=120),
        "-1.0": refinar_h_en_tramos(4295, [(1100, 2300), (2300, 3500), (3500, 4400)], radio=120),
    }
    # Marcos interiores y exteriores del recuadro de Galápagos
    gal_frames = {
        "left": detectar_borde_marco_v(700, 920, 1400, 5000),
        "right": detectar_borde_marco_v(4400, 4660, 1400, 5000),
        "top": detectar_borde_marco_h(920, 1180, 1200, 4200),
        "bottom": detectar_borde_marco_h(5350, 5660, 1200, 4200),
    }

    # Mapa principal: 84W..78W, 0..4N (ver en cuadrícula: 80W ~5750, 79W ~7070, 78W ~8390; 1N ~4420, 2N ~3090, 3N ~1770)
    main_mer = {
        "-80.0": refinar_v_en_tramos(5750, [(600, 2000), (2000, 3500), (3500, 5200)], radio=140),
        "-79.0": refinar_v_en_tramos(7070, [(600, 2000), (2000, 3500), (3500, 5200)], radio=140),
        "-81.0": refinar_v_en_tramos(4440, [(600, 950)], radio=140),
    }
    main_par = {
        "3.0": refinar_h_en_tramos(1770, [(4700, 6200), (6200, 7700)], radio=140),
        "2.0": refinar_h_en_tramos(3090, [(4700, 6200), (6200, 7700)], radio=140),
        "1.0": refinar_h_en_tramos(4420, [(4700, 6200), (6200, 7700)], radio=140),
    }
    main_frames = {
        "left": detectar_borde_marco_v(350, 560, 800, 5200),
        "right": detectar_borde_marco_v(8320, 8550, 800, 5200),
        "top": detectar_borde_marco_h(340, 560, 4700, 8200),
        "bottom": detectar_borde_marco_h(5620, 5860, 4700, 8200),
    }

    print("GAL mer:", json.dumps(gal_mer))
    print("GAL par:", json.dumps(gal_par))
    print("GAL frames:", {k: (v[:10], "...", v[-10:]) if len(v) > 20 else v for k, v in gal_frames.items()})
    print("MAIN mer:", json.dumps(main_mer))
    print("MAIN par:", json.dumps(main_par))
    print("MAIN frames:", {k: (v[:10], "...", v[-10:]) if len(v) > 20 else v for k, v in main_frames.items()})

    out_json.write_text(json.dumps({
        "W": W, "H": H,
        "gal_mer": gal_mer, "gal_par": gal_par, "gal_frames": gal_frames,
        "main_mer": main_mer, "main_par": main_par, "main_frames": main_frames,
    }, indent=2))


if __name__ == "__main__":
    main()
