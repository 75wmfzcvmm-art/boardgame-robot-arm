"""Einstellungen und Kalibrierung. Beides liegt als lesbare JSON-Datei in ~/.brettbot."""
import json, os, pathlib

BAUART = "V4"                            # Werte einer anderen Bauart (V3 hatte Riemen und neun Servos) werden nie übernommen
STANDARD = dict(
    bauart=BAUART,
    port=None, kamera=0,
    roboter_farbe="schwarz",            # "schwarz" oder "weiss". Der Roboter sitzt an der Seite seiner Farbe.
    feld_mm=55.0, brett_abstand_mm=120.0, brett_z_mm=15.0, tisch_z_mm=0.0,      # Höhen ab Tischplatte
    kopf_mm=18,                         # so weit ragt die Figur über den Greifpunkt. Ab 21 mm stößt sie ans Greifergehäuse
    figurhoehe_mm=dict(K=95, Q=85, R=55, B=70, N=60, P=50),
    ablage_seite="links",               # geschlagene Figuren, vom Roboter aus gesehen
    kraft_prozent=40, greifkraft_prozent=35,                   # 40 % reichen zum Tragen (höchste Last etwa 21 %)
    tempo=0.5,                          # 0.1 (sehr langsam) bis 1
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
    alt = _lies(p)
    if alt and alt.get("bauart") != BAUART:                     # Maße der alten Bauart würden den Greifer in den Tisch fahren
        p.replace(p.with_name("einstellungen_alt.json"))
        alt = {n: w for n, w in alt.items() if n in STANDARD and n not in ("bauart", "brett_abstand_mm", "brett_z_mm", "tisch_z_mm", "kraft_prozent")}
        print(f"Hinweis: Die Einstellungen waren noch für die alte Bauart. Höhen, Abstände und Kraft stehen jetzt auf {BAUART}, deine übrigen Werte bleiben.")
    k = {**STANDARD, **alt}
    if not p.exists(): p.write_text(json.dumps(k, indent=2, ensure_ascii=False), encoding="utf-8")
    return k


def kalibrierung(sim=False):
    k = _lies(ordner(sim) / "kalibrierung.json")
    return k if k.get("bauart") == BAUART else {}


def speichere(neu, sim=False):
    """Ergänzt die Kalibrierung. Ein Wert None löscht den Eintrag, weil er nach einem früheren Schritt neu bestimmt werden muss."""
    p = ordner(sim) / "kalibrierung.json"
    if p.exists() and not kalibrierung(sim): p.replace(p.with_name("kalibrierung_alt.json"))
    k = {n: w for n, w in {**kalibrierung(sim), "bauart": BAUART, **neu}.items() if w is not None}; t = p.with_suffix(".neu")
    t.write_text(json.dumps(k, indent=1, ensure_ascii=False), encoding="utf-8"); t.replace(p)
    return k
