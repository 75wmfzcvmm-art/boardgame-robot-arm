"""Test ohne Hardware: simulierter Bus mit STS-Protokoll."""
import sys, pathlib, pytest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tools"))
import servo_einrichten as S

class Sim:
    def __init__(self, *ids, volt=120):
        self.sv = []; self.out = b""
        for i in ids:
            r = bytearray(80); r[5] = i; r[11], r[12] = 0xFF, 15; r[55] = 1; r[56], r[57] = 0xE8, 3; r[62] = volt; r[63] = 25; self.sv.append(r)
    def reset_input_buffer(self): self.out = b""
    def flush(self): pass
    def read(self, n): o, self.out = self.out[:n], self.out[n:]; return o
    def write(self, p):
        assert p[:2] == b"\xff\xff" and (~sum(p[2:-1]) & 255) == p[-1] and p[3] == len(p) - 4
        sid, bef, d = p[2], p[4], p[5:-1]
        if bef == 0x83:
            for k in range(2, len(d), d[1] + 1):
                for r in self.sv:
                    if r[5] == d[k] and d[0] == 42: r[56:58] = d[k + 1:k + 3]
            return
        for r in self.sv:
            if r[5] != sid: continue
            a = b""
            if bef == 2: a = bytes(r[d[0]:d[0] + d[1]])
            if bef == 3:
                if not (d[0] < 40 and r[55]): r[d[0]:d[0] + len(d) - 1] = d[1:]          # gesperrtes EEPROM
                if d[0] == 41: r[56:58] = r[42:44]
            k = bytes([sid, len(a) + 2, 0]) + a; self.out += b"\xff\xff" + k + bytes([~sum(k) & 255])

def test_bekanntes_paket(): assert S.paket(1, 1) == bytes.fromhex("ffff010201fb")
def test_id_wechsel():
    s = Sim(1); S.main(["id", "1", "3"], s); assert s.sv[0][5] == 3 and s.sv[0][55] == 1
def test_id_nur_ein_servo():
    with pytest.raises(SystemExit): S.main(["id", "1", "3"], Sim(1, 2))
def test_status_warnt(capsys):
    S.main(["status"], Sim(1, 7)); o = capsys.readouterr().out
    assert "12.0 V" in o and "SOFORT AUSSCHALTEN" in o
def test_position():
    s = Sim(4); S.main(["position", "4"], s); assert s.sv[0][56] | s.sv[0][57] << 8 == 2048
def test_limit():
    s = Sim(2, 3); S.main(["limit", "40"], s); assert all(r[48] | r[49] << 8 == 400 for r in s.sv)
def test_leer():
    with pytest.raises(SystemExit): S.main(["suche"], Sim())
def test_position_nur_ein_servo():
    with pytest.raises(SystemExit): S.main(["position", "2"], Sim(2, 3))

def test_namen_v4():
    from brettbot.arm.arm import GREIFER, SERVOS
    ids = [s for v in SERVOS.values() for s in v] + [GREIFER]; assert ids == list(range(1, 9))
    assert SERVOS["schulter"] == (2, 3) and SERVOS["ellbogen"] == (4,) and "Greifer" in S.NAMEN[8] and "Ellbogen" in S.NAMEN[4]

@pytest.fixture
def kal(tmp_path, monkeypatch):
    """Nullstellung nach SPEC: Schulter 60 Grad, Ellbogen -84 Grad, sonst 0 Grad auf 2048."""
    from brettbot import konfig
    from brettbot.arm.arm import RICHTUNG_SOLL
    monkeypatch.setenv("BRETTBOT_HOME", str(tmp_path))
    konfig.speichere(dict(servos={str(s): dict(null=2048, richtung=RICHTUNG_SOLL[s], winkel={2: 60, 3: 60, 4: -84}.get(s, 0)) for s in range(1, 8)}))

def _wort(r, a): return r[a] | r[a + 1] << 8
def _mitte(s):
    for r in s.sv: r[56], r[57] = 0, 8
    return s

def test_grenzen(kal, monkeypatch):
    s = _mitte(Sim(*range(1, 9))); monkeypatch.setattr("builtins.input", lambda t: "j"); S.main(["grenzen"], s)
    g = {r[5]: (_wort(r, 9), _wort(r, 11)) for r in s.sv}
    assert g[2] == g[3] == (2048 - 1707, 2048 + 1707) and g[4] == (2048 - 1775, 2048 + 1775) and g[8] == (0, 4095)
    assert all(r[55] == 1 for r in s.sv)
    S.main(["grenzen", "--aus"], s); assert all((_wort(r, 9), _wort(r, 11)) == (0, 4095) for r in s.sv)

def test_grenzen_nur_mit_ja(kal, monkeypatch):
    s = _mitte(Sim(*range(1, 9))); monkeypatch.setattr("builtins.input", lambda t: ""); S.main(["grenzen"], s); assert _wort(s.sv[1], 9) == 0

def test_grenzen_nicht_wenn_ausserhalb(kal, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda t: "j"); s = _mitte(Sim(*range(1, 9))); s.sv[3][56], s.sv[3][57] = 10, 0
    with pytest.raises(SystemExit): S.main(["grenzen"], s)
    assert _wort(s.sv[1], 9) == 0

def test_grenzen_ohne_nullstellung(tmp_path, monkeypatch):
    monkeypatch.setenv("BRETTBOT_HOME", str(tmp_path))
    with pytest.raises(SystemExit): S.main(["grenzen"], Sim(*range(1, 9)))
