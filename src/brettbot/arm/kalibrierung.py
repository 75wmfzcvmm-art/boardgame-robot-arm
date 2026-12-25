"""Kalibrierung in drei Stufen: Drehrichtung, Nullstellung, Feinabgleich am Brett."""
import math, time
import numpy as np
from . import kinematik as KI
from .arm import SCHRITT, SERVOS, UEBERSETZUNG, GREIFER, TAKT
from .brett import Brettlage

VON_HAND = [("schulter", "Heb den Oberarm von Hand an, etwa 15 Grad nach oben."),
            ("ellbogen", "Heb den Unterarm von Hand an, etwa 20 Grad nach oben.")]
MIT_KRAFT = [("basis", "Hat sich der Arm von oben gesehen GEGEN den Uhrzeigersinn gedreht?"),
             ("unterarm", "Hat sich der Unterarm, vom Ellbogen zur Hand geschaut, IM Uhrzeigersinn gedreht?"),
             ("nicken", "Hat sich die Greiferspitze nach OBEN bewegt?"),
             ("rollen", "Hat sich der Greifer, von der Hand zur Spitze geschaut, IM Uhrzeigersinn gedreht?")]


def diff(a, b): return (a - b + 2048) % 4096 - 2048               # über die Nullgrenze hinweg


def sanft(bus, uhr, ziele, dauer):
    """Mehrere Servos in gleichmäßigen kleinen Schritten zum Ziel, unabhängig von der Tempo-Einstellung im Servo."""
    p0 = {s: bus.position(s) for s in ziele}; n = int(dauer/TAKT)
    for k in range(1, n + 1):
        u = k/n; u = u*u*(3 - 2*u)
        bus.ziele({s: p0[s] + u*(z - p0[s]) for s, z in ziele.items()}); uhr.sleep(TAKT)
    uhr.sleep(0.4)


def richtungen(bus, frag, uhr=time):
    """Findet für jeden Servo heraus, ob steigende Position den Gelenkwinkel vergrößert (+1) oder verkleinert (-1)."""
    r = {}
    for s in range(1, 10): bus.moment(s, False)
    frag("Alle Servos sind kraftlos. Halt den Arm fest: Oberarm schräg nach oben, Unterarm nach vorne.")
    for gelenk, text in VON_HAND:
        a = {s: bus.position(s) for s in SERVOS[gelenk]}
        frag(text + " Dort festhalten.", f"heben:{gelenk}")
        d = {s: diff(bus.position(s), a[s]) for s in a}
        if min(abs(x) for x in d.values()) < 80: raise SystemExit(f"{gelenk}: Bewegung zu klein ({d}). Bitte noch einmal und weiter bewegen.")
        x, y = (abs(v) for v in d.values())
        if min(x, y)/max(x, y) < 0.7: raise SystemExit(f"{gelenk}: Die beiden Servos haben sich verschieden weit gedreht ({d}). Rutscht ein Riemen?")
        r.update({s: 1 if v > 0 else -1 for s, v in d.items()})
    for gelenk, text in MIT_KRAFT:
        s = SERVOS[gelenk][0]; p = bus.position(s); weg = 90 if p < 3900 else -90
        bus.limit(s, 40); bus.ziele({s: p}); bus.moment(s, True); sanft(bus, uhr, {s: p + weg}, 1.5)
        ja = frag(text + " (j/n)", f"richtung:{gelenk}").strip().lower().startswith("j")
        sanft(bus, uhr, {s: p}, 1.0); bus.moment(s, False)
        r[s] = (1 if ja else -1)*(1 if weg > 0 else -1)
    return r


