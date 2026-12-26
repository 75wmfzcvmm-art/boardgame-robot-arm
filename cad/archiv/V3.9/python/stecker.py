"""Pruefung: Freiraum hinter den Steckern der STS3215 (Buchsen an der Gehaeuseunterseite, Servo-z < -16)."""
import cadquery as cq, gesamt as G, kin, ellbogen as eb, teil1_schulter as t1, basis as BA
from params import *
from gesamt import mul, place

def servo_trsfs(pose):
    B, L1T, L2T, L2bT, L3T, L4T = G.frames(*pose)
    return {
      "servo_basis": BA.servo_trsf(),
      "servo_schulter": mul(B, G._tf(t1.servo_to_world())),
      "servo_schulter2": mul(B, G._tf(t1.servo_to_world(SERVO2_XP))),
      "servo_ellbogen": mul(L1T, eb.servo_a_trsf(L1)),
      "servo_ellbogen2": mul(L1T, eb.servo_b_trsf(L1)),
      "servo_unterarm": mul(L2T, eb.r4_trsf()),
    }

# Steckerraum: beide Buchsen (y +-1.8..8.6) plus Stecker 12 mm + Biegeradius ~8 mm
KEEP = cq.Workplane("XY").box(8.0, 20.0, 9.0, centered=(True, True, False)).translate((-1.6, 0, -16.2 - 9.0)).val()   # Stecker 5264 ca. 9 mm

if __name__ == "__main__":
    carry = KING_H + 15 + 0.5*KING_H
    for tgt in [(4, 3), (0, 7), (7, 0)]:
        pose = G.pose_from_target(*kin.target(*tgt, carry))
        items = dict(G.assemble(*pose))
        for n, tr in servo_trsfs(pose).items():
            k = KEEP.moved(cq.Location(tr))
            hits = []
            for m, s in items.items():
                if m == n: continue
                v = k.intersect(s).Volume()
                if v > 1: hits.append((m, round(v)))
            c = k.Center()
            print(tgt, n, [round(x, 1) for x in (c.x, c.y, c.z)], hits)
