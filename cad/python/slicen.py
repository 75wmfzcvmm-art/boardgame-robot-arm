"""Slict alle Druckteile mit PrusaSlicer (0,4er Duese, 0,2 mm, Geschwindigkeiten wie ein Centauri Carbon mit PETG).
1. Lauf: ohne Stuetzen -> Zeit und Gewicht. 2. Lauf: Stuetzen auf Automatik ab 40 Grad, Bruecken erlaubt -> wuerde der Slicer irgendwo stuetzen?"""
import subprocess, glob, os, re, json, sys
from concurrent.futures import ThreadPoolExecutor
O = "/home/claude/work/v4/out/STL"; TMP = "/tmp/sl"
BASIS = dict(bed_shape="0x0,256x0,256x256,0x256", max_print_height=256, nozzle_diameter=0.4, layer_height=0.2, first_layer_height=0.2, filament_density=1.27, filament_diameter=1.75, temperature=240, bed_temperature=75, gcode_flavor="klipper",
  extrusion_width=0.45, perimeter_extrusion_width=0.45, external_perimeter_extrusion_width=0.45, infill_extrusion_width=0.45, solid_infill_extrusion_width=0.45, top_infill_extrusion_width=0.42, first_layer_extrusion_width=0.5,
  external_perimeter_speed=100, perimeter_speed=160, infill_speed=180, solid_infill_speed=160, top_solid_infill_speed=100, bridge_speed=30, gap_fill_speed=80, travel_speed=400, first_layer_speed=40, small_perimeter_speed=60, max_volumetric_speed=11,
  default_acceleration=5000, perimeter_acceleration=4000, external_perimeter_acceleration=2500, machine_max_acceleration_x="10000,10000", machine_max_acceleration_y="10000,10000", machine_max_acceleration_extruding="10000,10000", machine_max_feedrate_x="500,500", machine_max_feedrate_y="500,500", machine_limits_usage="time_estimate_only",
  slowdown_below_layer_time=8, fan_below_layer_time=30, cooling=1, fill_pattern="gyroid", top_solid_layers=5, bottom_solid_layers=4, thin_walls=0, skirts=1, brim_type="outer_only")
KL = {"A": dict(perimeters=4, fill_density="40%"), "Z": dict(perimeters=6, fill_density="50%"), "R": dict(perimeters=6, fill_density="100%", fill_pattern="rectilinear"), "V": dict(perimeters=3, fill_density="20%"), "T": dict(perimeters=3, fill_density="20%", filament_density=1.21, max_volumetric_speed=3.5, external_perimeter_speed=30, perimeter_speed=40, infill_speed=40, solid_infill_speed=40)}
KLASSE = lambda n: "T" if "TPU" in n else "R" if n.startswith(("T2-3", "T4-6", "T4-7", "T2-4")) else "Z" if n.startswith(("T2-1", "T2-2")) else "V" if n.startswith(("T0-4", "T1-4", "T1-5", "T1-6", "T2-7", "T3-6", "T3-7", "T0-2")) else "A"
BRIM = {"T3-5": 8, "T2-6": 6, "T3-3": 4, "T1-2": 3, "T1-3": 3, "T4-4": 3, "T4-7": 3, "T4-9": 4, "T4-8": 3}
def lauf(f, stuetz):
    n = os.path.basename(f)[:-4]; c = {**BASIS, **KL[KLASSE(n)], "brim_width": BRIM.get(n[:4], 0)}
    if stuetz: c.update(support_material=1, support_material_auto=1, support_material_threshold=40, dont_support_bridges=1, raft_layers=0)
    ini = f"{TMP}/{n}{'_s' if stuetz else ''}.ini"; g = ini[:-4] + ".gcode"; open(ini, "w").write("\n".join(f"{k} = {v}" for k, v in c.items()))
    r = subprocess.run(["prusa-slicer", "-g", "--load", ini, "--center", "128,128", "-o", g, f], capture_output=True, text=True)
    if not os.path.exists(g): return n, dict(fehler=(r.stderr or r.stdout)[-300:])
    t = open(g).read(); m = re.search(r"filament used \[g\] = ([\d.]+)", t); z = re.search(r"estimated printing time \(normal mode\) = (.*)", t)
    d = dict(g=float(m[1]) if m else None, zeit=z[1] if z else None, warn=[l for l in (r.stdout + r.stderr).splitlines() if "arn" in l or "stab" in l.lower() or "overhang" in l.lower()][:4])
    if stuetz:
        E = 0.0; an = False
        for l in t.splitlines():
            if l.startswith(";TYPE:"): an = "Support" in l
            elif an and l.startswith("G1 ") and " E" in l:
                e = float(re.search(r"E(-?[\d.]+)", l)[1]); E += max(e, 0) if e < 5 else 0
        d["stuetz_mm"] = round(E, 1)
    os.remove(g); return n, d
if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True); F = sorted(glob.glob(O + "/*.stl")); F = [f for f in F if not sys.argv[1:] or any(a in f for a in sys.argv[1:])]; R = {}
    with ThreadPoolExecutor(2) as p:
        for s in (False,):
            for n, d in p.map(lambda f: lauf(f, s), F): R.setdefault(n, {})["stuetz" if s else "ohne"] = d
    for n, d in R.items(): print(f"{n:34s} {KLASSE(n)}", d["ohne"].get("g"), "g", d["ohne"].get("zeit"), d["ohne"].get("fehler", ""), d["ohne"].get("warn", ""))
    if not sys.argv[1:]: json.dump({n: dict(klasse=KLASSE(n), brim=BRIM.get(n[:4], 0), **{k: v for k, v in d["ohne"].items() if k != "warn"}) for n, d in R.items()}, open(os.path.dirname(O) + "/slicer.json", "w"), indent=1)
