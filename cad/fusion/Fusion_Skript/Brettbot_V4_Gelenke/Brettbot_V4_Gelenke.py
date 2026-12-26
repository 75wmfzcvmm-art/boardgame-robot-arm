# Brettspiel-Roboter V4: importiert die Glieder als STEP und legt 6 Drehgelenke und 2 Schiebegelenke mit Grenzen an.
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
