"""Kalibrierung in drei Stufen: Drehrichtung, Nullstellung, Feinabgleich am Brett."""
import math, time
import numpy as np
from . import kinematik as KI
from .arm import GREIFER, LUFT, RICHTUNG_SOLL, SCHRITT, SERVOS, TAKT, UEBERSETZUNG
from .brett import Brettlage
from .bus import IDS, R_BESCHL

MITTE = {"schulter": 60.0, "ellbogen": -84.0, "nicken": 0.0}       # Gelenkwinkel, bei dem diese Servos auf 2048 stehen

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
    bus.momente(IDS, False)
    frag("Alle Servos sind kraftlos. Halt den Arm fest: Oberarm schräg nach oben, Unterarm nach vorne, Greifer schräg nach unten.")
    for gelenk, text in VON_HAND:
        a = {s: bus.position(s) for s in SERVOS[gelenk]}
        frag(text + " Dort festhalten.", f"heben:{gelenk}")
        d = {s: diff(bus.position(s), a[s]) for s in a}; weg = [abs(x) for x in d.values()]
        if min(weg) < 80: raise SystemExit(f"{gelenk}: Bewegung zu klein ({d}). Bitte noch einmal und weiter bewegen.")
        if min(weg)/max(weg) < 0.7: raise SystemExit(f"{gelenk}: Die beiden Servos haben sich verschieden weit gedreht ({d}). Sitzen beide Ritzel fest auf dem Horn?")
        r.update({s: 1 if v > 0 else -1 for s, v in d.items()})
    if r[2] != r[3]: raise SystemExit("Servo 2 und 3 zählen in verschiedene Richtungen. Bei V4 müssen sie gleich drehen, weil beide Hörner zur selben Seite "
                                      "zeigen. Nicht einschalten! Einbaulage und IDs prüfen, dann noch einmal.")
    for gelenk, text in MIT_KRAFT:
        s = SERVOS[gelenk][0]; p = bus.position(s); weg = 90 if p < 3900 else -90
        bus.limit(s, 40); bus.ziele({s: p}); bus.moment(s, True); sanft(bus, uhr, {s: p + weg}, 1.5)
        ja = frag(text + " (j/n)", f"richtung:{gelenk}").strip().lower().startswith("j")
        sanft(bus, uhr, {s: p}, 1.0); bus.moment(s, False)
        r[s] = (1 if ja else -1)*(1 if weg > 0 else -1)
    return r


def auffaellig(r):
    """Servos, deren Drehrichtung nicht zum CAD passt. Sind alle genau umgekehrt, zählt der Servo nur andersherum: auch gut."""
    a = [s for s in r if r[s] != RICHTUNG_SOLL[s]]
    return a if len(a) <= len(r)/2 else [s for s in r if s not in a]


