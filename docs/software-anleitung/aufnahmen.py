"""Nimmt Bahnen und Kamerabilder aus dem simulierten Roboter auf (dieselbe Software wie am echten Arm)."""
import os, sys, math, json, tempfile, io, contextlib, base64, random
os.environ["BRETTBOT_HOME"] = tempfile.mkdtemp(); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../src"))
import numpy as np, cv2, chess
import brettbot.sim as SM
SM.HANDFEHLER = np.radians([0, .01, -.01, 0, .01, 0]); SM.DURCHHANG = np.zeros(6); SM.BRETTFEHLER = dict(mitte_x=340.0, mitte_y=0.0, dreh_grad=0.0, z=15.0); SM.SPIEL = {}
from brettbot import cli
from brettbot.arm import kinematik as KI
from brettbot.games.schach import Einfach
from brettbot.vision import zug as Z

def dicht(spur, dt=0.1):
    out = []; t0 = spur[0][0]
    for r in spur:
        if not out or r[0] - t0 - out[-1][0] >= dt - 1e-6 or r[8] != out[-1][8]: out.append([round(r[0] - t0, 2), *[round(x, 1) for x in r[1:7]], round(r[7], 1), r[8]])
    return out

def lauf(befehl, f=None):
    """Führt einen Befehl aus und zeichnet auf. Lange Pausen gibt es in der Simulation nicht."""
    an = cli.Anlage(sim=True); W = an.welt; W.spur = []; W.aufzeichnen = True
    alt = an.frag
    if f: f(an)
    start = {k: [round(float(x), 1) for x in v["p"]] + [v["h"]] for k, v in W.figuren.items()}
    return an, W, start

def bild(im, b=960, q=78):
    im = cv2.resize(im, (b, int(im.shape[0]*b/im.shape[1])), interpolation=cv2.INTER_AREA); return "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", im, [1, q])[1]).decode()

def alles():
    C, B = {}, {}; still = contextlib.redirect_stdout(io.StringIO())
    class NS: zuege = None; tippen = False
    with still:
        an, W, st = lauf(None)
        def frag(t, was=""):                       # die Handgriffe des Menschen als weiche Bewegung zeigen
            q0 = W.q.copy(); a = W.hand(was); q1 = W.q.copy()
            if was.startswith("heben") or was == "L":
                for k in range(16):
                    u = k/15; u = u*u*(3 - 2*u); W.q = q0 + u*(q1 - q0); W.uhr.sleep(0.1)
                W.q = q1
            else: W.uhr.sleep(0.5)
            return a
        an.frag = frag
        cli.richtungen(an, NS); C["richtungen"] = dict(p=st, s=dicht(W.spur)); W.spur = []
        cli.nullstellen(an, NS); C["nullstellen"] = dict(p=st, s=dicht(W.spur)); W.spur = []
        cli.schulter(an, NS); C["schulter"] = dict(p=st, s=dicht(W.spur)); W.spur = []
        W.q = np.radians([25, 70, -110, 0, -50, 0])
        cli.fahre(an, type("w", (), dict(ziel="grund"))); W.uhr.sleep(1); cli.fahre(an, type("w", (), dict(ziel="parken"))); C["grund"] = dict(p=st, s=dicht(W.spur)); W.spur = []
        cli.brett(an, NS); C["brett"] = dict(p=st, s=dicht(W.spur)); W.spur = []
        cli.fahre(an, type("w", (), dict(ziel="e4", hoehe=5.0))); C["fahre"] = dict(p=st, s=dicht(W.spur)); W.spur = []
        an.arm().zu(KI.L_HALTUNG); W.spur = []
        cli.eichen(an, NS); C["eichen"] = dict(p={}, s=dicht(W.spur)); W.spur = []
        an.spieler().blick(); W.figuren = {}; leer = W.bild(); B["leer"] = bild(leer)
        W.aufstellen(chess.Board()); B["kamera"] = bild(W.bild()); an.arm().zu(KI.L_HALTUNG)
        b = chess.Board(None); b.set_piece_at(12, chess.Piece.from_symbol("P")); W.aufstellen(b); st = {k: [round(float(x), 1) for x in v["p"]] + [v["h"]] for k, v in W.figuren.items()}
        s = an.spieler(); s.grund(); W.spur = []; s.setze_um(s.lage.feld(12), s.lage.feld(28), "P"); s.grund(); C["greife"] = dict(p=st, s=dicht(W.spur))
        # Partie mit festen Zügen, damit ein Schlagzug dabei ist (Skandinavisch)
        class Fest:
            name = "fest"; z = ["d7d5", "d8d5", "d5a5"]
            def zug(s, b): return chess.Move.from_uci(s.z.pop(0))
            def ende(s): pass
        M = ["e2e4", "e4d5", "b1c3"]
        class Mensch(Einfach):
            def zug(s, b): return chess.Move.from_uci(M.pop(0))
        echt = Einfach; 
        import brettbot.games.schach as SC
        SC.Einfach = Mensch; p = cli.partie(an, sag=lambda t: ereig.append([round(W.uhr.t - t0[0], 1), t]), engine=Fest()); SC.Einfach = echt
        ereig = []; t0 = [0]; st = {k: [round(float(x), 1) for x in v["p"]] + [v["h"]] for k, v in W.figuren.items()}
        verl = []; mz = W.menschenzug
        def mensch(b, z):
            vor = {k: v["p"].copy() for k, v in W.figuren.items()}; W.uhr.sleep(1.0); mz(b, z)
            for k in vor:
                if k not in W.figuren: verl.append([round(W.uhr.t - t0[0], 1), k, None])
                elif np.linalg.norm(W.figuren[k]["p"] - vor[k]) > 1: verl.append([round(W.uhr.t - t0[0], 1), k, [round(float(x), 1) for x in W.figuren[k]["p"]]])
            W.uhr.sleep(1.0)
        W.menschenzug = mensch; paare = []; e0 = p.auge.erkenne
        def erkenne(v, n, b): r = e0(v, n, b); paare.append((v, n, b.copy(), r)); return r
        p.auge.erkenne = erkenne; W.spur = []; t0[0] = W.uhr.t; p.spiele(6)
        C["partie"] = dict(p=st, s=dicht(W.spur), m=verl, e=ereig)
        v, n, b, r = paare[1]; d = p.auge.d; D = Z.unterschied(d(v), d(n)); r0 = int(40*Z.PX)
        c = lambda x: x[r0:-r0, r0:-r0]; heat = cv2.cvtColor((D*255).astype(np.uint8), cv2.COLOR_GRAY2BGR); heat[..., 0] = 0; heat[..., 1] = heat[..., 1]//3
        umr = c(d(n)).copy(); k, _ = cv2.findContours(c(p.auge.maske(b, r[0]).astype(np.uint8)).copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); cv2.drawContours(umr, k, -1, (0, 79, 255), 5, cv2.LINE_AA)
        B["vorher"], B["nachher"], B["diff"], B["maske"] = (bild(x, 480, 80) for x in (c(d(v)), c(d(n)), c(heat), umr)); B["sieh"] = bild(c(d(n)), 640, 82); txt = r[2]
    return C, B, txt

if __name__ == "__main__":
    C, B, t = alles(); print(t); print({k: (len(v["s"]), v["s"][-1][0]) for k, v in C.items()}, {k: len(v)//1000 for k, v in B.items()}); print(C["partie"]["m"], C["partie"]["e"])
    json.dump(dict(C=C, B=B, t=t), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "auf.json"), "w"))
