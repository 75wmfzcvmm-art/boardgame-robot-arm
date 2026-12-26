# CAD V4

Arm ohne Riemen: Schulter 3:1 und Ellbogen 2:1 über gedruckte Stirnräder (Modul 1,5), Basis direkt auf einem Zapfen in zwei Lagern 6806.

| Ordner | Inhalt |
|---|---|
| `stl/` | Druckdateien, liegen schon richtig auf dem Bett, ohne Stützen |
| `step/` | jedes Teil einzeln |
| `fusion/` | ganze Baugruppe als STEP, dazu ein Skript, das in Fusion die Gelenke anlegt (noch nicht in Fusion getestet) |
| `python/` | CadQuery-Quellen. `params.py` = Maße, `gesamt.py` = Baugruppe, `druck.py` = Export der Druckteile |
| `archiv/` | ältere Stände, V3.9 mit Riemen |

Prüfungen: `pruef_pose.py` (Kollisionen über viele Haltungen), `pruef_montage.py` (Einbauwege, Schrauben, Werkzeug), `inseln.py` (Druck Schicht für Schicht), `momente.py` (Lasten).

Die Ausgabepfade in `druck.py`, `export_fusion.py`, `inseln.py`, `slicen.py` und `montage.py` müssen an deinen Rechner angepasst werden.