def nullstellen(bus, r, frag, uhr=time):
    """L-Haltung von Hand einstellen und als Bezug speichern.

    Die Schulter ist 1:3 übersetzt, der Ellbogen 1:2. Ihre Servos brauchen für den ganzen Arbeitsbereich fast eine volle
    Umdrehung und dürfen dabei nie über 0/4095 laufen. Deshalb wird ihre Mitte danach auf 60 und -84 Grad gelegt, die
    Mitte am Nicken aus demselben Grund auf 0 Grad (Hand gerade nach vorne).
    """
    bus.momente(IDS, False)
    frag("L-Haltung einstellen: Oberarm senkrecht, Unterarm waagrecht nach vorne, Greifer senkrecht nach unten, "
         "Basis geradeaus zum Brett, Finger quer zum Unterarm. Mit der Wasserwaage prüfen, festhalten.", "L")
    c = {}; alle = [s for n in KI.GELENKE for s in SERVOS[n]]
    for n in KI.GELENKE:
        for s in SERVOS[n]:
            bus.winkelgrenzen(s)                                    # alte Grenzen im Servo würden hier stören
            bus.mitte_setzen(s); c[str(s)] = dict(null=2048, richtung=r[s], winkel=round(math.degrees(KI.L_HALTUNG[KI.GELENKE.index(n)]), 3))
    for s in alle: bus.limit(s, 40); bus.schreib(s, R_BESCHL, 0)
    bus.ziele({s: bus.position(s) for s in alle}); bus.momente(alle, True)
    frag("Die Servos halten jetzt selbst. Nimm die Hände weg. Danach kippt der Oberarm langsam 30 Grad nach vorne, und die Hand klappt nach vorne auf.")
    sanft(bus, uhr, {s: 2048 + r[s]*UEBERSETZUNG[n]*(m - c[str(s)]["winkel"])*4096/360 for n, m in MITTE.items() for s in SERVOS[n]}, 6.0)
    frag("Halt Unterarm und Hand in dieser Stellung noch einmal leicht fest.", "halten")
    for n in MITTE:                                                 # einer nach dem anderen, an der Schulter hält der andere Servo solange
        for s in SERVOS[n]:
            c[str(s)]["winkel"] = round(c[str(s)]["winkel"] + diff(bus.position(s), 2048)/(r[s]*UEBERSETZUNG[n])*360/4096, 3)
            bus.mitte_setzen(s); bus.ziele({s: bus.position(s)}); bus.moment(s, True)
    return c


def schulter(arm, runden=8):
    """Abgleich der beiden Schulterservos: Die Nullpunkte werden gegeneinander verschoben, bis beide gleich viel tragen.

    Der Gelenkwinkel bleibt dabei gleich. Ohne Abgleich drücken die Servos gegeneinander und werden warm.
    Rückgabe: (Verschiebung in Schritten, Lastunterschied vorher und nachher in Prozent)
    """
    ids = SERVOS["schulter"]; c = [arm.kal["servos"][str(s)] for s in ids]; null = [k["null"] for k in c]

    def unterschied(d):
        for k, n0, v in zip(c, null, (1, -1)): k["null"] = round(n0 + v*k["richtung"]*d, 1)
        arm.bus.ziele(arm.zu_servo(arm.soll + arm.vor)); arm.uhr.sleep(0.5); w = []
        for _ in range(10): a, b = (arm.bus.status(s)["last"]*k["richtung"] for s, k in zip(ids, c)); w.append(a - b); arm.uhr.sleep(0.03)
        return sum(w)/len(w)

    d0, f0 = 0.0, unterschied(0.0); vorher = f0; d1 = 4.0; f1 = unterschied(d1)
    for _ in range(runden):
        if abs(f1) < 2: break
        if abs(f1 - f0) < 0.5: raise SystemExit("Der Lastunterschied der Schulterservos ändert sich nicht. Klemmt ein Ritzel oder ist ein Servo kraftlos?")
        d2 = d1 - f1*(d1 - d0)/(f1 - f0)
        if abs(d2) > 40: raise SystemExit("Die Schulterservos stehen mehr als 2 Grad auseinander. Bitte „brettbot nullstellen“ wiederholen.")
        d0, f0, d1 = d1, f1, d2; f1 = unterschied(d1)
    else: raise SystemExit(f"Der Abgleich kommt nicht zur Ruhe (Unterschied {f1:.0f} %). Schrauben an Ritzeln und Hörnern prüfen.")
    return d1, vorher, f1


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


def servobereich(kal):
    """{Servo: (kleinste, größte Position)} passend zu den Gelenkgrenzen, mit etwas Luft. Für „servo_einrichten.py grenzen“."""
    out = {}
    for n, g in zip(KI.GELENKE, np.degrees(KI.GRENZEN)):
        for s in SERVOS[n]:
            c = kal["servos"][str(s)]
            p = [c["null"] + c["richtung"]*UEBERSETZUNG[n]*4096/360*(w - c["winkel"]) for w in (g[0] - LUFT, g[1] + LUFT)]
            out[s] = (max(0, round(min(p))), min(4095, round(max(p))))
    return out
