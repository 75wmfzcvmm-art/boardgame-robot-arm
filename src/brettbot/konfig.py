"""Einstellungen und Kalibrierung. Beides liegt als lesbare JSON-Datei in ~/.brettbot."""
import json, os, pathlib

STANDARD = dict(
    port=None, kamera=0,
    roboter_farbe="schwarz",            # "schwarz" oder "weiss". Der Roboter sitzt an der Seite seiner Farbe.
    feld_mm=55.0, brett_abstand_mm=120.0, brett_z_mm=-45.0, tisch_z_mm=-60.0,
    greifhoehe_mm=dict(K=28, Q=28, R=25, B=25, N=25, P=24),
    figurhoehe_mm=dict(K=95, Q=85, R=55, B=70, N=60, P=50),
    ablage_seite="links",               # geschlagene Figuren, vom Roboter aus gesehen
    kraft_prozent=70, greifkraft_prozent=35, tempo=0.5,        # tempo: 0.1 (sehr langsam) bis 1
    stockfish=None, spielstaerke=5, bedenkzeit_s=1.0,
)


def ordner(sim=False):
    p = pathlib.Path(os.environ.get("BRETTBOT_HOME", pathlib.Path.home() / ".brettbot"))
    p = p / "simulation" if sim else p
    p.mkdir(parents=True, exist_ok=True)
    return p


def _lies(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def lade(sim=False):
    p = ordner(sim) / "einstellungen.json"
    k = {**STANDARD, **_lies(p)}
    if not p.exists(): p.write_text(json.dumps(k, indent=2, ensure_ascii=False), encoding="utf-8")
    return k


def kalibrierung(sim=False): return _lies(ordner(sim) / "kalibrierung.json")


def speichere(neu, sim=False):
    p = ordner(sim) / "kalibrierung.json"
    k = {**_lies(p), **neu}; t = p.with_suffix(".neu")
    t.write_text(json.dumps(k, indent=1, ensure_ascii=False), encoding="utf-8"); t.replace(p)
    return k
