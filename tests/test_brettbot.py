"""Prüft Kinematik, Kalibrierung, Kamera und ganze Partien am simulierten Roboter."""
import math, random
import chess, numpy as np, pytest
from brettbot import cli, sim
from brettbot.arm import kinematik as KI
from brettbot.arm import kalibrierung as KA
from brettbot.arm.arm import Arm, Blockiert, RICHTUNG_SOLL, SCHRITT, SERVOS, UEBERSETZUNG
from brettbot.arm.brett import Brettlage, Spieler, blickhaltung
from brettbot.arm.bus import R_LIMIT, R_MOMENT, R_ZIEL
from brettbot.games.schach import Einfach, handgriffe


@pytest.fixture(scope="session")
def ordner(tmp_path_factory):
    """Einmal komplett eingerichtet, so wie Tobias es Schritt für Schritt macht."""
    p = tmp_path_factory.mktemp("bot"); mp = pytest.MonkeyPatch(); mp.setenv("BRETTBOT_HOME", str(p))
    for b in ("richtungen", "nullstellen", "schulter", "brett", "eichen"): cli.main([b, "--sim"])
    yield p
    mp.undo()


@pytest.fixture
def an(ordner): return cli.Anlage(sim=True)


def test_vor_und_rueck():
    rng = np.random.default_rng(0)
    for _ in range(300):
        p = rng.uniform((150, -200, 30), (530, 200, 160))
        assert np.allclose(KI.vorwaerts(KI.rueckwaerts(*p, 0.3))[:3, 3], p, atol=1e-6)

def test_l_haltung(): assert np.allclose(KI.vorwaerts(KI.L_HALTUNG)[:3, 3], (265, 0, 159.4 + 335 - 137.2))

# --- Kinematik gegen das CAD. Werte einmal aus cad/kin.py und cad/gesamt.py (frames) gerechnet und hier fest eingetragen.
@pytest.mark.parametrize("punkt,grad", [
    ((147.5, -192.5, 172.5), (-52.5394, 81.582, -124.6889, 0, -46.8931, 0)), ((532.5, 192.5, 40.65), (19.875, 18.8842, -38.7323, 0, -70.1519, 0)),
    ((312.5, 27.5, 172.5), (5.0291, 71.221, -110.248, 0, -50.973, 0)), ((147.5, -27.5, 27.0), (-10.561, 51.9183, -154.2466, 0, 12.3284, 0)),
    ((532.5, -192.5, 172.5), (-19.875, 25.9385, -25.1237, 0, -90.8149, 0))])
def test_rueckwaerts_gegen_cad(punkt, grad): assert np.allclose(np.degrees(KI.rueckwaerts(*punkt)), grad, atol=1e-3)

@pytest.mark.parametrize("grad,greif,finger,linse,blick", [
    ((20, 70, -100, 0, -60, 30), (323.323, 117.68, 204.497), (323.497, 118.665, 204.497), (364.041, 132.5, 283.885), (350.963, 127.74, 184.858)),
    ((-45, 35, -60, 25, -40, -70), (433.692, -380.983, 122.697), (433.588, -380.01, 122.492), (410.21, -407.839, 205.808), (455.172, -408.385, 116.488)),
    ((80, 20, -20, -60, 40, 120), (43.716, 687.756, 318.072), (43.3, 687.264, 318.837), (43.532, 597.753, 309.154), (13.063, 689.239, 335.65))])
def test_vorwaerts_gegen_cad(grad, greif, finger, linse, blick):
    """Greifpunkt, ein Punkt 1 mm in Fingerrichtung, Vorderkante des Objektivs, ein Punkt 100 mm davor."""
    q = np.radians(grad); T, K = KI.vorwaerts(q), KI.kamera(q)
    for ist, soll in ((T[:3, 3], greif), (T[:3, 3] + T[:3, 1], finger), (K[:3, 3], linse), (K[:3, 3] + 100*K[:3, 2], blick)): assert np.allclose(ist, soll, atol=2e-3)

