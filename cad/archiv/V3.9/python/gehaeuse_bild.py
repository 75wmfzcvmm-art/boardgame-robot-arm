import math, bild as BI, gesamt as G
SICHTBAR = ("basis","basis_deckel","manschette","grundplatte","gehaeuse_r","gehaeuse_l","oa_l","oa_r","nabe","kopf_l","kopf_r",
            "abd_l","abd_r","ua_l","ua_r","uah_l","uah_r","ua_v","hand","zinke","kam_halter","kamera","g_basis","g_fuehrung",
            "finger_o","finger_u","rollflansch","servo_nicken","servo_rollen","servo_greifer","anschlag_l","anschlag_r")
def szene(a1d, a2d, farbe):
    BI.COL["gehaeuse_r"] = BI.COL["gehaeuse_l"] = farbe
    items = BI.arm((0.0, math.radians(a1d), math.radians(a2d), 0, 0, 0))
    return [(n, s, c) for n, s, c in items if n in SICHTBAR and n not in ("anschlag_l","anschlag_r")]
HELL, OR = "#e4e7ea", "#f07c1e"
BI.render(szene(45, -70, HELL), "out/gehaeuse/Vorschau_vorne.png", 18, -55, "Schultergehäuse (hellgrau)", tol=0.25, zoom=1.0)
BI.render(szene(45, -70, OR), "out/gehaeuse/Vorschau_vorne_orange.png", 18, -55, "Schultergehäuse (orange)", tol=0.25, zoom=1.0)
BI.render([x for x in szene(80, -90, HELL) if x[0] in ("basis","manschette","grundplatte","gehaeuse_r","gehaeuse_l","oa_l","oa_r","nabe")],
          "out/gehaeuse/Vorschau_hinten_nah.png", 22, -145, "Schulter von hinten", tol=0.2, zoom=1.0)
BI.render([x for x in szene(20, -30, HELL) if x[0] in ("basis","manschette","grundplatte","gehaeuse_r","gehaeuse_l","oa_l","oa_r","nabe")],
          "out/gehaeuse/Vorschau_seite_nah.png", 10, -80, "Schulter von der Seite, Arm flach", tol=0.2, zoom=1.0)
