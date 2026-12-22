"""Fernsteuerungs-Server auf dem Laptop: Robot-Service + Kamera + WebSocket fuer die App.

    cd src
    python -m remote.server --sim                      # ohne Hardware: FakeBus + simulierte Kamera
    python -m remote.server --sim --camera 0           # Simulation, aber echte Webcam testen
    python -m remote.server --port COM3 --camera 0     # echter Arm (Kalibrierung noetig)

Die App (GitHub Pages oder direkt vom Laptop) verbindet sich per WebSocket mit ``/ws``. Erste
Nachricht ist ``hello`` mit dem Zugangs-Token (steht in config/remote_token.txt und wird beim
Start angezeigt). Protokoll: docs/Fernsteuerung.md.

Nur EINE App steuert (Leihe ``control``), alle anderen schauen zu. STOPP darf jede verbundene App.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import json
import secrets
import socket
import ssl
import sys
import time
from pathlib import Path

from aiohttp import WSMsgType, web

from arm.config import CALIB_FILE, REPO_ROOT, Calibration

from . import PROTOCOL, VERSION
from .robot import CommandError, RobotService

TOKEN_FILE = REPO_ROOT / "config" / "remote_token.txt"
DEFAULT_APP_URL = "https://75wmfzcvmm-art.github.io/boardgame-robot-arm/"
DEFAULT_PORT = 8765
HEARTBEAT_TIMEOUT = 2.5     # s ohne Lebenszeichen der steuernden App -> Arm haelt an
HELLO_TIMEOUT = 5.0
STATE_HZ = 10
FRAME_VIDEO, FRAME_SNAPSHOT, FRAME_BOARD = 0x01, 0x02, 0x03   # 0x03: Draufsicht des Bretts (Scan)

CONTROL_FREE = {"stop", "snapshot", "control", "ping"}     # duerfen alle
STATE_TASK = web.AppKey("state_task", asyncio.Task)


class Client:
    def __init__(self, cid: str, ws: web.WebSocketResponse, name: str, key: str):
        self.id = cid
        self.ws = ws
        self.name = name[:40] or "App"
        self.key = key[:64] or cid
        self.video = False
        self.last_seen = time.monotonic()
        self.lock = asyncio.Lock()
        self.video_task: asyncio.Task | None = None

    async def send_json(self, obj):
        async with self.lock:
            await self.ws.send_str(json.dumps(obj, separators=(",", ":")))

    async def send_bytes(self, data: bytes):
        async with self.lock:
            await self.ws.send_bytes(data)


class Hub:
    def __init__(self, robot: RobotService, camera, token: str, name: str):
        self.robot = robot
        self.camera = camera
        self.token = token
        self.name = name
        self.clients: dict[str, Client] = {}
        self.controller_key: str | None = None
        self.log: collections.deque = collections.deque(maxlen=200)
        self.loop: asyncio.AbstractEventLoop | None = None
        self._n = 0
        robot.controller_alive = self.controller_alive
        robot.on_event = self.event_threadsafe
        robot.camera = camera               # Scan/Zugerkennung braucht Vollbilder
        self._view_sent = 0

    # ---------------------------------------------------------------- Steuer-Leihe
    def controller(self) -> Client | None:
        if not self.controller_key:
            return None
        for c in list(self.clients.values()):
            if c.key == self.controller_key:
                return c
        return None

    def controller_alive(self) -> bool:      # wird aus dem Robot-Thread gerufen
        c = self.controller()
        return c is not None and time.monotonic() - c.last_seen < HEARTBEAT_TIMEOUT

    # ---------------------------------------------------------------- Ereignisse
    def event_threadsafe(self, level: str, text: str):
        if self.loop and self.loop.is_running():
            self.loop.call_soon_threadsafe(self.event, level, text)
        else:
            self.log.append(dict(ts=time.time(), level=level, text=text))

    def event(self, level: str, text: str):
        e = dict(ts=time.time(), level=level, text=text)
        self.log.append(e)
        print(f"[{time.strftime('%H:%M:%S')}] {level:5s} {text}", flush=True)
        for c in list(self.clients.values()):
            asyncio.ensure_future(self._safe(c.send_json(dict(type="event", **e))))

    @staticmethod
    async def _safe(coro):
        try:
            await coro
        except (ConnectionError, RuntimeError):
            pass

    # ---------------------------------------------------------------- Zustand
    def state(self) -> dict:
        s = self.robot.snapshot()
        ctl = self.controller()
        s.update(type="state", ts=time.time(),
                 controller=dict(key=ctl.key, name=ctl.name, id=ctl.id) if ctl else None,
                 clients=[dict(id=c.id, name=c.name) for c in self.clients.values()],
                 camera=self.camera.info() if self.camera else None,
                 games=self.robot.games)
        return s

    async def state_loop(self):
        last, last_t = None, 0.0
        while True:
            await asyncio.sleep(1.0 / STATE_HZ)
            if not self.clients:
                continue
            if self.robot.view_seq != self._view_sent and self.robot.view_jpeg:
                self._view_sent = self.robot.view_seq
                frame = bytes([FRAME_BOARD]) + self.robot.view_jpeg
                for c in list(self.clients.values()):
                    asyncio.ensure_future(self._safe(c.send_bytes(frame)))
            s = self.state()
            body = {k: v for k, v in s.items() if k != "ts"}
            now = time.monotonic()
            if body == last and now - last_t < 2.0:
                continue
            last, last_t = body, now
            msg = json.dumps(s, separators=(",", ":"))
            for c in list(self.clients.values()):
                asyncio.ensure_future(self._safe(self._send_str(c, msg)))

    @staticmethod
    async def _send_str(c: Client, msg: str):
        async with c.lock:
            await c.ws.send_str(msg)

    def _update_camera(self):
        if self.camera:
            self.camera.active = any(c.video for c in self.clients.values())

    async def video_loop(self, c: Client):
        seq_sent = -1
        while c.video and not c.ws.closed:
            seq, jpeg, _ = self.camera.latest()
            if seq != seq_sent and jpeg:
                seq_sent = seq
                await c.send_bytes(bytes([FRAME_VIDEO]) + jpeg)
            await asyncio.sleep(0.5 / max(1.0, self.camera.fps))

    # ---------------------------------------------------------------- WebSocket
    async def ws_handler(self, request: web.Request):
        ws = web.WebSocketResponse(heartbeat=10.0, compress=False, max_msg_size=64 * 1024)
        await ws.prepare(request)
        try:
            msg = await asyncio.wait_for(ws.receive(), HELLO_TIMEOUT)
            hello = json.loads(msg.data) if msg.type == WSMsgType.TEXT else {}
        except (asyncio.TimeoutError, ValueError):
            hello = {}
        if hello.get("type") != "hello" or not secrets.compare_digest(
                str(hello.get("token", "")).encode(), self.token.encode()):
            await ws.send_str(json.dumps(dict(type="error", code="auth",
                                              text="Token falsch oder fehlt")))
            await ws.close(code=4001, message=b"auth")
            return ws
        self._n += 1
        c = Client(f"c{self._n}", ws, str(hello.get("name", "")), str(hello.get("client_key", "")))
        self.clients[c.id] = c
        await c.send_json(dict(type="welcome", protocol=PROTOCOL, version=VERSION, name=self.name,
                               client_id=c.id, client_key=c.key, mode=self.robot.snapshot()["mode"],
                               log=list(self.log)[-50:]))
        await c.send_json(self.state())
        if self.robot.view_jpeg:
            await c.send_bytes(bytes([FRAME_BOARD]) + self.robot.view_jpeg)
        self.event("info", f"{c.name} verbunden" + (" (steuert wieder)" if c.key == self.controller_key else ""))
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                c.last_seen = time.monotonic()
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    continue
                await self._on_message(c, data)
        finally:
            c.video = False
            self.clients.pop(c.id, None)
            self._update_camera()
            gone = f"{c.name} getrennt"
            if c.key == self.controller_key and self.robot.snapshot()["busy"]:
                gone += " - war die steuernde App: laufende Fahrt haelt an"
            self.event("warn" if "steuernde" in gone else "info", gone)
        return ws

    async def _on_message(self, c: Client, data: dict):
        t = data.get("type")
        if t == "ping":
            await c.send_json(dict(type="pong", t=data.get("t")))
        elif t == "video":
            c.video = bool(data.get("on"))
            self._update_camera()
            if c.video and self.camera and (c.video_task is None or c.video_task.done()):
                c.video_task = asyncio.ensure_future(self._safe(self.video_loop(c)))
        elif t == "cmd":
            asyncio.ensure_future(self._command(c, data.get("id"), str(data.get("name", "")),
                                                data.get("args") or {}))

    async def _command(self, c: Client, cid, name: str, args: dict):
        def reply(ok, **kw):
            return c.send_json(dict(type="result", id=cid, name=name, ok=ok, **kw))
        try:
            if not isinstance(args, dict):
                raise CommandError("args muss ein Objekt sein")
            if name == "control":
                await reply(True, data=self._control(c, bool(args.get("take", True)),
                                                     bool(args.get("force", False))))
                return
            if name == "snapshot":
                if not self.camera:
                    raise CommandError("keine Kamera")
                jpeg = await asyncio.get_running_loop().run_in_executor(None, self.camera.snapshot)
                await reply(True, data=dict(bytes=len(jpeg)))
                await c.send_bytes(bytes([FRAME_SNAPSHOT]) + jpeg)
                return
            if name not in CONTROL_FREE and c.key != self.controller_key:
                ctl = self.controller()
                raise CommandError("Nur die steuernde App darf das"
                                   + (f" (steuert gerade: {ctl.name})" if ctl else " - erst 'Steuern' antippen"))
            if name == "stop":
                args = dict(args, reason=f"Stopp von {c.name}")
            res = await asyncio.wrap_future(self.robot.submit(name, args))
            await reply(True, data=res)
        except CommandError as e:
            await self._safe(reply(False, error=str(e)))
        except (ConnectionError, RuntimeError):
            pass

    def _control(self, c: Client, take: bool, force: bool) -> dict:
        ctl = self.controller()
        if not take:
            if c.key == self.controller_key:
                self.controller_key = None
                self.event("info", f"{c.name} gibt die Steuerung ab")
            return dict(controller=None)
        if ctl and ctl.key != c.key and not force:
            raise CommandError(f"{ctl.name} steuert gerade - uebernehmen?")
        if ctl and ctl.key != c.key and self.robot.snapshot()["busy"]:
            raise CommandError("Arm faehrt gerade - erst Stopp, dann uebernehmen")
        self.controller_key = c.key
        self.event("info", f"{c.name} steuert jetzt")
        return dict(controller=c.key)

    # ---------------------------------------------------------------- HTTP
    async def info(self, request):
        return web.json_response(dict(name=self.name, version=VERSION, protocol=PROTOCOL,
                                      mode=self.robot.snapshot()["mode"]))


@web.middleware
async def cors(request, handler):
    if request.method == "OPTIONS":
        resp = web.Response()
    else:
        resp = await handler(request)
    if request.path.startswith("/api/"):
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Access-Control-Allow-Private-Network"] = "true"
    return resp


def make_app(hub: Hub, app_dir: Path | None) -> web.Application:
    app = web.Application(middlewares=[cors])
    app.router.add_get("/api/info", hub.info)
    app.router.add_route("OPTIONS", "/api/info", hub.info)
    app.router.add_get("/ws", hub.ws_handler)
    if app_dir and (app_dir / "index.html").exists():
        app.router.add_get("/", lambda r: web.FileResponse(app_dir / "index.html"))
        app.router.add_static("/", app_dir, show_index=False, follow_symlinks=False)
    else:
        async def no_app(request):
            return web.Response(content_type="text/html", text=(
                "<meta name=viewport content='width=device-width'><body style='font:16px system-ui;"
                "padding:2em;background:#111;color:#eee'><h2>Fernsteuerung laeuft</h2><p>Die App liegt "
                "nicht auf diesem Rechner. Branch gh-pages als Ordner robot-arm-remote neben boardgame-robot-arm klonen oder "
                "<code>--app-dir</code> angeben. Oder die App von GitHub Pages oeffnen (braucht HTTPS, "
                "z. B. Tailscale).</p>"))
        app.router.add_get("/", no_app)

    async def startup(app):
        hub.loop = asyncio.get_running_loop()
        app[STATE_TASK] = asyncio.ensure_future(hub.state_loop())

    async def shutdown(app):
        app[STATE_TASK].cancel()
        for c in list(hub.clients.values()):
            await c.ws.close(code=1001, message=b"server shutdown")
    app.on_startup.append(startup)
    app.on_shutdown.append(shutdown)
    return app


# ==================================================================== Start
def load_token(new: bool = False) -> str:
    if TOKEN_FILE.exists() and not new:
        tok = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if len(tok) >= 12:
            return tok
    tok = secrets.token_urlsafe(12)
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(tok + "\n", encoding="utf-8")
    return tok


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))          # es wird nichts gesendet
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def find_app_dir(given: str | None) -> Path | None:
    for cand in ([Path(given)] if given else []) + [REPO_ROOT.parent / "robot-arm-remote"]:
        if (cand / "index.html").exists():
            return cand.resolve()
    return None


def build_robot(args):
    from arm.servo_bus import FakeBus, ServoBus
    cal = Calibration.load()
    if args.sim:
        bus = FakeBus([s.id for s in cal.servos])
    else:
        if not CALIB_FILE.exists():
            raise SystemExit("Keine Servo-Kalibrierung (config/servo_calibration.json) - erst "
                             "`python -m arm.calibrate direction` und `zero`. Zum Ausprobieren: --sim")
        bus = ServoBus(args.port or cal.port, cal.baudrate)
    return RobotService(bus, cal, sim=args.sim, time_scale=args.time_scale)


def build_camera(args, robot):
    from .camera import OpenCVCamera, SimCamera
    cam = args.camera or ("sim" if args.sim else "0")
    if cam == "none":
        return None
    if cam == "sim":
        return SimCamera(robot.render_state, fps=args.fps)
    try:
        import cv2  # noqa: F401
    except ImportError:
        raise SystemExit("Fuer eine echte Kamera: pip install -e .[remote,camera]  (oder --camera sim)")
    return OpenCVCamera(int(cam) if cam.isdigit() else cam, fps=args.fps)


def print_links(args, token: str, has_app: bool):
    scheme = "https" if args.cert else "http"
    lan = f"{scheme}://{local_ip()}:{args.http_port}"
    print("\n  Fernsteuerung", VERSION, "-", "SIMULATION" if args.sim else f"ECHTER ARM an {args.port}")
    if has_app:
        print(f"  App im WLAN:   {lan}/#token={token}")
    else:
        print(f"  Server:        {lan}  (App nicht gefunden: --app-dir)")
    if args.public_url:
        wss = args.public_url.rstrip("/").replace("https://", "wss://").replace("http://", "ws://")
        print(f"  GitHub-App:    {args.app_url}#server={wss}/ws&token={token}")
        if has_app:
            print(f"  App per HTTPS: {args.public_url.rstrip('/')}/#token={token}")
    else:
        print(f"  GitHub-App:    braucht HTTPS zum Laptop, z. B. `tailscale serve --bg {args.http_port}` "
              f"und dann --public-url https://<rechner>.<tailnet>.ts.net")
    where = "nur fuer diesen Start" if args.token else "config/remote_token.txt, neu: --new-token"
    print(f"  Token:         {token}   ({where})\n")
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(f"{args.public_url.rstrip('/')}/#token={token}" if args.public_url and has_app
                    else f"{lan}/#token={token}")
        qr.print_ascii(invert=True)
    except ImportError:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sim", action="store_true", help="ohne Hardware (FakeBus, simulierte Kamera)")
    ap.add_argument("--port", help="serieller Port des Bus-Adapters, z. B. COM3 oder /dev/ttyACM0")
    ap.add_argument("--camera", help="Kamera-Index (0, 1 ...), Geraetepfad, 'sim' oder 'none'")
    ap.add_argument("--fps", type=float, default=10.0, help="Bilder/s im Livestrom (Standard 10)")
    ap.add_argument("--host", default="0.0.0.0", help="0.0.0.0 = im WLAN erreichbar, 127.0.0.1 = nur lokal/Tailscale")
    ap.add_argument("--http-port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--app-dir", help="Ordner mit der App (Standard: ../robot-arm-remote, Branch gh-pages)")
    ap.add_argument("--app-url", default=DEFAULT_APP_URL, help="Adresse der App auf GitHub Pages")
    ap.add_argument("--public-url", help="HTTPS-Adresse dieses Servers, z. B. https://laptop.tail1234.ts.net")
    ap.add_argument("--cert", help="TLS-Zertifikat (PEM) fuer HTTPS direkt am Server")
    ap.add_argument("--key", help="TLS-Schluessel (PEM)")
    ap.add_argument("--new-token", action="store_true", help="neues Zugangs-Token erzeugen")
    ap.add_argument("--token", help="Token nur fuer diesen Start (wird nicht gespeichert, z. B. fuer Tests)")
    ap.add_argument("--name", default=socket.gethostname(), help="Name in der App")
    ap.add_argument("--time-scale", type=float, default=1.0, help=argparse.SUPPRESS)  # nur --sim (Tests)
    args = ap.parse_args(argv)
    if not args.sim and not args.port:
        ap.error("--port angeben (echter Arm) oder --sim")
    token = args.token or load_token(args.new_token)
    if len(token) < 12:
        ap.error("Token muss mindestens 12 Zeichen haben")
    robot = build_robot(args).start()
    camera = build_camera(args, robot)
    if camera:
        camera.start()
    app_dir = find_app_dir(args.app_dir)
    hub = Hub(robot, camera, token, args.name)
    sslctx = None
    if args.cert:
        sslctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        sslctx.load_cert_chain(args.cert, args.key)
    print_links(args, token, app_dir is not None)
    try:
        web.run_app(make_app(hub, app_dir), host=args.host, port=args.http_port, ssl_context=sslctx,
                    print=None, handle_signals=True)
    finally:
        if camera:
            camera.stop()
        robot.close()


if __name__ == "__main__":
    main()