# --- Zahnräder: Drehrichtung und Bereich
def test_vorzeichen_der_zahnradstufen():
    """Herleitung aus der Geometrie: Im Eingriffspunkt sind Rad und Ritzel gleich schnell. Gelenk und Hörner drehen um -Y.
    Der STS zählt hoch, wenn sich das Horn von außen gesehen im Uhrzeigersinn dreht, also negativ um die Hornachse."""
    y = np.array([0, -1.0, 0])
    def ritzel(rad_w, r_rad, r_ritzel, richtung):
        """Winkelgeschwindigkeit des Ritzels um -Y, wenn sich das Rad mit rad_w um -Y dreht."""
        v = np.cross(rad_w*y, r_rad*richtung); arm = -r_ritzel*richtung               # Eingriff vom Ritzel aus gesehen
        return float(v @ np.cross(y, arm)/(r_ritzel**2))
    vorne = np.array([22.5, 0, -49.1])/54
    for sx, s in ((1, 2), (-1, 3)):
        w = ritzel(1.0, 40.5, 13.5, vorne*(sx, 1, 1)); assert w == pytest.approx(-3, abs=.01) and -np.sign(w) == RICHTUNG_SOLL[s]
    w = ritzel(-1.0, 27.0, 13.5, np.array([-1.0, 0, 0]))                              # im Unterarm gesehen dreht sich das feste Rad rückwärts
    assert w == pytest.approx(2) and -np.sign(w) == RICHTUNG_SOLL[4]

@pytest.fixture
def nenn():
    """Arm mit den Nennwerten der SPEC, ohne Bus: Servomitte bei Schulter 60 und Ellbogen -84 Grad."""
    c = {str(s): dict(null=2048, richtung=RICHTUNG_SOLL[s], winkel=KA.MITTE.get(n, 0)) for n in KI.GELENKE for s in SERVOS[n]}
    return Arm(None, dict(servos=c), dict(cli.konfig.STANDARD))

def test_schulterservos_drehen_gleich(nenn):
    a, b = nenn.zu_servo(KI.L_HALTUNG), nenn.zu_servo(KI.L_HALTUNG + np.radians([0, 10, 10, 0, 0, 0]))
    d = {s: b[s] - a[s] for s in a}
    assert d[2] == d[3] == pytest.approx(30*4096/360) and d[4] == pytest.approx(-20*4096/360) and d[1] == d[5] == d[6] == d[7] == 0
    assert np.allclose(nenn.von_servo(b) - nenn.von_servo(a), np.radians([0, 10, 10, 0, 0, 0]))

def alle_haltungen():
    """Jede Haltung, die die Software selbst anfährt."""
    k = dict(cli.konfig.STANDARD); l = Brettlage(k, {}); hoch = Spieler(None, l, k).hoch; Q = [KI.L_HALTUNG, KI.PARKEN]
    for x, y, unten in [(*l.feld(f), (KI.SPITZE, 32, 77)) for f in range(64)] + [(*l.ablage(i), (9,)) for i in range(15)]:
        for h in (*(l.z + u for u in unten), hoch): Q.append(KI.rueckwaerts(x, y, h, KI.rollwinkel(math.atan2(y, x), math.radians(45))))
    for dx, dy, dz, a, n in cli.EICHPOSEN: q = blickhaltung(l, dx, dy, dz, n); q[3] += math.radians(a); KI.pruefe_grenzen(q); Q.append(q)
    return np.array(Q)

@pytest.mark.parametrize("umgekehrt", [1, -1])
def test_kein_servo_laeuft_ueber(nenn, umgekehrt):
    """Nie über 0/4095: weder in einer Arbeitshaltung noch an einer Gelenkgrenze, egal wie herum der Servo zählt."""
    for c in nenn.kal["servos"].values(): c["richtung"] *= umgekehrt
    for q in [*alle_haltungen(), KI.GRENZEN[:, 0], KI.GRENZEN[:, 1]]:
        for s, p in nenn.zu_servo(q).items(): assert 300 < p < 3795, (s, p, np.degrees(q))
    for u, o in KA.servobereich(nenn.kal).values(): assert 0 < u < o < 4095

def test_servobereich_nach_kalibrierung(an):
    arm = Arm(None, an.kal, an.konf); P = [arm.zu_servo(q) for q in alle_haltungen()]
    for s, (u, o) in KA.servobereich(an.kal).items(): assert 200 < u and o < 3900 and all(u < p[s] < o for p in P), s

