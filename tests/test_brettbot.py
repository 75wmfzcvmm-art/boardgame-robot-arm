"""Prüft Kinematik, Kalibrierung, Kamera und ganze Partien am simulierten Roboter."""
import math, random
import chess, numpy as np, pytest
from brettbot import cli, sim
from brettbot.arm import kinematik as KI
from brettbot.arm.arm import Blockiert
from brettbot.arm.brett import Brettlage
from brettbot.games.schach import Einfach, handgriffe


@pytest.fixture(scope="session")
def ordner(tmp_path_factory):
    """Einmal komplett eingerichtet, so wie Tobias es Schritt für Schritt macht."""
    p = tmp_path_factory.mktemp("bot"); mp = pytest.MonkeyPatch(); mp.setenv("BRETTBOT_HOME", str(p))
    for b in ("richtungen", "nullstellen", "brett", "eichen"): cli.main([b, "--sim"])
    yield p
    mp.undo()


@pytest.fixture
def an(ordner): return cli.Anlage(sim=True)


def test_vor_und_rueck():
    rng = np.random.default_rng(0)
    for _ in range(300):
        p = rng.uniform((130, -200, -30), (550, 200, 120))
        assert np.allclose(KI.vorwaerts(KI.rueckwaerts(*p, 0.3))[:3, 3], p, atol=1e-6)

def test_l_haltung(): assert np.allclose(KI.vorwaerts(KI.L_HALTUNG)[:3, 3], (15 + 260, 0, 80 + 330 - 137.2))

@pytest.mark.parametrize("farbe,links_vorn", [("weiss", "a1"), ("schwarz", "h8")])
def test_brett_nicht_gespiegelt(farbe, links_vorn):
    """Vom Spieler aus liegt links vorn immer ein dunkles Feld."""
    k = dict(cli.konfig.STANDARD, roboter_farbe=farbe); l = Brettlage(k, {}); x, y = l.feld(chess.parse_square(links_vorn))
    assert x == min(l.feld(s)[0] for s in range(64)) and y == max(l.feld(s)[1] for s in range(64))

def test_alle_felder_erreichbar_und_genau(an):
    s = an.spieler(); s.grund(); f = []
    for q in chess.SQUARES:
        x, y = s.lage.feld(q); s.arm.gerade(x, y, s.hoch); s.arm.gerade(x, y, s.lage.z + 25); s.arm.nachregeln()
        T = KI.vorwaerts(an.welt.q); w = an.welt.lage.feld(q); f.append(math.hypot(T[0, 3] - w[0], T[1, 3] - w[1])); s.arm.gerade(x, y, s.hoch)
    print("größter Fehler", max(f)); assert max(f) < 3

def test_ablage_erreichbar(an):
    s = an.spieler(); s.grund()
    for i in range(15):
        x, y = s.lage.ablage(i); s._hin(x, y, s.k["tisch_z_mm"] + 25); s._hoch()

def test_blockade_haelt_an(an):
    s = an.spieler(); an.welt.schritt = lambda dt: None; an.welt.uhr.takt[0] = lambda dt: None
    with pytest.raises(Blockiert): s.arm.zu(KI.rueckwaerts(300, 150, 200))

def test_bereit_springt_nicht(an):
    vor = an.welt.q.copy(); an.arm(); an.uhr.sleep(1); assert np.max(np.abs(np.degrees(an.welt.q - vor))) < 1

def test_grund_hebt_zuerst_an(an):
    s = an.spieler(); s.grund(); an.welt.aufstellen(chess.Board()); an.welt.figuren.pop(an.welt.auf(12)); x, y = s.lage.feld(12); s.arm.oeffnen()
    s.arm.gerade(x, y, s.hoch, KI.rollwinkel(math.atan2(y, x), s.diagonal)); s.arm.gerade(x, y, s.lage.z + 25); s.grund(); assert not an.welt.stoesse

def test_leerer_griff_wird_bemerkt(an):
    s = an.spieler(); s.grund()
    with pytest.raises(cli.Greiffehler): s.setze_um(s.lage.feld(12), s.lage.feld(28), "P")

def test_handgriffe():
    b = chess.Board("r3k2r/8/8/3pP3/8/8/8/R3K2R w KQkq d6 0 1")
    assert handgriffe(b, chess.Move.from_uci("e1g1")) == [("um", 4, 6, "K"), ("um", 7, 5, "R")]
    assert handgriffe(b, chess.Move.from_uci("e1c1"))[1] == ("um", 0, 3, "R")
    assert handgriffe(b, chess.Move.from_uci("e5d6"))[0] == ("raus", chess.D5, "p")

def test_stoss_wird_bemerkt(an):
    """Der Prüfer selbst darf nicht blind sein: 25 mm daneben muss die Figur berührt werden."""
    s = an.spieler(); s.grund(); an.welt.aufstellen(chess.Board()); x, y = s.lage.feld(12); x += 18; y += 18
    s.arm.oeffnen(); s.arm.gerade(x, y, s.hoch); s.arm.gerade(x, y, s.lage.z + 25); assert an.welt.stoesse

def _spiele(an, seed, n, fen=None):
    p = cli.partie(an, sag=lambda t: None, seed=seed, engine=Einfach(random.Random(seed + 100)), fen=fen)
    alarm = []; f0 = p.frag; p.frag = lambda t, was="": (alarm.append(t) if "nicht richtig" in t or "Stimmt das" in t else None, f0(t, was))[1]
    p.spiele(n); m, ab = an.welt.stellung()
    assert m == {s: x.symbol() for s, x in p.b.piece_map().items()}, p.b
    assert not an.welt.stoesse, an.welt.stoesse[:3]
    assert not alarm, alarm
    return p, ab

@pytest.mark.parametrize("seed", [1, 2])
def test_partie_mit_kamera(an, seed):
    p, ab = _spiele(an, seed, 24); print(p.raus, "geschlagen, größte Abweichung", max(ab)); assert max(ab) < 8

def test_rochade_en_passant_umwandlung(an):
    class Fest:
        name = "fest"
        def __init__(s, *z): s.z = list(z)
        def zug(s, b): return chess.Move.from_uci(s.z.pop(0))
        def ende(s): pass
    for fen, z in (("r3k2r/8/8/8/8/8/8/4K3 b kq - 0 1", "e8g8"), ("4k3/8/8/8/3pP3/8/8/4K3 b - e3 0 1", "d4e3"), ("4k3/8/8/8/8/8/p7/4K3 b - - 0 1", "a2a1q")):
        p = cli.partie(an, sag=lambda t: None, engine=Fest(z), fen=fen); p.spiele(1)
        assert an.welt.stellung()[0] == {s: x.symbol() for s, x in p.b.piece_map().items()}
