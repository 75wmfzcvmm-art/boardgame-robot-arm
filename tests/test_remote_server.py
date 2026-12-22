"""WebSocket-Server der Fernsteuerung: Token, Steuer-Leihe, Befehle, Video (Simulation)."""
import asyncio
import json

import pytest

pytest.importorskip("aiohttp")
pytest.importorskip("PIL")

from aiohttp import WSMsgType  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from arm.config import Calibration  # noqa: E402
from arm.servo_bus import FakeBus  # noqa: E402
from remote.camera import SimCamera  # noqa: E402
from remote.robot import RobotService  # noqa: E402
from remote.server import FRAME_SNAPSHOT, FRAME_VIDEO, Hub, make_app  # noqa: E402

TOKEN = "test-token-123456"


def run_async(coro_fn):
    cal = Calibration()
    robot = RobotService(FakeBus([s.id for s in cal.servos]), cal, sim=True, time_scale=200).start()
    cam = SimCamera(robot.render_state, fps=20).start()
    hub = Hub(robot, cam, TOKEN, "Testlaptop")

    async def main():
        client = TestClient(TestServer(make_app(hub, None)))
        await client.start_server()
        try:
            await coro_fn(client, hub)
        finally:
            await client.close()
    try:
        asyncio.run(asyncio.wait_for(main(), 60))
    finally:
        cam.stop()
        robot.close()


async def recv_json(ws, pred=lambda m: True, timeout=10.0):
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while True:
        msg = await asyncio.wait_for(ws.receive(), max(0.01, end - loop.time()))
        if msg.type == WSMsgType.TEXT:
            m = json.loads(msg.data)
            if pred(m):
                return m
        elif msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
            raise AssertionError(f"Verbindung zu: {msg}")


async def recv_bytes(ws, kind, timeout=10.0):
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while True:
        msg = await asyncio.wait_for(ws.receive(), max(0.01, end - loop.time()))
        if msg.type == WSMsgType.BINARY and msg.data[0] == kind:
            return msg.data[1:]


async def connect(client, key, name="Handy"):
    ws = await client.ws_connect("/ws")
    await ws.send_json(dict(type="hello", token=TOKEN, client_key=key, name=name))
    welcome = await recv_json(ws, lambda m: m["type"] == "welcome")
    return ws, welcome


async def cmd(ws, name, cid, **args):
    await ws.send_json(dict(type="cmd", id=cid, name=name, args=args))
    return await recv_json(ws, lambda m: m["type"] == "result" and m["id"] == cid, timeout=30)


def test_wrong_token_is_rejected():
    async def t(client, hub):
        ws = await client.ws_connect("/ws")
        await ws.send_json(dict(type="hello", token="falsch"))
        m = await recv_json(ws)
        assert m == dict(type="error", code="auth", text="Token falsch oder fehlt")
        msg = await ws.receive()
        assert msg.type == WSMsgType.CLOSE and msg.data == 4001
        assert not hub.clients
    run_async(t)


def test_control_lease_and_commands():
    async def t(client, hub):
        phone, w = await connect(client, "key-phone", "Handy")
        assert w["protocol"] == 1 and w["mode"] == "sim" and w["name"] == "Testlaptop"
        st = await recv_json(phone, lambda m: m["type"] == "state")
        assert st["controller"] is None and st["games"]
        r = await cmd(phone, "enable", 1)
        assert not r["ok"] and "steuernde" in r["error"]
        assert (await cmd(phone, "control", 2, take=True))["ok"]
        r = await cmd(phone, "enable", 3)
        assert r["ok"], r
        assert (await cmd(phone, "move", 4, move="e2e4"))["data"]["san"] == "e4"
        st = await recv_json(phone, lambda m: m["type"] == "state" and m["board"]["history"] == ["e4"])
        assert st["torque"] and st["controller"]["name"] == "Handy"

        laptop, _ = await connect(client, "key-laptop", "Laptop")
        r = await cmd(laptop, "control", 1, take=True)
        assert not r["ok"] and "Handy steuert" in r["error"]
        assert (await cmd(laptop, "stop", 2))["ok"]                # Stopp darf jeder
        r = await cmd(laptop, "control", 3, take=True, force=True)
        assert r["ok"]
        r = await cmd(phone, "park", 5)
        assert not r["ok"] and "Laptop" in r["error"]
        assert (await cmd(laptop, "park", 4))["ok"]
        await laptop.close()
        await phone.close()
    run_async(t)


def test_reconnect_keeps_control():
    async def t(client, hub):
        ws, _ = await connect(client, "key-1")
        assert (await cmd(ws, "control", 1))["ok"]
        await ws.close()
        await asyncio.sleep(0.1)
        assert not hub.controller_alive()          # getrennt -> laufende Fahrt wuerde anhalten
        ws, _ = await connect(client, "key-1")
        assert hub.controller_alive()
        assert (await cmd(ws, "enable", 2))["ok"]
        await ws.close()
    run_async(t)


def test_video_and_snapshot():
    async def t(client, hub):
        ws, _ = await connect(client, "key-v")
        await ws.send_json(dict(type="video", on=True))
        frame = await recv_bytes(ws, FRAME_VIDEO)
        assert frame[:2] == b"\xff\xd8"           # JPEG
        assert hub.camera.active
        r = await cmd(ws, "snapshot", 1)
        assert r["ok"] and r["data"]["bytes"] > 1000
        snap = await recv_bytes(ws, FRAME_SNAPSHOT)
        assert snap[:2] == b"\xff\xd8" and len(snap) == r["data"]["bytes"]
        await ws.send_json(dict(type="video", on=False))
        await asyncio.sleep(0.1)
        assert not hub.camera.active
        await ws.close()
    run_async(t)


def test_info_endpoint_has_cors():
    async def t(client, hub):
        r = await client.get("/api/info")
        assert r.status == 200 and r.headers["Access-Control-Allow-Origin"] == "*"
        assert (await r.json())["protocol"] == 1
        r = await client.options("/api/info")
        assert r.headers["Access-Control-Allow-Private-Network"] == "true"
    run_async(t)