def test_verschiedene_richtung_der_schulter_wird_abgelehnt(tmp_path, monkeypatch):
    monkeypatch.setenv("BRETTBOT_HOME", str(tmp_path)); monkeypatch.setitem(sim.RICHTUNG, 3, -1)
    with pytest.raises(SystemExit, match="gleich drehen"): cli.main(["richtungen", "--sim"])

def test_auffaellige_richtung():
    assert KA.auffaellig({s: RICHTUNG_SOLL[s] for s in range(1, 8)}) == [] == KA.auffaellig({s: -RICHTUNG_SOLL[s] for s in range(1, 8)})
    assert KA.auffaellig({**{s: RICHTUNG_SOLL[s] for s in range(1, 8)}, 6: 1}) == [6]

def test_schulter_immer_gemeinsam(an, monkeypatch):
    """Ziele und Kraft bekommen Servo 2 und 3 immer im selben Paket, und beide mit gleicher Kraftgrenze."""
    pak = []; alt = an.welt.write; monkeypatch.setattr(an.welt, "write", lambda p: (pak.append(bytes(p)), alt(p))[1])
    s = an.spieler(); s.grund(); x, y = s.lage.feld(12); s._hin(x, y, s.lage.z + 25); s._hoch(); s.arm.frei(); n = 0
    for p in pak:
        if p[4] == 3 and p[2] in (2, 3): assert p[5] not in (R_ZIEL, R_MOMENT), "Schulterservo einzeln angesprochen"
        if p[4] == 0x83:
            d = p[5:-1]; ids = [d[i] for i in range(2, len(d), d[1] + 1)]; assert (2 in ids) == (3 in ids); n += 2 in ids
    assert n > 100 and an.welt._wort(2, R_LIMIT) == an.welt._wort(3, R_LIMIT) == 10*an.konf["kraft_prozent"]

def test_schulterabgleich(an):
    """Das Zahnspiel hat die Nullpunkte im Simulator um zusammen 22 Schritte getrennt (zweimal genullt). Danach tragen beide gleich viel."""
    c = an.kal["servos"]; assert abs(an.kal["schulter"]) < 2 and c["2"]["null"] - c["3"]["null"] == pytest.approx(-21, abs=3)
    s = an.spieler(); s.grund(); l = [np.mean([an.bus.status(i)["last"] for _ in range(20)]) for i in (2, 3)]; assert abs(l[0] - l[1]) < 3 and min(l) > 3

# --- Schutz vor falschen Werten
def test_alte_einstellungen_werden_umgestellt(tmp_path, monkeypatch):
    """Die Höhen von V3 zählten ab einem anderen Nullpunkt. Mit ihnen führe V4 in den Tisch."""
    import json
    monkeypatch.setenv("BRETTBOT_HOME", str(tmp_path))
    (tmp_path/"einstellungen.json").write_text(json.dumps(dict(brett_z_mm=-45.0, tisch_z_mm=-60.0, brett_abstand_mm=120.0, kraft_prozent=70, tempo=0.3))); (tmp_path/"kalibrierung.json").write_text(json.dumps(dict(servos={"9": {}})))
    k = cli.konfig.lade(); assert (k["brett_z_mm"], k["tisch_z_mm"], k["tempo"], k["kraft_prozent"]) == (15.0, 0.0, 0.3, 40) and cli.konfig.lade() == k and cli.konfig.kalibrierung() == {}
    assert "servos" not in cli.konfig.speichere(dict(richtungen={})) and (tmp_path/"kalibrierung_alt.json").exists() and (tmp_path/"einstellungen_alt.json").exists()

def test_nie_in_tisch_oder_turm():
    with pytest.raises(ValueError, match="Tischplatte"): KI.rueckwaerts(300, 0, -30)
    with pytest.raises(ValueError, match="Turm|turm"): KI.pruefe_grenzen(np.radians([0, 60, -159, 0, -20, 0]))

