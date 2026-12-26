"""Bewegliche Baugruppe: STEP je Glied, STEP der ganzen Baugruppe, gelenke.json und Fusion-Skript, das die Gelenke anlegt.
Haltung: J1 0, J2 60, J3 -84, Rest 0 (alle Servos auf 2048)."""
import json, os, shutil, unicodedata, gesamt as G, greifer2 as G2
from arm import *
AUS = "/home/claude/work/v4/out/Baugruppe"; SK = AUS + "/Fusion_Skript/Brettbot_V4_Gelenke"
POSE = (0.0, math.radians(60), math.radians(-84), 0.0, 0.0, 0.0); G0 = 10.0
GL = [("W", "Glied_0_Basis"), ("B", "Glied_1_Turm"), ("L1", "Glied_2_Oberarm"), ("L2", "Glied_3_Ellbogen"), ("L2b", "Glied_4_Unterarm"), ("L3", "Glied_5_Hand"), ("L4", "Glied_6_Greifer"), ("BO", "Backe_1"), ("BU", "Backe_2")]
BACKE = {"zst_o": "BO", "finger_o": "BO", "zst_u": "BU", "finger_u": "BU"}
FARBE = {"druck": (.93, .92, .9), "servo": (.2, .22, .25), "lager": (.72, .74, .78), "elektronik": (.12, .48, .3)}; ORANGE = {"kappe_s", "kappe_e", "kappe_au", "kappe_ao", "ritzel2", "ritzel3", "ritzel4", "finger_o", "finger_u"}
asc = lambda s: unicodedata.normalize("NFKD", s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss").replace("×", "x")).encode("ascii", "ignore").decode().replace(" ", "_").replace("(", "").replace(")", "").replace(",", "").replace("/", "_")
FUSION = r'''# Brettspiel-Roboter V4: importiert die Glieder als STEP und legt 6 Drehgelenke und 2 Schiebegelenke mit Grenzen an.
# In Fusion: Dienstprogramme > Skripte und Zusatzmodule > Skript hinzufuegen (+) > diesen Ordner waehlen > Ausfuehren.
import adsk.core, adsk.fusion, json, math, os, traceback

def run(context):
    app = adsk.core.Application.get(); ui = app.userInterface
    try:
        hier = os.path.dirname(os.path.realpath(__file__))
        with open(os.path.join(hier, "gelenke.json"), encoding="utf-8") as f: D = json.load(f)
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        des = adsk.fusion.Design.cast(app.activeProduct); des.designType = adsk.fusion.DesignTypes.ParametricDesignType
        root = des.rootComponent; occ = {}
        for g in D["glieder"]:
            vorher = {o.entityToken for o in root.occurrences}
            opt = app.importManager.createSTEPImportOptions(os.path.join(hier, "glieder", g["datei"])); opt.isViewFit = False
            app.importManager.importToTarget(opt, root)
            neu = [o for o in root.occurrences if o.entityToken not in vorher]
            if len(neu) != 1: raise RuntimeError("%s: %d neue Komponenten statt einer" % (g["datei"], len(neu)))
            neu[0].component.name = g["name"]; occ[g["id"]] = neu[0]
        occ["W"].isGrounded = True
        sk = root.sketches.add(root.xYConstructionPlane); sk.name = "Gelenkachsen"; fehler = []; J = {}
        for g in D["gelenke"]:
            try:
                p = [v/10.0 for v in g["ort_mm"]]; q = [a + 2.0*b for a, b in zip(p, g["achse"])]           # Fusion rechnet in cm
                P, Q = (sk.modelToSketchSpace(adsk.core.Point3D.create(*v)) for v in (p, q))
                li = sk.sketchCurves.sketchLines.addByTwoPoints(P, Q); li.isConstruction = True
                inp = root.asBuiltJoints.createInput(occ[g["kind"]], occ[g["eltern"]], adsk.fusion.JointGeometry.createByPoint(li.startSketchPoint))
                eig = adsk.fusion.JointDirections.CustomJointDirection
                if g["art"] == "drehen": inp.setAsRevoluteJointMotion(eig, li)
                else: inp.setAsSliderJointMotion(eig, li)
                j = root.asBuiltJoints.add(inp); j.name = g["name"]; J[g["name"]] = j
                lim = j.jointMotion.rotationLimits if g["art"] == "drehen" else j.jointMotion.slideLimits
                f = math.pi/180 if g["art"] == "drehen" else 0.1
                lim.isMinimumValueEnabled = True; lim.minimumValue = g["min"]*f; lim.isMaximumValueEnabled = True; lim.maximumValue = g["max"]*f
            except Exception: fehler.append(g["name"] + ": " + traceback.format_exc(limit=1))
        try:                                                      # beide Backen laufen gemeinsam
            root.motionLinks.add(root.motionLinks.createInput(J["Greifer Backe 1"], J["Greifer Backe 2"]))
        except Exception: fehler.append("Bewegungsverknuepfung der Backen bitte von Hand anlegen (1:1).")
        sk.isLightBulbOn = False; app.activeViewport.fit()
        ui.messageBox("Fertig: %d Glieder, %d Gelenke." % (len(occ), len(J)) + ("\\n\\nNicht geklappt:\\n" + "\\n".join(fehler) if fehler else "\\nZieh ein Glied mit der Maus oder oeffne ein Gelenk und gib einen Winkel ein."))
    except Exception:
        ui.messageBox("Fehler:\\n" + traceback.format_exc())
'''
def gelenke():
    F = G.frames(*POSE); r = []
    def g(name, eltern, kind, rahmen, ort, achse, art, lo, hi): 
        o = pt(F[rahmen], ort); q = pt(F[rahmen], tuple(a + b for a, b in zip(ort, achse))); r.append(dict(name=name, eltern=eltern, kind=kind, ort_mm=[round(v, 4) for v in o], achse=[round(b - a, 6) for a, b in zip(o, q)], art=art, min=lo, max=hi))
    g("J1 Basis", "W", "B", "B", (0, 0, Z_SHELF), (0, 0, 1), "drehen", -110, 110)
    g("J2 Schulter", "B", "L1", "L1", (0, 0, 0), (0, -1, 0), "drehen", 12 - 60, 108 - 60)
    g("J3 Ellbogen", "L1", "L2", "L2", (0, 0, 0), (0, -1, 0), "drehen", -160 + 84, -8 + 84)
    g("J4 Unterarm drehen", "L2", "L2b", "L2b", (X4_B0, 0, 0), (1, 0, 0), "drehen", -90, 90)
    g("J5 Nicken", "L2b", "L3", "L3", (0, 0, 0), (0, -1, 0), "drehen", -92, 91)
    g("J6 Rollen", "L3", "L4", "L4", (0, 0, 0), (1, 0, 0), "drehen", -150, 150)
    g("Greifer Backe 1", "L4", "BO", "L4", (0, 0, 0), (0, 1, 0), "schieben", G2.G_MIN - G0, G2.G_MAX - G0)
    g("Greifer Backe 2", "L4", "BU", "L4", (0, 0, 0), (0, -1, 0), "schieben", G2.G_MIN - G0, G2.G_MAX - G0)
    return r
def gruppen():
    F = G.frames(*POSE); out = {k: [] for k, _ in GL}
    for k, (gl, f, art, name) in G.alle(POSE, G0).items(): out[BACKE.get(k, gl)].append((k, place(f, F[gl]), art, name))
    return out
if __name__ == "__main__":
    shutil.rmtree(AUS, ignore_errors=True); os.makedirs(SK + "/glieder"); ges = cq.Assembly(name="Brettspiel-Roboter_V4"); R = gruppen()
    for k, n in GL:
        a = cq.Assembly(name=n); da = {}
        for key, s, art, name in R[k]:
            m = asc(name); da[m] = da.get(m, 0) + 1; m += f"_{da[m]}" if da[m] > 1 else ""
            a.add(s, name=m, color=cq.Color(*((1, .33, .02) if key in ORANGE else FARBE[art])))
        a.export(f"{SK}/glieder/{n}.step"); ges.add(a, name=n); print(n, len(R[k]), "Teile", flush=True)
    ges.export(AUS + "/Brettspiel-Roboter_V4_Baugruppe.step")
    json.dump(dict(haltung="J1 0, J2 60, J3 -84, J4 0, J5 0, J6 0 Grad, Greifer 20 mm offen", glieder=[dict(id=k, name=n, datei=n + ".step") for k, n in GL], gelenke=gelenke()), open(SK + "/gelenke.json", "w"), indent=1, ensure_ascii=False)
    open(SK + "/Brettbot_V4_Gelenke.py", "w", encoding="utf-8").write(FUSION); json.dump({"autodeskProduct": "Fusion360", "type": "script", "author": "Brettbot", "description": {"": "Importiert den Brettspiel-Roboter V4 und legt die Gelenke an"}, "supportedOS": "windows|mac", "editEnabled": True}, open(SK + "/Brettbot_V4_Gelenke.manifest", "w"), indent=1)
