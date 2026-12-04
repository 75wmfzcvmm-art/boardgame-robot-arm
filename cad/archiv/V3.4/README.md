# Brettspiel-Roboter – CAD-Paket (Version 3.3c)

Stand: 30.11.2026. Alle Maße in mm. Die Teile sind parametrisch in Python/CadQuery aufgebaut, alle Hauptmaße stehen in `Python/params.py`, Ellbogen und Unterarm in `Python/ellbogen.py`, Hand und Greifer in `Python/hand3.py`. Die STEP-Dateien lassen sich in Fusion 360 importieren, die STL-Dateien sind zum Drucken.

**Neu in 3.2 (Lagerung):**
- **Ellbogen wie die Schulter:** Welle Ø8 h6 × 80 in 2× 608. Angetrieben wird über zwei GT2-Riemen 40:60 (1:1,5). Die beiden Ellbogenservos sitzen jetzt hinten im Ellbogenkopf (bei 55 und 110 mm hinter der Achse), je einer pro Seite mit eigenem Riemen. Die 60er-Scheiben sind direkt an die Gabelwangen des Unterarms angeformt. Die Servowellen tragen dadurch keine Querkraft mehr.
- **Handgelenk-Nicken:** Die Bolzenseite läuft jetzt in einem 608 in der Lagerzinke, Achse ist ein Zylinderstift 8 × 16, eingepresst in die Unterarmwand. Die Hornseite hängt weiterhin am Servo.
- **Handgelenk-Rollen:** Dünnringlager 6804-2RS vorne in der Hand. Der Greifer sitzt auf einem eigenen Rollflansch, der im Lager läuft.
- Der Unterarm liegt wieder in der Oberarmebene, der seitliche Versatz aus 3.1 ist weg.
- Riemenabdeckungen links und rechts am Ellbogenkopf, abnehmbar.

**Neu in 3.3 (Greifer):**
- **Parallelgreifer mit Ritzel und zwei Zahnstangen**: Der Greiferservo sitzt koaxial auf der Rollachse und treibt ein Ritzel m1 z24. Die beiden Zahnstangen fahren gegenläufig, jede trägt einen Finger. Beide Backen bewegen sich symmetrisch, die Figur wird dadurch selbst zentriert.
- **Fin-Ray-Finger aus TPU 95A**: Sie legen sich um die Figur. Die Innenfläche ist geriffelt.
- Öffnung 6–40 mm. Dafür braucht es 81° Servodrehung (Gelenkwinkel = Weg / 12 mm).
- 3.3b leichter: dünne Führungsleisten mit Rippen statt Vollblock, Fenster in Rück- und Vorderwand, Ritzel erleichtert, Finger 32 statt 38 mm lang. Greifer ohne Servo ca. 25 g.
- 3.3c kompakter: Greiferservo quer gelegt, Gehäuse jetzt 45 × 37 mm statt 58 × 46 mm. Die Zahnstangen dürfen beim Öffnen seitlich herausfahren.
- Nickachse bis Greifpunkt jetzt 126,2 mm (vorher 116,1).

**Neu in 3.2c:**
- **Kein Alurohr mehr:** Die Oberarmschalen sind jetzt tragend (2,4 mm Wand), verklebt und an Nabe und Ellbogenkopf seitlich verschraubt. Biegesteifigkeit ca. 69 % der Alu-Lösung, Spannung unter 1 MPa. Es muss nichts mehr gebohrt werden.
- **Riemen 10 mm** statt 9 mm (Zahnbreite der Scheiben 11 mm). Ellbogen A jetzt mit **200 mm** statt 210 mm (Servo A sitzt 5 mm näher an der Achse).
- Beide Wellen **8 h6 × 80** (Schulter vorher 74), fertig abgelängt kaufen.

> **VORLÄUFIG:** Die Schnittstellen zum STS3032 (Wellenlage, Laschenbohrungen, Horn-Lochbild) sind aus den Außenmaßen im Datenblatt abgeleitet und **geschätzt**. Die Teile T3-3 und T4-1 bis T4-8 erst drucken, wenn sie mit der Herstellerdatei `STS3032-SCS2332_20200609.stp` abgeglichen sind.

## Lagerung je Gelenk

