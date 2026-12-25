"""Test ohne Hardware: simulierter Bus mit STS-Protokoll."""
import sys, pathlib, pytest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tools"))
import servo_einrichten as S

class Sim:
    def __init__(self, *ids, volt=120):
        self.sv = []; self.out = b""
        for i in ids:
            r = bytearray(80); r[5] = i; r[55] = 1; r[56], r[57] = 0xE8, 3; r[62] = volt; r[63] = 25; self.sv.append(r)
    def reset_input_buffer(self): self.out = b""
    def flush(self): pass
    def read(self, n): o, self.out = self.out[:n], self.out[n:]; return o
    def write(self, p):
        assert p[:2] == b"\xff\xff" and (~sum(p[2:-1]) & 255) == p[-1] and p[3] == len(p) - 4
        sid, bef, d = p[2], p[4], p[5:-1]
        if bef == 0x83:
            for r in self.sv:
                if r[5] == d[2]: r[56:58] = d[3:5]
            return
        for r in self.sv:
            if r[5] != sid: continue
            a = b""
            if bef == 2: a = bytes(r[d[0]:d[0] + d[1]])
            if bef == 3:
                if not (d[0] == 5 and r[55]): r[d[0]:d[0] + len(d) - 1] = d[1:]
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
