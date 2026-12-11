"""Saca las figuras 6.1 y 6.2 de la memoria: capturas de las dos visualizaciones.

Levanta un servidor local temporal con la carpeta viz, abre cada página con Chrome sin ventana
(a doble resolución, para que se vea nítida) y recorta los gráficos que salen en la memoria:
  docs/figuras/fig_6_1_visualizacion_carreras_ua.png      ranking y dispersión de P1
  docs/figuras/fig_6_2_visualizacion_grado_frente_fp.png  comparación de grado y FP de P3
Hace falta Google Chrome, Pillow y conexión a internet (Vega-Lite se carga desde un CDN).
Antes hay que generar las páginas con py viz/generar_visualizaciones.py.
Uso: py viz/capturar_figuras.py
"""
import functools
import http.server
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PIL import Image

VIZ = Path(__file__).resolve().parent
DESTINO = VIZ.parent / "docs" / "figuras"
ESCALA = 2
CHROME = next((p for p in [Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                           Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
                           Path("/usr/bin/google-chrome"),
                           Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")] if p.exists()), None)


def capturar(url, alto, salida):
    with tempfile.TemporaryDirectory() as perfil:
        subprocess.run([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={perfil}",
                        f"--window-size=1280,{alto}", "--virtual-time-budget=20000",
                        f"--force-device-scale-factor={ESCALA}", f"--screenshot={salida}", url],
                       capture_output=True, timeout=180)
    return Image.open(salida)


def recorte(im, x0, y0, x1, y1):
    """Coordenadas del recorte, en píxeles de la página a 1280 de ancho."""
    return im.crop((x0 * ESCALA, y0 * ESCALA, x1 * ESCALA, y1 * ESCALA))


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    if CHROME is None:
        sys.exit("No se ha encontrado Google Chrome.")
    manejador = functools.partial(Silencioso, directory=str(VIZ))
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), manejador)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{servidor.server_address[1]}"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            v1 = capturar(f"{base}/v1_carreras_ua.html", 2500, Path(tmp) / "v1.png")
            ranking, dispersion = recorte(v1, 70, 426, 760, 1092), recorte(v1, 322, 1122, 975, 1571)
            fig1 = Image.new("RGB", (ranking.width + dispersion.width + 30 * ESCALA,
                                     max(ranking.height, dispersion.height)), "white")
            fig1.paste(ranking, (0, 0))
            fig1.paste(dispersion, (ranking.width + 30 * ESCALA, 0))
            fig1.save(DESTINO / "fig_6_1_visualizacion_carreras_ua.png", optimize=True)

            v2 = capturar(f"{base}/v2_grado_frente_fp.html", 2000, Path(tmp) / "v2.png")
            recorte(v2, 40, 497, 1168, 880).save(DESTINO / "fig_6_2_visualizacion_grado_frente_fp.png", optimize=True)
    finally:
        servidor.shutdown()
    print("Figuras 6.1 y 6.2 guardadas en", DESTINO)


if __name__ == "__main__":
    main()