| Gelenk | Lagerung | Antrieb |
|---|---|---|
| Basis | Drehteller (dein Teil) | STS3215 |
| Schulter | Welle 8 h6 × 80 in 2× 608 | 2× STS3215, ein Riemen GT2 350 × 10, 40:120 |
| Ellbogen | Welle 8 h6 × 80 in 2× 608 | 2× STS3215, je ein Riemen GT2 200 / 320 × 10, 40:60 |
| Unterarm-Drehen | Dünnringlager 6806-2RS | STS3215 direkt |
| Nicken | Bolzenseite 608 auf Stift 8 × 16, Hornseite Servo | STS3032 direkt |
| Rollen | Dünnringlager 6804-2RS | STS3032 direkt |
| Greifer | Zahnstangen in gedruckter Führung (Gleitführung) | STS3032 über Ritzel |

## Kenndaten

| Größe | Wert |
|---|---|
| Achsen | Basis, Schulter (2 Servos), Ellbogen (2 Servos), Unterarm-Drehen, Nicken, Rollen + Greifer |
| Brett | Turniergröße, Feld 55 mm, König 95 mm (FIDE) |
| Basis-Drehachse bis Brettkante | 120 mm |
| Oberarm L1 / Unterarm L2 | 330 / 260 mm |
| Nickachse bis Greifpunkt | 126,2 mm |
| Bewegte Masse ab Schulter (ohne Figur) | ca. 820 g |
| Greifen von oben | ganzes Brett und Ablage, ohne Kollision |
| Greifen von der Seite | ab Reihe 5. Bei e4 und näher stößt die Hand an den Unterarm (Nickwinkel über ca. 105°). Das Feld davor muss frei sein. |

## Momente (statisch, über alle Felder und beide Greifarten)

| Gelenk | Maximum | am Servo | Servo |
|---|---|---|---|
| Schulter | 28,1 kg·cm | 4,7 kg·cm (2 Servos, 1:3) | 2× STS3215 |
| Ellbogen | 7,7 kg·cm | 2,6 kg·cm (2 Servos, 1:1,5) | 2× STS3215 |
| Unterarm-Drehen | 0,7 kg·cm (Unterarm 90° verdreht) | 0,7 | STS3215 |
| Nicken | 1,2 kg·cm (nur beim Greifen von der Seite, von oben ≈ 0) | 1,2 | STS3032 |
| Rollen | < 0,1 kg·cm | – | STS3032 |

Annahmen: PETG mit etwa 50 % effektiver Fülldichte, Schalen voll, STS3215 55 g, STS3032 20,6 g, 608 12 g, 6804 18 g, 6806 26 g, Stahlwellen voll gerechnet, Figur 50 g (`momente.py`). Schulter und Ellbogen liegen weit unter der Faustregel von etwa 10 kg·cm Dauerlast am STS3215. **Knappster Punkt: Nicken.** Beim Greifen von der Seite braucht der Nickservo bis zu 1,2 kg·cm, die Hälfte davon kommt allein von der Figur (50 g angenommen). Das ist fast das geschätzte Nennmoment des STS3032 (ca. 1,5 kg·cm; Blockiermoment laut Datenblatt 4,5 kg·cm). Beim Greifen von oben hängt die Hand senkrecht, das Moment ist dann fast null. Deshalb gilt: Seitliches Greifen nur kurz nutzen und beim ersten Test Last und Temperatur des Nickservos auslesen.

## Kollisionsprüfung

Geprüft mit vollem Figurensatz: a8, h8, a1, c1, d1, e1, e2 (greifen und tragen), Ablage, e2 mit Rollen 45°, e4 mit Unterarm 90° verdreht. **Keine Überschneidung.** Am engsten ist d1/e1 (Ellbogen 156° gefaltet). Dafür ist der Ellbogenkopf auf 45 mm Höhe begrenzt.
Die Riemen sind als Körper mitmodelliert: Abstand zur Abdeckung mindestens 0,9 mm (rechts) bzw. 1,7 mm (links). Nicht geprüft: Kabel.

## Gedruckte Teile (PETG, 4 Wände, 40 % Gyroid; Schalen und Abdeckungen 3 Wände, 15 %)

