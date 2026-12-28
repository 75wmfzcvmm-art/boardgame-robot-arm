#!/usr/bin/env python3
"""Live-Erkennung mit einer Kamera, die der Mac als Nummer sieht (z. B. das iPhone als Kamera 0).

    python mac_kamera.py               # Kamera 0, oeffnet den Browser
    python mac_kamera.py --camera 1    # andere Kamera

Liest die Kamera mit OpenCV und liefert die Bilder nur an diesen Mac (127.0.0.1) an live.html.
Nichts geht ins Netz. Beenden mit Ctrl+C. Braucht nur opencv-python-headless.
"""
import argparse
import http.server
import sys
import threading
import time
import webbrowser
from functools import partial
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent
MAX_SIDE = 1280
latest = dict(jpeg=None, ts=0.0)


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".wasm": "application/wasm"}

    def do_GET(self):
        # nur Anfragen an diesen Rechner selbst (keine fremde Webseite ueber einen umgebogenen Namen)
        if (self.headers.get("Host") or "").split(":")[0] not in ("127.0.0.1", "localhost"):
            self.send_error(403)
            return
        if self.path.split("?")[0] != "/frame.jpg":
            return super().do_GET()
        jpeg = latest["jpeg"]
        if jpeg is None or time.time() - latest["ts"] > 3.0:
            self.send_error(503, "kein Kamerabild")
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(jpeg)))
        self.end_headers()
        self.wfile.write(jpeg)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camera", type=int, default=0, help="Nummer der Kamera (Standard 0)")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    # Die Kamera wird im Hauptthread geoeffnet und gelesen: nur so darf macOS nach der Freigabe fragen.
    cap = cv2.VideoCapture(a.camera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    if not cap.isOpened():
        sys.exit(f"Kamera {a.camera} laesst sich nicht oeffnen. iPhone gesperrt und in der Naehe? "
                 "Kamerazugriff fuer das Terminal erlaubt (Systemeinstellungen > Datenschutz > Kamera)?")
    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), partial(Handler, directory=str(ROOT)))
    except OSError:
        sys.exit(f"Port {a.port} ist belegt - laeuft das Programm schon? Sonst: --port 8767")
    threading.Thread(target=server.serve_forever, daemon=True).start()

    url = f"http://127.0.0.1:{a.port}/live.html?quelle=mac"
    print(f"Kamera {a.camera} laeuft. Im Browser: {url}\nBeenden mit Ctrl+C.")
    opened = False
    last_good, warned = time.time(), False
    try:
        while True:
            ok, frame = cap.read()                     # immer lesen, damit das Bild aktuell bleibt
            now = time.time()
            if not ok:
                if now - last_good > 5 and not warned:
                    print("Die Kamera liefert keine Bilder. iPhone noch gesperrt und verbunden?")
                    warned = True
                time.sleep(0.1)
                continue
            last_good, warned = now, False
            if now - latest["ts"] < 0.07:
                continue
            f = min(1.0, MAX_SIDE / max(frame.shape[:2]))
            if f < 1.0:
                frame = cv2.resize(frame, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if ok:
                latest.update(jpeg=buf.tobytes(), ts=now)
                if not opened and not a.no_browser:
                    webbrowser.open(url)
                    opened = True
    except KeyboardInterrupt:
        print("\nBeendet.")
    finally:
        cap.release()
        server.shutdown()


if __name__ == "__main__":
    main()