def test_rueckfrage_vor_dem_einschalten(an):
    """Am echten Arm wird vor dem ersten Einschalten gefragt, in der Simulation nicht. Bei „n“ bleibt alles kraftlos."""
    fragen = []; a = Arm(an.bus, an.kal, an.konf, an.uhr); an.welt.q = np.radians([0, 70, -100, 0, -60, 0]); kraft = lambda: [an.welt.reg[s][40] for s in range(1, 9)]
    with pytest.raises(SystemExit, match="Nichts eingeschaltet"): a.bereit(lambda t: (fragen.append(t), "n")[1])
    assert "Ellbogen oben" in fragen[0] and "Oberarm 7" in fragen[0] and kraft() == [0]*8
    a.bereit(lambda t: (fragen.append(t), "j")[1]); assert len(fragen) == 2 and kraft() == [1]*8
    a.bereit(lambda t: (fragen.append(t), "j")[1]); assert len(fragen) == 2                    # der Arm hält schon

def test_arm_auf_der_auflage_schaltet_nicht_ein(an):
    """Stromlos liegt der Oberarm bei etwa 6 Grad auf der Armauflage, das ist außerhalb des Fahrbereichs."""
    an.welt.q = np.radians([0, 6, -60, 0, -20, 0])
    with pytest.raises(SystemExit, match="Oberarm schräg nach oben"): an.arm()

def test_ausserhalb_schaltet_nicht_ein(an):
    an.welt.q = np.radians([0, 60, -84, 0, 95.0, 0])
    with pytest.raises(SystemExit, match="von Hand"): an.arm()

@pytest.mark.parametrize("farbe,links_vorn", [("weiss", "a1"), ("schwarz", "h8")])
def test_brett_nicht_gespiegelt(farbe, links_vorn):
    """Vom Spieler aus liegt links vorn immer ein dunkles Feld."""
    k = dict(cli.konfig.STANDARD, roboter_farbe=farbe); l = Brettlage(k, {}); x, y = l.feld(chess.parse_square(links_vorn))
    assert x == min(l.feld(s)[0] for s in range(64)) and y == max(l.feld(s)[1] for s in range(64))

def test_alle_felder_erreichbar_und_genau(an):
    s = an.spieler(); s.grund(); f = []
    for q in chess.SQUARES:
        x, y = s.lage.feld(q); s._reise(x, y, s.arm.soll[5]); s.arm.gerade(x, y, s.lage.z + 32); s.arm.nachregeln()
        T = KI.vorwaerts(an.welt.q); w = an.welt.lage.feld(q); f.append(math.hypot(T[0, 3] - w[0], T[1, 3] - w[1])); s._hoch()
    print("größter Fehler", max(f)); assert max(f) < 3

def test_ablage_erreichbar(an):
    s = an.spieler(); s.grund()
    for i in range(15):
        x, y = s.lage.ablage(i); s._hin(x, y, s.k["tisch_z_mm"] + 25); s._hoch()

def test_naeherung_immer_von_oben(an):
    s = an.spieler(); s.grund(); x, y = s.lage.feld(28); an.welt.spur = []; an.welt.aufzeichnen = True; s._hin(x, y, s.lage.z + 25)
    z = [KI.vorwaerts(np.radians(r[1:7]))[2, 3] for r in an.welt.spur]; assert min(z) > z[-1] - 0.3 and np.diff(z[-8:]).max() < 0.1

def test_wege_bleiben_ueber_den_figuren(an):
    """Gelenkfahrten sind keine geraden Linien. Trotzdem darf die getragene Figur nie tiefer als in Reisehöhe kommen."""
    s = an.spieler(); punkte = [s.lage.feld(f) for f in range(64)] + [s.lage.ablage(i) for i in range(15)]; blick = blickhaltung(s.lage)
    wege = [(KI.rueckwaerts(x, y, s.decke(x, y)), z) for x, y in punkte for z in (KI.L_HALTUNG,)] + [(blick, KI.rueckwaerts(*KI.vorwaerts(blick)[:2, 3], s.hoch)), (blick, KI.L_HALTUNG)]
    for a, b in wege:
        for u in np.linspace(0, 1, 25): q = a + u*(b - a); KI.pruefe_grenzen(q); assert KI.vorwaerts(q)[2, 3] > min(s.hoch, KI.vorwaerts(a)[2, 3]) - 1
    for x, y in punkte:                                                             # geradlinig aus der L-Haltung zu jedem Punkt
        p0 = KI.vorwaerts(KI.L_HALTUNG)[:3, 3]; p1 = np.array([x, y, s.decke(x, y)]); [KI.rueckwaerts(*(p0 + u*(p1 - p0))) for u in np.linspace(0, 1, 40)]