| Nr. | Teil | Anz. |
|---|---|---|
| T1-1 | Grundplatte (ersetzt 1.Layerbasis) | 1 |
| T1-2/3 | Wange rechts / links | je 1 |
| T1-4/5 | Servohalter Schulter hinten / vorne | je 1 |
| T1-6 | GT2-Scheibe 40 Zähne (Schulter 2×, Ellbogen 2×) | **4** |
| T2-1 | Oberarm-Nabe mit GT2-Zahnkranz 120 Zähne | 1 |
| T2-2/3 | Ellbogenkopf links (mit Rohraufnahme, Servo A) / rechts (Servo B), je mit Lagersitz 608 | je 1 |
| T2-4/5 | Riemenabdeckung links / rechts | je 1 |
| T3-1/2 | Unterarm links / rechts: Gabelwange mit angeformter GT2-Scheibe 60 Z, Gehäuse Achse 4, Lagersitz 6806 | je 1 |
| T3-3 | Unterarm vorne, drehend (Aufnahme Nickservo, Stiftbohrung) – vorläufig | 1 |
| T4-1 | Handkörper mit Lagerring 6804 – vorläufig | 1 |
| T4-2 | Hand-Lagerzinke mit Sitz 608 – vorläufig | 1 |
| T4-3 | Greifer-Basis (Wiege für den Greiferservo) – vorläufig | 1 |
| T4-4 | Greifer-Führungsgehäuse (Zahnstangenführung) – vorläufig | 1 |
| T4-5 | Rollflansch (Zapfen im 6804) – vorläufig | 1 |
| T4-6 | Ritzel m1 z24 (100 % Füllung) | 1 |
| T4-7 | Zahnstange mit Backenträger (100 % Füllung) | **2** |
| T4-8 | Fin-Ray-Finger, **TPU 95A**, 3 Wände, 15 % Füllung | **2** |
| T5-1 | Schulterhaube | 1 |
| T5-2/3 | Wangendeckel rechts / links | je 1 |
| T5-4 | Abdeckung vorne (über Schulterservo 2) | 1 |
| T6-1/2 | Oberarm-Trägerschale links / rechts (tragend, 6 Wände drucken) | je 1 |
| T6-3/4 | Unterarmhaube links / rechts | je 1 |

Druckhinweis: Die Ellbogenkopf-Hälften sind 214 mm lang. Auf der Trennfläche liegend drucken, das passt auf ein 220er-Bett nur diagonal. Die Lagersitze erst mit einem Testring prüfen (608: Ø22,15 wie an der Schulter).

## Kauf- und Normteile

| Pos. | Benennung | Norm | Anz. |
|---|---|---|---|
| 1 | Servo Feetech STS3215-C018 (12 V) | – | 6 |
| 2 | Servo Feetech STS3032 (6 V) | – | 3 |
| 3 | DC/DC-Wandler 12 V → 6 V, mind. 3 A | – | 1 |
| 4 | **Rillenkugellager 608 (8×22×7)**, ZZ oder 2RS | DIN 625-1 | **5** (Schulter 2, Ellbogen 2, Nicken 1) – vorhanden |
| 5 | Dünnringlager 6806-2RS (30×42×7) | DIN 625-1 | 1 |
| 6 | **Dünnringlager 6804-2RS (20×32×7)** | DIN 625-1 | 1 |
| 7 | Linearwelle Ø8 h6 × **80 mm**, fertig abgelängt (Schulter und Ellbogen) | ISO 286-2 | 2 |
| 8 | **Zylinderstift 8 m6 × 16** (Nickachse) | ISO 8734 | 1 |
| 9 | Scheibe 8,4 × 16 × 1,6 (zwischen Unterarmwand und Innenring) | ISO 7089 | 1 |
| 10 | Zahnriemen GT2, **10 mm**, geschlossen: **350 mm** (Schulter), **200 mm** und **320 mm** (Ellbogen) | Herstellerprofil | je 1 |
| 12 | Linsen-Blechschraube ST2,2 × 9,5 (Laschen STS3032) | ISO 7049 | 6 |
| 13 | Linsen-Blechschraube ST2,2 × 16 (Riemenabdeckungen, Unterarmhaube) / ST2,2 × 6,5 (Haube an Wange) | ISO 7049 | 10 / 2 |
| 14 | Zylinderschraube M2×4 bzw. dem Servo beiliegend (STS3215, ohne Basis) | ISO 4762 | 20 |
| 15 | Zylinderschraube M2×6 (Hornschrauben STS3032) | ISO 4762 | 6 |
| 16 | Zylinderschraube M3×5 / M3×6 (Hornschrauben STS3215: Scheiben / Achse 4) | ISO 4762 | 16 / 4 |
| 17 | Zylinderschraube M3×8 (Trägerschalen an Nabe und Kopf) | ISO 4762 | 8 |
| 17a | Zylinderschraube M3×10 (Greifer-Basis an Rollflansch) | ISO 4762 | 2 |
| 17b | Zylinderschraube M2×8 (Ritzel aufs Horn des Greiferservos) | ISO 4762 | 2 |
| 18 | Zylinderschraube M3×12 (Lagerzinke) | ISO 4762 | 2 |
| 19 | Zylinderschraube M3×16 (Kopfhälften hinten, Unterarm-Rohrwand) | ISO 4762 | 4 |
| 20 | Zylinderschraube M3×20 (Unterarm-Quersteg) | ISO 4762 | 2 |
| 21 | Zylinderschraube M3×25 (Kopfhälften vorne) | ISO 4762 | 2 |
| 22 | Sechskantmutter M3, Scheiben, Gewindestifte M3×16, Schrauben Schulter | ISO 4032, 7089, 4027, 4762 | wie V2 |
| 23 | Gewindeeinsatz M3, außen 4,5–5, Länge 5–6 | Herstellernorm | ca. 50 |
| 24 | 2K-Kleber oder Sekundenkleber (Trägerschalen verkleben) | – | 1 |