def nullstellen(bus, r, frag, uhr=time):
    """L-Haltung von Hand einstellen und als Bezug speichern.

    Die Schulter ist 1:3 untersetzt, ihr Servo macht also für 120 Grad Gelenkweg eine volle Umdrehung. Damit der ganze
    Arbeitsbereich in EINER Umdrehung liegt, wird ihre Mitte anschließend auf 60 statt 90 Grad gelegt.
    """
    for s in range(1, 9): bus.moment(s, False)
    frag("L-Haltung einstellen: Oberarm senkrecht, Unterarm waagrecht nach vorne, Greifer senkrecht nach unten, "
         "Basis geradeaus zum Brett, Finger quer zum Unterarm. Mit der Wasserwaage prüfen, festhalten.", "L")
    c = {}
    for n in KI.GELENKE:
        for s in SERVOS[n]:
            bus.mitte_setzen(s); c[str(s)] = dict(null=2048, richtung=r[s], winkel=round(math.degrees(KI.L_HALTUNG[KI.GELENKE.index(n)]), 3))
    alle = [s for n in KI.GELENKE for s in SERVOS[n]]
    for s in alle: bus.limit(s, 70)
    bus.ziele({s: bus.position(s) for s in alle})
    for s in alle: bus.moment(s, True)
    frag("Die Servos halten jetzt selbst. Nimm die Hände weg. Danach kippt der Oberarm langsam 30 Grad nach vorne.")
    sanft(bus, uhr, {s: 2048 - r[s]*30*3*4096/360 for s in SERVOS["schulter"]}, 5.0)
    w = [90 + diff(bus.position(s), 2048)/(r[s]*3)*360/4096 for s in SERVOS["schulter"]]
    frag("Halt den Oberarm in dieser Stellung noch einmal kurz fest.", "halten")
    for s, wi in zip(SERVOS["schulter"], w):
        bus.mitte_setzen(s); c[str(s)]["winkel"] = round(wi, 3); bus.ziele({s: bus.position(s)})
    for s in SERVOS["schulter"]: bus.moment(s, True)
    return c


def greifer(bus, frag, uhr=time):
    """Drehrichtung und Nullpunkt des Greifers: schließt mit wenig Kraft, bis die Finger anliegen."""
    s = GREIFER
    bus.moment(s, False); frag("Schieb die Finger von Hand etwa halb auf.", "greifer_halb")
    bus.mitte_setzen(s); p = 2048; bus.limit(s, 25); bus.ziele({s: p}); bus.moment(s, True)
    sanft(bus, uhr, {s: p + 150}, 1.0)
    auf = frag("Sind die Finger weiter AUF gegangen? (j/n)", "richtung:greifer").strip().lower().startswith("j")
    r = 1 if auf else -1; ziel = p
    for _ in range(60):                                             # in kleinen Schritten zu, bis nichts mehr geht
        ziel -= r*25; bus.ziele({s: min(4095, max(0, ziel))}); uhr.sleep(0.06)
        if abs(bus.position(s) - ziel) > 90: break
    else: raise SystemExit("Der Greifer fand keinen Anschlag. Sitzt das Ritzel fest auf dem Horn?")
    null = bus.position(s); bus.ziele({s: null + r*200})
    return dict(null=int(null), richtung=r)


# --- Feinabgleich ------------------------------------------------------------------------------------------------
NAMEN_P = ("Schulter °", "Ellbogen °", "Nicken °", "Brett vor/zurück", "Brett links/rechts", "Brett Drehung °", "Brett Höhe")
VORWISSEN = np.array([1.5, 1.5, 1.5, 12.0, 12.0, 2.0, 5.0])        # so weit darf jeder Wert üblicherweise abweichen


def ausgleich(messungen, konf, kal):
    """Kleinste Quadrate: Welche kleinen Winkelfehler und welche Brettlage erklären die angetasteten Punkte am besten?

    messungen: [(vor, links, q)], q = gemessene Gelenkwinkel, als die Fingerspitze den Punkt berührte.
    """
    lage0 = Brettlage(konf, {})

    def rest(p):
        c, s = math.cos(math.radians(p[5])), math.sin(math.radians(p[5])); r = []
        for v, l, q in messungen:
            T = KI.vorwaerts(np.asarray(q) + np.radians([0, p[0], p[1], 0, p[2], 0]))
            spitze = T[:3, 3] + T[:3, 0]*KI.SPITZE
            r += [spitze[0] - (lage0.mx + p[3] + c*v - s*l), spitze[1] - (p[4] + s*v + c*l), spitze[2] - (lage0.z + p[6])]
        return np.array(r)

    p = np.zeros(7)
    for _ in range(15):
        r = rest(p); J = np.column_stack([(rest(p + e) - r)/1e-4 for e in np.eye(7)*1e-4])
        A = J.T @ J + np.diag(1/VORWISSEN**2); dp = np.linalg.solve(A, -(J.T @ r + p/VORWISSEN**2)); p += dp
        if np.max(np.abs(dp)) < 1e-7: break
    r = rest(p).reshape(-1, 3)
    return dict(korrektur_grad=[float(p[0]), float(p[1])], korrektur_nicken_grad=float(p[2]),
                brett=dict(mitte_x=float(lage0.mx + p[3]), mitte_y=float(p[4]), dreh_grad=float(p[5]), z=float(lage0.z + p[6])),
                rest_mm=float(np.sqrt((r**2).sum(1).mean()))), p
