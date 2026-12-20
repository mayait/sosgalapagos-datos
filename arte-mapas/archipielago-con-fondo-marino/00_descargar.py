# Art Galápagos · Archipiélago con fondo marino (AGS 1927 N.A-17)
# Autoría: SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya · Apache 2.0
"""Descarga los escaneos originales a máxima resolución vía IIIF (sin pérdidas de tamaño)
y la batimetría GMRT para el panel principal y el océano regional.

Fuentes:
  - AGS 1927 N.A-17 sin color (33889): 11881 x 10615 px (se pide en 4 cuadrantes porque
    el servidor IIIF de UWM recorta `full/max` a 8999 px).
  - AGS 1927 N.A-17 color (4991): 8833 x 7751 px.
  - GMRT GridServer (CC BY 4.0): panel principal (84.2-77.8 W, -0.2-4.2 N) y regional.
"""
from io import BytesIO
from pathlib import Path
import urllib.request
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
DATOS = Path(__file__).resolve().parent / "datos"
DATOS.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "ArtGalapagos/1.0 (https://sosgalapagos.org)"}


def bajar_bytes(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def bajar_33889_completo() -> None:
    destino = DATOS / "ags1927_na17_uncolored_full.png"
    W, H = 11881, 10615
    if destino.exists():
        with Image.open(destino) as im:
            if im.size == (W, H):
                print(f"OK existente: {destino.name} {im.size}")
                return
    x1, y1 = W // 2, H // 2
    cuadrantes = [
        (0, 0, x1, y1),
        (x1, 0, W - x1, y1),
        (0, y1, x1, H - y1),
        (x1, y1, W - x1, H - y1),
    ]
    lienzo = Image.new("RGB", (W, H))
    for i, (x, y, w, h) in enumerate(cuadrantes, 1):
        url = f"https://collections.lib.uwm.edu/digital/iiif/agdm/33889/{x},{y},{w},{h}/full/0/default.jpg"
        print(f"Descargando cuadrante {i}/4 ({w}x{h})...")
        tile = Image.open(BytesIO(bajar_bytes(url))).convert("RGB")
        assert tile.size == (w, h), f"Tamaño inesperado {tile.size} != {(w, h)}"
        lienzo.paste(tile, (x, y))
    lienzo.save(destino, format="PNG", compress_level=3)
    print(f"Guardado: {destino.name} {lienzo.size} ({destino.stat().st_size / 1e6:.1f} MB)")


def bajar_si_falta(nombre: str, url: str) -> None:
    destino = DATOS / nombre
    if destino.exists() and destino.stat().st_size > 100_000:
        print(f"OK existente: {nombre} ({destino.stat().st_size / 1e6:.1f} MB)")
        return
    print(f"Descargando {nombre}...")
    destino.write_bytes(bajar_bytes(url))
    print(f"Guardado: {nombre} ({destino.stat().st_size / 1e6:.1f} MB)")


def main() -> None:
    bajar_si_falta(
        "ags1927_na17_color.jpg",
        "https://collections.lib.uwm.edu/digital/iiif/agdm/4991/full/max/0/default.jpg",
    )
    bajar_33889_completo()
    bajar_si_falta(
        "gmrt_main_panel.tif",
        "https://www.gmrt.org/services/GridServer?minlongitude=-84.2&maxlongitude=-77.8&minlatitude=-0.2&maxlatitude=4.2&format=geotiff&resolution=med",
    )
    bajar_si_falta(
        "gmrt_regional_ocean.tif",
        "https://www.gmrt.org/services/GridServer?minlongitude=-93.5&maxlongitude=-77.5&minlatitude=-3.0&maxlatitude=6.5&format=geotiff&resolution=med",
    )


if __name__ == "__main__":
    main()