Die Schraubenlängen sind aus den Klemmlängen im Modell abgeleitet. Hornschrauben am echten STS3032 nachmessen.

## Elektrik und Software

- **Zwei Spannungen:** STS3215 laufen mit 12 V, STS3032 mit 6 V (4–7,4 V). Die drei STS3032 auf eine eigene Leitung vom 6-V-Wandler legen und mit dem 12-V-Strang **nur Daten und Masse** verbinden.
- **Protokoll:** Beide sind Feetech-Busservos der STS-Reihe. Ob STS3032 und STS3215 an einem Bus problemlos laufen, ist in den Datenblättern nicht ausdrücklich bestätigt. Vor dem Einbau mit einem STS3032 testen.
- **Bus-IDs:** 1 Basis, 2/3 Schulter, 4/5 Ellbogen, 6 Unterarm-Drehen, 7 Nicken, 8 Rollen, 9 Greifer.
- **Ellbogen-Übersetzung:** Gelenkwinkel = Servowinkel / 1,5. Servo B ist um die Längsachse gedreht eingebaut und braucht die **umgekehrte Drehrichtung**. Beide Servos eines Gelenks immer im selben Befehl (Sync Write) ansteuern und die Nullstellungen einzeln kalibrieren, sonst arbeiten sie über die Riemen gegeneinander.

## Normprüfung

| Bereich | Umsetzung | Status |
|---|---|---|
| Durchgangsbohrungen | ISO 273, Reihe mittel (M3 = 3,4, M2 = 2,4) | erfüllt |
| Senkungen | DIN 974-1 (M3: Ø6,5 × 3,4; M2: Ø4,4 × 2,1) | erfüllt |
| Schrauben, Muttern, Scheiben, Stifte | ISO 4762, 4032, 7089, 4027, 7049, 8734 | erfüllt |
| Wälzlager 608, 6804, 6806 | DIN 625-1 | erfüllt |
| Lagersitze im Druckteil | Die Norm verlangt H7/J7, im FDM nicht erreichbar. Presssitz +0,15 mm nach Testdruck. | bewusste Abweichung |
| Wellen 8 h6, Stift 8 m6 | ISO 286-2; Stiftbohrung im Druckteil Ø7,9 als Presssitz | Abweichung wie oben |
| Allgemeintoleranzen DIN ISO 2768 | gilt für spanende Fertigung, für FDM nicht anwendbar | – |
| Zahnriemen GT2 | Herstellerprofil, keine DIN-Norm | – |
| Technische Zeichnungen (DIN EN ISO 128/129) | noch nicht erstellt | offen |

## Montage