def test_kamera_sieht_das_ganze_brett(an): assert an.auge().d.im_bild > 0.999

def test_hoehen_aus_den_figuren(an):
    """Kopf passt unter das Greifergehäuse, und eine getragene Figur bleibt mindestens 10 mm über der höchsten stehenden."""
    s = an.spieler(); h = an.konf["figurhoehe_mm"]; assert all(h[f] - 20 <= g < h[f] - 5 for f, g in s.greif.items()) and s.hoch - s.lage.z - s.greif["K"] >= h["K"] + 10
    assert KI.LINSE + min(s.greif.values()) > h["K"] + 5
    for falsch in (dict(kopf_mm=21), dict(figurhoehe_mm=dict(h, K=140))):
        k = dict(an.konf, **falsch)
        with pytest.raises(SystemExit): Spieler(None, Brettlage(k, {}), k)

@pytest.mark.parametrize("lage", [{}, dict(mitte_x=346, mitte_y=-5, dreh_grad=.8, z=13.5), dict(mitte_x=352, mitte_y=12, dreh_grad=2, z=20)])
def test_reisehoehe_auf_allen_feldern(lage):
    """Tiefer als die Reisehöhe darf der Arm nur auf den letzten 15 mm über den hinteren Ecken fahren."""
    k = dict(cli.konfig.STANDARD); l = Brettlage(k, dict(brett=lage) if lage else {}); s = Spieler(None, l, k)
    for f in range(64):
        x, y = l.feld(f)
        if s.decke(x, y) < s.hoch: assert f in (chess.A1, chess.H1)
        for dx, dy in ((15, 0), (0, 15), (-15, 0), (0, -15)):
            if math.hypot(x + dx, y + dy) < math.hypot(x, y) - 14: assert s.decke(x + dx, y + dy) == s.hoch
        KI.rueckwaerts(x, y, l.z + s.greif["K"]); KI.rueckwaerts(x, y, l.z + s.greif["P"])

def test_reise_von_ecke_zu_ecke():
    """Bei weit entferntem Brett liegen beide Ecken über der erreichbaren Reisehöhe. Auch von knapp darüber gestartet bleibt jeder Punkt erreichbar."""
    class Stumm:
        def fahre(s, Q): s.soll = Q[-1]
    k = dict(cli.konfig.STANDARD); s = Spieler(Stumm(), Brettlage(k, dict(brett=dict(mitte_x=352, mitte_y=0, dreh_grad=0, z=20))), k)
    for start in (KI.L_HALTUNG, KI.rueckwaerts(500, -100, s.hoch + 1e-9)):
        s.arm.soll = start
        for f in (chess.A1, chess.H1, chess.A8, chess.A1): s._reise(*s.lage.feld(f), 0.0); assert KI.vorwaerts(s.arm.soll)[2, 3] == pytest.approx(s.decke(*s.lage.feld(f)), abs=.1)

def test_koenig_in_die_hinterste_ecke(an):
    s = an.spieler(); s.grund(); b = chess.Board(None)
    for f, p in ((chess.C3, "k"), (chess.B1, "Q"), (chess.B2, "K"), (chess.A2, "Q")): b.set_piece_at(f, chess.Piece.from_symbol(p))
    an.welt.aufstellen(b); s.setze_um(s.lage.feld(chess.C3), s.lage.feld(chess.A1), "k"); s.grund()
    assert not an.welt.stoesse and an.welt.stellung()[0] == {chess.A1: "k", chess.B1: "Q", chess.B2: "K", chess.A2: "Q"}

