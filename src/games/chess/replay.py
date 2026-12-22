"""Eine Partie aus einer PGN-Datei nachspielen: planen, pruefen, simulieren oder am Arm ausfuehren.

    # planen + Kollisionspruefung + Daten fuer die 3D-Animation schreiben
    python -m games.chess.replay games/carlsen_nakamura_2026-12-03.pgn --export web/replay_data.json

    # am echten Arm (vorher Kalibrierung!), Zug fuer Zug mit Enter
    python -m games.chess.replay games/carlsen_nakamura_2026-12-03.pgn --run --port COM3 --step

    # Trockenlauf ohne Hardware (FakeBus, keine Kalibrierdatei noetig), erste 3 Halbzuege, 20-fach
    python -m games.chess.replay games/carlsen_nakamura_2026-12-03.pgn --dry-run --step --speed 20 --plies 3

Die Planung dauert einige Minuten (jede Pose wird geprueft). Das Ergebnis wird in
``build/<pgn-name>.plan.npz`` zwischengespeichert und beim naechsten Aufruf wiederverwendet.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import chess
import chess.pgn
import numpy as np

from arm.config import BOARD, GEOM, REPO_ROOT
from arm.trajectory import DT

from .move_planner import ChessTable, plan_game

PLAN_VERSION = "1"


def load_game(path: Path):
    with open(path, encoding="utf-8") as fh:
        game = chess.pgn.read_game(fh)
    if game is None:
        raise SystemExit(f"keine Partie in {path}")
    return game, list(game.mainline_moves())


def _cache_key(pgn: Path) -> str:
    src = [pgn.read_bytes()]
    for f in sorted((REPO_ROOT / "src").rglob("*.py")):
        src.append(f.read_bytes())
    calib = REPO_ROOT / "config" / "board_calibration.json"
    if calib.exists():
        src.append(calib.read_bytes())
    return hashlib.sha1(b"".join(src) + PLAN_VERSION.encode()).hexdigest()[:16]


def plan(pgn: Path, use_cache: bool = True, verbose: bool = True) -> dict:
    game, moves = load_game(pgn)
    cache = REPO_ROOT / "build" / f"{pgn.stem}.plan.npz"
    key = _cache_key(pgn)
    if use_cache and cache.exists():
        z = np.load(cache, allow_pickle=False)
        if str(z["key"]) == key:
            meta = json.loads(str(z["meta"]))
            if verbose:
                print(f"Plan aus Zwischenspeicher: {cache}")
            return dict(t=z["t"], q=z["q"], grip=z["grip"], label=z["label"], **meta)
    t0 = time.time()

    def prog(i, n, san):
        if verbose:
            print(f"\r  plane Zug {i}/{n}: {san:8s}", end="", flush=True)

    planner, table, plies = plan_game(moves, progress=prog)
    if verbose:
        print(f"\n  fertig in {time.time() - t0:.0f} s")
    tr = planner.traj
    t, q, grip = tr.as_arrays()
    meta = dict(
        headers=dict(game.headers), plies=plies, labels=tr.labels,
        events=[(float(a), b, c) for a, b, c in tr.events if b in ("attach", "detach")],
        marks=[(float(a), b) for a, b in tr.marks],
        min_clear=[(a, float(b), c) for a, b, c in tr.min_clear],
        log=planner.log, start_items=_start_items(),
    )
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, t=t, q=q, grip=grip, label=np.array(tr.label), key=key,
                        meta=json.dumps(meta))
    return dict(t=t, q=q, grip=grip, label=np.array(tr.label), **meta)


def _start_items():
    tab = ChessTable()
    out = []
    for iid, it in tab.items.items():
        pc = tab.piece_of[iid]
        out.append(dict(id=iid, type=pc.symbol().lower(), white=pc.color == chess.WHITE,
                        x=round(it.x, 1), y=round(it.y, 1), h=it.height, r=it.base_r,
                        grasp_h=it.grasp_h))
    return out


def report(p: dict):
    t, q = p["t"], p["q"]
    mc = p["min_clear"]
    fine = [c for c in mc if c[0].rsplit(": ", 1)[-1] in ("absenken", "greifen", "loslassen", "absetzen", "anheben")]
    move = [c for c in mc if c not in fine]
    worst = sorted(mc, key=lambda c: c[1])[:5]
    dq = np.abs(np.diff(q, axis=0)) / np.diff(t)[:, None]
    print(f"Partie: {p['headers'].get('White')} - {p['headers'].get('Black')} "
          f"({p['headers'].get('Date')}), {len(p['plies'])} Halbzuege")
    print(f"Fahrzeit gesamt: {t[-1] / 60:.1f} min, Mittel {t[-1] / len(p['plies']):.1f} s je Halbzug")
    print("Gelenkbereiche [Grad]:")
    for name, lo, hi, v in zip(("Basis", "Schulter", "Ellbogen", "Unterarm", "Nicken", "Rollen"),
                               np.degrees(q.min(0)), np.degrees(q.max(0)), np.degrees(dq.max(0))):
        print(f"  {name:9s} {lo:7.1f} .. {hi:6.1f}   max {v:5.1f} Grad/s")
    print(f"Kleinster Abstand beim Fahren (Arm + gehaltene Figur zu allem): "
          f"{min(c[1] for c in move):.1f} mm")
    print(f"Kleinster Abstand beim Greifen/Absetzen (Finger/Greifer zu Nachbarfiguren): "
          f"{min(c[1] for c in fine):.1f} mm")
    print("Die fuenf knappsten Stellen:")
    for lab, d, what in worst:
        print(f"  {d:5.1f} mm  {lab}  ({what})")
    if p["log"]:
        print(f"{len(p['log'])} Mal wurde die Transporthoehe angehoben, z. B.: {p['log'][0]}")


def export_web(p: dict, out: Path, fps: int = 25):
    """Kompakte JSON-Datei fuer web/replay.html (Gelenkwinkel, Greifer, Ereignisse)."""
    step = max(1, int(round(1 / (fps * DT))))
    idx = np.arange(0, len(p["t"]), step)
    if idx[-1] != len(p["t"]) - 1:
        idx = np.append(idx, len(p["t"]) - 1)
    q = np.round(np.degrees(p["q"][idx]) * 10).astype(int)       # 0,1 Grad
    data = dict(
        headers=p["headers"], fps=fps,
        t=np.round(p["t"][idx], 3).tolist(),
        q=q[:, [0, 1, 2, 4, 5]].tolist(),                              # Unterarm-Drehen ist immer 0
        grip=np.round(p["grip"][idx], 1).tolist(),
        label=p["label"][idx].tolist(), labels=p["labels"],
        events=p["events"], plies=p["plies"], items=p["start_items"],
        min_clear=p["min_clear"],
        geom=dict(shoulder_r=GEOM.shoulder_r, shoulder_z=GEOM.shoulder_z, l1=GEOM.l1, l2=GEOM.l2,
                  l_grip=GEOM.l_grip, housing_above_grip=GEOM.housing_above_grip,
                  housing_h=GEOM.housing_h, finger_below=GEOM.finger_below_grip,
                  finger_len=GEOM.finger_len, finger_depth=GEOM.finger_depth,
                  finger_width=GEOM.finger_width, board_z=BOARD.z, edge_x=BOARD.edge_x,
                  square=BOARD.square),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"Animationsdaten: {out} ({out.stat().st_size / 1e6:.1f} MB, {len(idx)} Bilder)")


def run_on_arm(p: dict, port: str | None, step: bool, speed: float,
               dry_run: bool = False, max_plies: int | None = None) -> dict:
    """Bahn am Arm abfahren. ``dry_run``: gleicher Ablauf mit ``FakeBus`` statt ``ServoBus``,
    ohne Pruefung auf die Kalibrierdatei (fehlt sie, gelten die Standardwerte im Speicher;
    es wird nichts gespeichert), alle Wartezeiten durch ``speed`` geteilt.
    ``max_plies``: nur die ersten N Halbzuege fahren."""
    from arm.config import Calibration
    from arm.hardware import Arm
    cal = Calibration.load()
    if dry_run:
        from arm.servo_bus import FakeBus
        bus = FakeBus([s.id for s in cal.servos])
        have_cal = (REPO_ROOT / "config" / "servo_calibration.json").exists()
        print(f"TROCKENLAUF mit FakeBus - kein Servo wird angesprochen "
              f"({'Kalibrierdatei' if have_cal else 'ohne Kalibrierung, Standardwerte'}, Tempo x{speed:g})")
    else:
        from arm.servo_bus import ServoBus
        if not (REPO_ROOT / "config" / "servo_calibration.json").exists():
            raise SystemExit("Keine Servo-Kalibrierung gefunden - erst `python -m arm.calibrate direction` und `zero`")
        bus = ServoBus(port or cal.port, cal.baudrate)
    arm = Arm(bus, cal)
    t, q, grip = p["t"], p["q"], p["grip"]
    plies = p["plies"][:max_plies] if max_plies else p["plies"]
    t_start = time.perf_counter()
    if dry_run:
        print("(Trockenlauf: Startaufstellung, Netzteil und Not-Aus werden nicht abgefragt)")
    else:
        print("Startaufstellung muss stehen, Reservedamen in der Ablage (siehe Animation).")
        input("Netzteil an, Not-Aus griffbereit (Netzstecker/Schalter). Enter = Drehmoment ein")
    arm.enable()
    arm.move_to(q[0], grip[0], duration=4.0 / speed if dry_run else 4.0)
    bounds = [0] + [int(np.searchsorted(t, ply["t1"])) for ply in p["plies"]] + [len(t) - 1]
    try:
        for k, ply in enumerate(plies):
            a, b = bounds[k], bounds[k + 1] + 1
            if step:
                input(f"Enter = {ply['label']}")
            else:
                print(ply["label"])
            tt = (t[a:b] - t[a]) / speed
            arm.play(tt, q[a:b], grip[a:b])
        if len(plies) == len(p["plies"]):
            arm.play((t[bounds[-2]:] - t[bounds[-2]]) / speed, q[bounds[-2]:], grip[bounds[-2]:])
    finally:
        arm.hold()
        if dry_run:
            arm.disable()
        elif input("Drehmoment aus? Arm vorher abstuetzen! [j/n] ").lower().startswith("j"):
            arm.disable()
        bus.close()
    res = dict(plies=len(plies), seconds=time.perf_counter() - t_start, bus=bus,
               packets=getattr(bus, "sent", None))
    if dry_run:
        print(f"Trockenlauf fertig: {res['plies']} Halbzuege, {res['packets']} Sync-Pakete, "
              f"{res['seconds']:.1f} s (geplant {t[bounds[len(plies)]] / 60:.1f} min bei Tempo 1)")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pgn", type=Path)
    ap.add_argument("--export", type=Path, help="JSON fuer web/replay.html schreiben")
    ap.add_argument("--no-cache", action="store_true")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--run", action="store_true", help="am echten Arm ausfuehren")
    mode.add_argument("--dry-run", action="store_true",
                      help="wie --run, aber mit FakeBus (keine Hardware, keine Kalibrierdatei noetig)")
    ap.add_argument("--port")
    ap.add_argument("--step", action="store_true", help="vor jedem Halbzug auf Enter warten")
    ap.add_argument("--speed", type=float, default=1.0,
                    help="<1 = langsamer (fuer die ersten Versuche z. B. 0.5); >1 nur nach Tests")
    ap.add_argument("--plies", type=int, metavar="N", help="nur die ersten N Halbzuege fahren")
    args = ap.parse_args(argv)
    if args.speed > 1.0 and args.run:
        print("Achtung: schneller als geplant - Gelenkgrenzen werden ueberschritten.", file=sys.stderr)
    p = plan(args.pgn, use_cache=not args.no_cache)
    report(p)
    if args.export:
        export_web(p, args.export)
    if args.run:
        run_on_arm(p, args.port, args.step, args.speed, max_plies=args.plies)
    elif args.dry_run:
        run_on_arm(p, args.port, args.step, args.speed, dry_run=True, max_plies=args.plies)


if __name__ == "__main__":
    main()