1. Schulter wie bisher: beide Servos mit Scheibe, Riemen 350 über alle drei Scheiben, spannen über die Langlöcher.
2. Ellbogenkopf: Servo A in die linke, Servo B in die rechte Hälfte (je 4× M2 durch die Langlöcher). Die 40er-Scheiben aufs Horn schrauben. 608 von außen in die Lagersitze pressen. Dann die Hälften verschrauben: vorne 2× M3×25 von rechts (Zugang durch die Löcher in der rechten Riemenabdeckung), hinten 2× M3×16 durch die Rohraufnahme.
3. Ellbogen: Welle 80 durch beide 608 schieben, die Riemen über die 60er-Scheiben der Wangen legen, beide Unterarmhälften auf die Welle setzen und am Quersteg verschrauben. Das spannt die Innenringe leicht gegeneinander vor. Riemen über die Servo-Langlöcher spannen, dann die Riemenabdeckungen aufsetzen (je 3× ST2,2 × 16).
3a. Oberarm: Die beiden Trägerschalen auf der Trennfläche verkleben und an den Rippen verschrauben (M3×16). Dann seitlich an die Nabe und den Ellbogenkopf schrauben (je Seite 2× M3×8 pro Ende).
4. Unterarm-Drehen: wie in V3 (Servo und 6806 in eine Hälfte legen, Unterarm vorne mit dem Zapfen durchs Lager aufs Horn, zweite Hälfte drauf).
5. Nicken: Zylinderstift 8 × 16 in die Wand des drehenden Unterarmteils pressen, Scheibe ISO 7089-8 aufstecken. Nickservo einsetzen, Handkörper aufs Horn (2× M2), 608 in die Lagerzinke pressen, Zinke auf den Stift schieben und mit 2× M3×12 am Quersteg festschrauben.
6. Rollen: Rollservo von +Y in den Handkörper schieben (2 Blechschrauben). 6804 in den Ring pressen. Den Rollflansch von vorne durch den Ring auf das Horn setzen, 2× M2×6 durch die Zugangslöcher anziehen. Dann den Greifer mit 2× M3×8 vorne anschrauben.
7. Kabel: Achse 4 durch die seitlichen Fenster im hinteren Unterarm, dann durch die Stirnwand der Unterarmhaube nach hinten in den Ellbogenkopf. Dort eine Schlaufe lassen, weil das Gelenk bis 156° faltet. Den Unterarm in der Software auf etwa ±90° begrenzen.

## Offene Annahmen

- STS3032: Wellenlage 5,6 mm aus der Mitte, Laschenbohrungen bei ±13,9 mm, Horn Ø20 mit 2 Löchern auf r = 7. **Mit der STP-Datei prüfen.**
- Drehteller etwa 8 mm und Brett 15 mm dick (`BOARD_Z`)
- Horn des STS3215 hat M3-Gewinde
- Die Figuren wiegen höchstens 50 g
- GT2-Riemen 200, 320 und 350 mm in 10 mm Breite sind im Angebot des Händlers verfügbar (laut Tobias' Screenshot)

## V3.4: neue Basis (T0-1, T0-2) und Grundplatte mit Nabe

- **T0-1 Basis-Gehäuse:** hohl, Wand 2,4, Deck 3 mm, 6 Rippen. **Kopfüber drucken**, mit der Deckfläche aufs Bett, dann ohne Stützen. Ca. 95 cm³ statt 578 cm³ der alten Basis. Außen-Ø 148,5 und Drehteller-Lochbild 83 mm (Ø 5,5) aus Tobias' Datei übernommen, jetzt als Durchgangslöcher, damit man von unten mit dem Schraubendreher an den Drehteller kommt.
- **Basis-Servo:** hängt mit 4× M2-Senkschraube (DIN 965, M2×6, Tiefe am Servo prüfen) unter dem Deck. Die Welle liegt in der Drehachse, das Gehäuse zeigt nach −Y.
- **T1-1 Grundplatte:** Statt der 2-mm-Aussparung hat sie jetzt eine Nabe Ø 30 nach unten. Die reicht durch den Drehteller (9 mm) bis aufs Horn (Hornfläche Z −9,2). Verschraubt wird mit 4× M3×16 von oben, Lochkreis 14.
- **Kabel:** zwei Bogenfenster im Deck (vorne −35…55°, hinten 125…215°, r 21–33). Dazu hinten Ø 8 für eine DC-Einbaubuchse 5,5×2,1 (M8) und ein Durchlass 22×10.
- **T0-2 Bodendeckel:** 3 mm, mit 3× M3-Senkschrauben (ISO 10642) in Einsätze im Gehäuse. Unter dem Servo ist ein Fenster, weil der Servoboden bis 0,7 mm über den Tisch reicht. 4 Abstandshalter für den Servo-Treiber (Lochbild 48×28, wie in Tobias' Datei, M3-Einsätze). 3 Laschen mit Ø 4,5 zum Festschrauben am Brett oder an der Grundplatte darunter.
- **Annahmen, bitte prüfen:** Drehteller 93 × 93 × 9 mm mit offener Mitte (≥ Ø 60). Wie die untere Platte am Deck festgemacht wird, ist offen; Lochbild der unteren Platte nachmessen. Die Lage des Steckers auf dem Servo-Treiber ist unbekannt, deshalb ist der Durchlass grob bemessen.
- **Montagereihenfolge:** (1) Wangen von unten an die Grundplatte schrauben. (2) Servo unter das Deck, Drehteller aufs Deck. (3) Grundplatte auf den Drehteller und aufs Horn, 4× M3×16 von oben. (4) Erst danach die Servohalter montieren, denn sie decken zwei Hornschrauben ab.