def test_greifen_senkrecht_reisen_leicht_gekippt():
    """In Greifhöhe steht der Greifer über jedem Feld senkrecht. Nur weit oben darf er etwas kippen, und zwar ohne Sprung."""
    l = Brettlage(dict(cli.konfig.STANDARD), {}); kipp = lambda q: math.degrees(math.acos(min(1, -KI.vorwaerts(q)[2, 0])))
    assert max(kipp(KI.rueckwaerts(*l.feld(f), l.z + h)) for f in range(64) for h in (18, 32, 77)) < 0.01
    Q = np.array([KI.rueckwaerts(520, 0, z) for z in np.arange(120, 260, 1.0)]); assert np.abs(np.degrees(np.diff(Q, axis=0))).max() < 1.0 and 1 < kipp(Q[-1]) < 15

def test_parken(an): s = an.spieler(); s.parken(); assert np.allclose(np.degrees(an.welt.q), np.degrees(KI.PARKEN), atol=2); an.spieler().grund(); assert np.allclose(np.degrees(an.welt.q), np.degrees(KI.L_HALTUNG), atol=2)

def test_blockade_haelt_an(an):
    s = an.spieler(); an.welt.schritt = lambda dt: None; an.welt.uhr.takt[0] = lambda dt: None
    with pytest.raises(Blockiert): s.arm.zu(KI.rueckwaerts(300, 150, 200))

def test_bereit_springt_nicht(an):
    vor = an.welt.q.copy(); an.arm(); an.uhr.sleep(1); assert np.max(np.abs(np.degrees(an.welt.q - vor))) < 1

def test_grund_hebt_zuerst_an(an):
    s = an.spieler(); s.grund(); an.welt.aufstellen(chess.Board()); an.welt.figuren.pop(an.welt.auf(12)); x, y = s.lage.feld(12); s.arm.oeffnen()
    s.arm.gerade(x, y, s.hoch, KI.rollwinkel(math.atan2(y, x), s.diagonal)); s.arm.gerade(x, y, s.lage.z + 32); s.grund(); assert not an.welt.stoesse

def test_leerer_griff_wird_bemerkt(an):
    s = an.spieler(); s.grund()
    with pytest.raises(cli.Greiffehler): s.setze_um(s.lage.feld(12), s.lage.feld(28), "P")

def test_kopf_und_kamera_bleiben_frei(an):
    """Bauer direkt vor einem König umsetzen. Gegenprobe: Mit den alten 25 mm Greifhöhe stieße ein Königskopf ans Gehäuse, und an einem 115-mm-König die Kamera."""
    s = an.spieler(); s.grund(); b = chess.Board(None); b.set_piece_at(chess.E6, chess.Piece.from_symbol("p")); b.set_piece_at(chess.D4, chess.Piece.from_symbol("K")); an.welt.aufstellen(b)
    x, y = s.lage.feld(chess.D5); s.setze_um(s.lage.feld(chess.E6), (x, y), "p"); assert not an.welt.stoesse and an.welt.stellung()[0] == {chess.D5: "p", chess.D4: "K"}
    del an.welt.figuren[an.welt.auf(chess.D5)]; k = an.welt.auf(chess.D4); an.welt.figuren[k]["h"] = 115; s._hin(x, y, s.lage.z + 24); assert an.welt.stoesse
    an.welt.figuren[k]["h"] = 95; s._hoch(); an.welt.stoesse = []; s._hin(*s.lage.feld(chess.D4), s.lage.z + 25); assert an.welt.stoesse

def test_kamera_wie_im_cad():
    """Vergleicht die Kamerazahlen mit den CAD-Quellen, sobald V4 unter cad/python liegt."""
    import pathlib, re
    o = pathlib.Path(__file__).parents[1]/"cad"/"python"
    if not (o/"hand4.py").exists(): pytest.skip("cad/python ist noch V3")
    zahl = lambda datei, name: float(re.search(rf"^{name}\s*=\s*([-\d.]+)", (o/datei).read_text(encoding="utf-8"), re.M)[1])
    assert KI.KAM_FUSS == zahl("kamera.py", "X_PLATE") + zahl("hand4.py", "CAM_DX") and math.degrees(KI.KAM_NEIG) == pytest.approx(zahl("kamera.py", "CAM_TILT"))
    assert KI.KAM_X - KI.KAM_FUSS == pytest.approx(zahl("kamera.py", "STANDOFF") + zahl("kamera.py", "BOARD_T") + 22.0)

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
