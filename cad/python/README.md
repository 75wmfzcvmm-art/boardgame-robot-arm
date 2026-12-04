# CAD-Quellcode (CadQuery)

Alle Teile sind parametrisch in Python mit [CadQuery](https://cadquery.readthedocs.io) aufgebaut. Hauptmaße stehen in `params.py`.

| Datei | Inhalt |
|---|---|
| `params.py` | gemeinsame Maße, Toleranzen (Bohrungen, Einsätze, Lagersitze) |
| `basis.py` | Basisgehäuse, Bodendeckel, Manschette, Brettanschlag |
| `teil1_schulter.py`, `huelle.py` | Grundplatte, Wangen, Servohalter, Hauben und Deckel |
| `arm.py`, `verkleidung.py` | Oberarm-Nabe, Trägerschalen |
| `ellbogen.py` | Ellbogenköpfe, Unterarm, Unterarmhauben |
| `hand3.py`, `greifer2.py`, `kamera.py` | Handgelenk, Greifer, Kamerahalter |
| `kin.py`, `gesamt.py` | Kinematik, Gesamtbaugruppe in beliebiger Pose |
| `kabel.py` | Kabelwege K1–K7, S5–S7, Kamera-USB |
| `pruefung.py`, `kamtest.py`, `usbk.py` | Kollisionsprüfung über viele Posen |
| `momente.py` | statische Gelenkmomente |
| `druckcheck.py`, `druck_lage.py`, `stuetz.py`, `teilcheck.py`, `duenn.py` | Druckprüfung: Lage, Überhänge, Stützen, Wanddicke |
| `passtest.py` | Passungstest T0-0 |
| `export_alle.py`, `export_fusion.py` | Export STEP/STL bzw. Fusion-Dateien in Baugruppenlage |
| `archiv/` | ältere Fassungen einzelner Module |

```bash
pip install cadquery trimesh
python pruefung.py          # Kollisionsprüfung
python export_alle.py       # alle Teile exportieren
```

Die Ausgabepfade in `export_alle.py` und `export_fusion.py` zeigen noch auf die Arbeitsumgebung (`/mnt/user-data/outputs/...`) und müssen lokal angepasst werden.
