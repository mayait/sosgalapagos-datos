# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Baja a la carpeta de trabajo los escaneos que usa figuras.json, las letras (SIL OFL) y el modelo de recorte.

    python 01_baja.py

Los escaneos salen de Internet Archive (página a tamaño completo) y de Wikimedia Commons. Todos en dominio público.
La carta de 1908 se baja aparte, de https://purl.stanford.edu/xm057sb2070 (full.jpg, 18611 × 15802).
"""
import json, os, re, time, urllib.parse, urllib.request
AQUI = os.path.dirname(os.path.abspath(__file__))
T = os.environ.get("GABINETE", os.path.expanduser("~/.cache/gabinete"))
COMMONS = "https://upload.wikimedia.org/wikipedia/commons/"
APARTE = {
    "lydekker_commons.jpg": "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(
        'Engraving of Giant Tortoises of the Galápagos Islands from "The Royal Natural History" edited by Richard Lydekker (1896).jpg'),
    "grapsus3.tif": COMMONS + "b/b3/Grapsus_pictus_-_-_Print_-_Iconographia_Zoologica_-_Special_Collections_University_of_Amsterdam_-_UBAINV0274_094_04_0003.tif"}
LETRA = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
OTROS = {"letra/EBGaramond.ttf": LETRA + "ebgaramond/EBGaramond%5Bwght%5D.ttf",
         "letra/EBGaramond-Italic.ttf": LETRA + "ebgaramond/EBGaramond-Italic%5Bwght%5D.ttf",
         "letra/PlayfairDisplaySC-Regular.ttf": LETRA + "playfairdisplaysc/PlayfairDisplaySC-Regular.ttf",
         "sam_vit_b.pth": "https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth"}


def baja(url, ruta):
    if os.path.exists(ruta):
        return
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    r = urllib.request.Request(url, headers={"User-Agent": "engraving-poster-script/1.0"})
    with urllib.request.urlopen(r, timeout=300) as f, open(ruta + ".parte", "wb") as g:
        while b := f.read(1 << 20):
            g.write(b)
    os.replace(ruta + ".parte", ruta)
    print(ruta, flush=True)
    time.sleep(4)                                            # sin apurar a los servidores


if __name__ == "__main__":
    for src in sorted({f["src"] for f in json.load(open(AQUI + "/figuras.json")).values()}):
        m = re.fullmatch(r"(.+)_n(\d+)\.jpg", src)
        baja(APARTE.get(src) or f"https://archive.org/download/{m[1]}/page/n{m[2]}_s1.jpg", f"{T}/fuentes/{src}")
    for ruta, url in OTROS.items():
        baja(url, f"{T}/{ruta}")
