# Entwicklungsverlauf Brettspiel-Roboter

Chronik der Konstruktion bis Stand V3.6 (4.12.2026). Details zu jeder Version stehen in [`cad/README.md`](../cad/README.md), die Bauanleitung in [`Druck-und-Montageanleitung.md`](Druck-und-Montageanleitung.md).

## Ausgangslage und Grundentscheidungen (Oktober 2026)

- Eigener Arm statt fertigem Bausatz (z. B. SO-101): selbst konstruieren ist Teil des Projekts.
- Antrieb mit Feetech-Busservos: 6× STS3215 (12-V-Variante) sind vorhanden.
- Schachbrett in Turniergröße (Feld 55 mm, König 95 mm), Drehteller als Basis, Riemenuntersetzung an der Schulter.
- 20 Kugellager 608ZZ vorhanden, daher Wellen 8 mm in 608 an Schulter und Ellbogen.
- Drucker: Elegoo Centauri Carbon (256 × 256 × 256 mm), Material PETG, Finger und Manschette TPU 95A.

## Versionen

| Version | Datum | Wesentliche Änderungen |
|---|---|---|
| V1 | Okt./Nov. 2026 | erste Schulter: Grundplatte, Wangen, Servohalter, GT2-Scheiben (`cad/archiv/V1_Schulter`) |
| V3.1 | Nov. 2026 | Unterarm mit Drehachse 4 (6806), Handgelenk Nicken/Rollen mit STS3032 |
| V3.2 | Nov. 2026 | Ellbogen wie die Schulter: Welle 8 × 80 in 2× 608, zwei Servos über GT2-Riemen 40:60. Nicken auf Stift 8 × 16 im 608, Rollen im 6804. Alurohr entfällt, Oberarmschalen tragen selbst |
| V3.3 | 30.11.2026 | Parallelgreifer mit Ritzel m1 z24 und zwei Zahnstangen, Fin-Ray-Finger aus TPU, kompaktes Greifergehäuse (`cad/archiv/V3.3`) |
| V3.4 | 1.12.2026 | neue hohle Basis (kopfüber gedruckt), Bodendeckel mit Platz für den Servotreiber, Grundplatte mit Nabe aufs Basishorn (`cad/archiv/V3.4`) |
| V3.5 | 1.–2.12.2026 | Kabelplan K1–K7 und S5–S7 kollisionsfrei, Basis 12 mm höher, Steckerfenster, Druckprüfung aller Teile (Lage, Überhänge, Stützen), TPU-Manschette am Sockel |
| V3.6 | 2.–4.12.2026 | Kamera am Handkörper, Gesamtprüfung mit Korrekturen, Passungstest, Brettanschläge, runde Schulterhaube |

## Entscheidungen und warum

| Thema | Entscheidung | Begründung |
|---|---|---|
| Steuerung | über den Laptop, Bus-Servo-Adapter per USB | keine eigene Steuerplatine nötig |
| Buskabel | vorgecrimpte 5264-Pigtails (3-polig, 2,5 mm) an Silikonlitze 22 AWG gelötet | kein Crimpwerkzeug nötig; JST-SM und das Crimpset SN2549 passten nicht |
| Spannung STS3032 | Mini560 Pro, 5 V fest | 3 € statt ca. 55 € für den Pololu D36V50F6 (der zuerst genannte Preis von 22 € war ein Fehler). STS3032 läuft mit 4,8–6 V, bei 5 V ca. 15–20 % weniger Moment |
| Netzteil | Mean Well GST60A12-P1J (12 V, 5 A), bei Conrad | Markennetzteil aus deutschem Handel statt AliExpress |
| Abdeckungen | keine Schulterverkleidung; Sockel oben mit TPU-Manschette (Dehnsitz) | Schulter bleibt zugänglich, Drehteller verdeckt |
| Harmonic Drive | nicht übernommen | aktuelles Riemenkonzept hat genug Reserve, Harmonic Drive wäre aufwendiger und teurer |
| Kamera | Arducam B0468 (IMX323, UVC) oben auf dem Handkörper, 8° geneigt | Kamera am Arm statt fest über dem Brett, damit der Roboter mit jedem Spiel funktioniert. Bei 8° liegen Finger und Figur im unteren Bildviertel |
| Greiferkennung | Last- und Positionswert des Greiferservos auslesen | Piezo misst nur Änderungen und eignet sich nicht für statisches Halten; FSR wäre die Alternative |
| Zweiter Ellbogenservo | bleibt | rechnerisch reicht einer (5,5 kg·cm), die Servos sind aber vorhanden und geben Reserve beim Beschleunigen |
| Gewindeeinsätze | Bohrung 4,0 mm | Test 4.12.: 3,8/4,0/4,2 passen alle, 4,0 ist die übliche Herstellerempfehlung und schont dünne Wände |

## Gesamtprüfung V3.6 (2.12.2026)

- **Momente** (mit Kamera, 15 g angenommen): Schulter 29,0 kg·cm (4,8 je Servo), Ellbogen 8,3 (2,8 je Servo), Nicken 1,32 nur beim Seitgriff. Knappster Punkt bleibt der Nickservo: STS3032 hat 1,5 kg·cm Nennmoment bei 6 V, bei 5 V grob 1,25. Standard ist deshalb der Griff von oben.
- **Kollisionen**: alle Prüfposen von oben, Seitgriff e5/e6/h8, Unterarm 90° frei. Kamera in 132 Posen frei, alle Kabel frei.
- **Korrigierte Fehler**:
  - T3-1: Senkung für M3×20 hatte den 6,6 mm breiten Quersteg fast ausgehöhlt (0,05 mm Restwand), jetzt M3×45 mit Kopf in der Wange.
  - T3-3: 0,75-mm-Stege neben dem Nickservo und 0,2-mm-Haut unter der Fase.
  - T5-4: 0,3 mm Wand neben dem M3-Loch in den Laschen.
  - T5-1: 0,6-mm-Steg an der Riemenöffnung; Befestigung über dünne Laschen ersetzt durch Säulen mit M3×35; Umriss rund (r 70) statt rechteckig.
  - T4-5: 0,7 mm Wand zum Lagersitz, jetzt 0,9 mm.
  - T4-9: Senkung ging durch die ganze Fußplatte.
  - Kamera-USB-Kabel lief durch Wandler, Wange und Treiber, neu geführt (1,52 m im Roboter).

## V3.7: Schultergehäuse (8.–9.12.2026)

- **Anlass**: Riemenscheiben, Nabe und Servos der Schulter lagen offen; Haube, Wangendeckel und Frontabdeckung waren drei verschiedene Formen.
- **Erster Versuch verworfen**: Kappe als Ring R 46 um die Schulterachse, an die Wangendeckel angeformt. Sah unruhig aus (Ring, Deckel und Haube passten optisch nicht zusammen).
- **Lösung**: ein Gehäuse aus zwei Halbschalen, Trennung in der Mitte wie bei den Oberarmschalen.
  - Seitenansicht: oben R 48 um die Schulterachse, hinten schräg abfallend; Draufsicht: Kreis R 70 um die Basisachse; Seiten eben bei ±47,5 (bündig mit der Grundplatte).
  - Kanten R 7, Wand überall 2,2 mm (Innenform per 3D-Offset aus derselben Kernform, deshalb auch in den Rundungen gleich dick).
  - Armschlitz ±19,6 mm breit, radial geschnitten (keine Messerkanten), gibt die Schulter von etwa 12° bis 108° frei. Arbeitsbereich inkl. Tragehöhe: 18,6° bis 101,6°.
  - Befestigung: je Hälfte 2× M3×10 in die vorhandenen Einsätze außen an den Wangen, Kopf versenkt; Steckfalz an der Naht.
- **Prüfung**: 170 Posen (alle 64 Felder in Brett- und Tragehöhe, Extremlagen) ohne Kollision; nur bei 108° Schulter und voll eingeklapptem Ellbogen berührt die Kamera minimal die Kante (außerhalb des Arbeitsbereichs). Beide Hälften lassen sich seitlich kollisionsfrei aufschieben.
- **Ersetzt**: T5-1 bis T5-4 aus V3.6 (archiviert unter `cad/archiv/V3.6_Schulterhaube`), die 2× M3×35 entfallen.

## Passungen nach Stufentest (11.12.2026)

- Erster Passtest T0-0: alle Bohrungen deutlich zu eng. Danach Stufentest T0-0b (Ringe mit steigendem Durchmesser).
- **Welle 8 h6 (W)**: 8,30 mm lässt sich von Hand einschieben, ohne Spiel → `SHAFT_HOLE = 8.30` (vorher 8,25). Betrifft T2-1 Oberarm-Nabe und T3-1/T3-2 Unterarm-Wangen.
- **Stift 8 × 16 (S)**: Presssitz knapp unter dem Schiebesitz → `PIN_HOLE = 8.25` (vorher 8,15). Betrifft T3-3.
- **M3-Durchgang**: 3,5 bis 4,1 passen, 3,7 am besten → `M3_CLEAR = 3.7` (vorher 3,4). Keine neuen dünnen Stellen (Vergleich alt/neu mit duenn.py).
- **Drehteller**: Lochbild innen 77,35 mm bei Löchern Ø 4 → 81,35 Mitte-Mitte (vorher 83), beide Platten gleich. Befestigung noch offen.
- Offen: Lagersitze 6806/6804 (Lager noch nicht geliefert).

## V3.7b: Gesamtdurchsicht Stabilität und Druckbarkeit (12.12.2026)

Anlass: Die rechte Schulterwange war so nicht druckbar. Die Aussparungen für die Servostecker liefen in die Fenster, die Schenkel hingen an 0,03–0,4 mm dünnen Stegen. Danach wurde der ganze Roboter Teil für Teil geprüft: dünne Wände (Strahlverfahren, `duenn.py`), Schnittbilder an jeder auffälligen Stelle, Kollisionen über alle Prüfposen (`pruefung.py`). Dabei wurde auch die Ausnahmeliste für „absichtliche“ Kontakte (`gesamt.IGNORE`) einzeln nachgeprüft.

| Teil | Fehler | Änderung |
| --- | --- | --- |
| T1-2/T1-3 Wangen | Stecker beider Schulterservos zeigen in die rechte Wange (bis Y 32,2), beim hinteren Servo teils außerhalb des Umrisses; Kabel biegen in der Wange um (Y 35). Durchbruch ließ 0,03–0,4 mm Stege | Wangen 14,5 statt 10 mm (nach außen, unter dem Schultergehäuse), hinterer Schenkel senkrecht bis Z 40; Steckertaschen 8 mm tief, zum Fenster offen, dahinter 6,5 mm volles Material, außen 3 mm Rand. Stecker und alle Kabel frei |
| T5-1/T5-2 Schultergehäuse | Folge der dickeren Wangen | Senkschrauben M3×8 ISO 10642 statt Zylinderkopf M3×10 |
| T1-1 Grundplatte | Mittelloch und vier Kopfsenkungen der Hornschrauben ließen 0,25-mm-Stege | eine gemeinsame Tasche; Einsätze für die alte Haube und Frontabdeckung entfallen (8 → 4 Einsätze) |
| T1-4/T1-5 Servohalter | Steg Hornöffnung–M2-Loch 0,74 mm; Langloch lief aus dem Boden (0,03 mm); Kopftaschen ließen Keile | Hornöffnung Spiel 0,6 statt 1,25 (Steg 1,39 mm); Boden 5 mm länger; eine gemeinsame Kopftasche |
| T2-2/T2-3 Ellbogenkopf | **Servos passten nicht**: Innenweite 32,8, Gehäuse 33,1 + Lagerbuckel/Polster unten 1,9 mm → bis 2,5 mm in der Gegenwand (war in `IGNORE` ausgenommen). M2-Langloch lief fast in die Hornöffnung. Senkung im Sockel brach oben aus | Taschen für die Servo-Unterseiten (0,8 bzw. 2,6 mm tief); Hornöffnung 0,6 Spiel, Langloch sauber mit ihr verbunden; Schrauben im Sockel Z ±8 statt ±9,5 |
| T6-1/T6-2 Oberarm-Trägerschalen | Rippen nur 6 mm breit: Gewindeeinsatz Ø4 mit 0,5–0,7 mm Seitenwand, Kopfsenkung Ø6,5 breiter als die Rippe | Rippen 10 mm; Schrauben Z ±11,5 statt ±12,5 |
| T6-3/T6-4 Unterarmhauben | Stirnwand und Innenseite lagen in den Unterarm-Wangen (bis 620 mm³, in `IGNORE` ausgenommen); Fase ließ eine 0,4-mm-Haut | Querschnitt am Ellbogen breiter/höher, Ecke R6, Schlitze in der Stirnwand; Fase senkrecht beendet |
| T3-1 Unterarm-Wange | Kopfsenkung im Quersteg ließ unten 0,25 mm | Schrauben Z +6,5/−5 (je 1,25 mm Material) |
| T4-1 Handkörper | Arme ragten 0,2 mm in den 6804-Sitz (in `IGNORE` ausgenommen) | Arme enden am Lagersitz |
| T4-4 Greifer-Führung | Rundung R4 an 1,6-mm-Platten → Messerkanten | R1,4 |
| T0-1 Basis | M2-Senkungen liefen in die Hornöffnung | Hornöffnung 21,2 statt 23,5 |

Nicht geändert, weil Messeffekt oder gewollt: Zahnflanken (GT2-Scheiben, 120 Z, 60 Z), spitze Schnittkanten an Bohrungen in gewölbten Flächen, Bord 0,8 mm (T4-1, T4-2), Fin-Ray-Rippen 0,8 mm (TPU), Manschettenlippe (TPU), T3-3-Fenster (56°-Kante).
Prüfposen danach: alle Greif-/Tragposen, Ablage, Seitgriff e5/e6/h8, Unterarm 90° ohne Kollision (e1–e4 waagrecht sind wie bisher ungültige IK-Lösungen).

## V3.7c: Befestigung des Drehtellers (12.12.2026)

- Gemessen: Lochbild 81,35 mm Mitte-Mitte, Löcher Ø 4, beide Platten gleich, Gesamthöhe 8,9 mm.
- Untere Platte 45° gedreht: 3× M3×6 ISO 7380 von oben in Einsätze im Deck von T0-1 (0°, 90°, 270°; bei 180° liegt der Servo-Treiber darunter).
- Obere Platte: 4× M3×6 ISO 7380 von unten in Einsätze der Grundplatte; Zugang durch 4 Rohre Ø 7 im Basis-Gehäuse an den Diagonalen (bei J1 = 0 genau unter den Löchern; Weg geprüft, frei).
- Flachköpfe, weil sich untere und obere Köpfe zwischen den Platten begegnen (je 1,65 mm, Spalt angenommen ~5,9 mm bei 1,5 mm Blechdicke).
- Drehteller-Platzhalter im CAD jetzt als zwei Bleche mit Kugelring statt Vollblock.

## V3.8: STS3032 nach echten Messwerten (14.12.2026)

Gemessen mit dem Messschieber (vorher alles aus dem Datenblatt geschätzt):

| Maß | vorher angenommen | gemessen |
|---|---|---|
| Gehäusehöhe (ohne Buckel) | 22,5 | **27,6** |
| Laschen (Unterseite … Oberseite) | 15,5 … 18,0 | **21,0 … 22,4** (1,4 dick) |
| Laschenlöcher Mitte–Mitte / Ø | 27,8 / 2,2 | **28,0** (innen 25,75 + 2,25) / **2,25** |
| Welle bis nächstes Gehäuseende | 6,0 | 6,0 ✓ |
| Höhe mit Horn | 27,5 | **33,0** |
| Horn | Ø 20, 3,5 dick | **Ø 18**, Scheibe 2,0 + schmale Nabe 2,25 |

Der Servo ist also 5,5 mm länger. Der Abstand Hornfläche–Laschenunterseite bleibt aber 12,0 mm, deshalb bleiben alle Laschenplatten und Hornflächen an ihrem Platz; nur der Körper ragt weiter nach hinten.

| Teil | Änderung |
|---|---|
| T3-3 Unterarm vorne | Nickservo je 2,75 mm nach außen verteilt: Hornfläche Y −19,0, Servoboden Y 14,0, Stiftwand 14,3…21,3 |
| T3-3 Unterarm vorne | Fase oben am Trägerende tiefer (Ende Z 3,8 statt 6,6) und Schräge an den Führungsleisten: Nicken bis 108° frei (Seitgriff e5) |
| T4-1 Handkörper | Rollservo-Platte 39…43 (Hornfläche/Rollachse X 55 statt 49,5), Gabel 5,5 mm breiter: Hornzinke −23…−19 |
| T4-1 Handkörper | Rundung nur noch an den hinteren Kanten: Laschenauflage Rollservo vorher nur 42 %, jetzt voll |
| T4-2 Lagerzinke | 22,1…29,9 (608 bei 22,9…29,9) |
| T4-3/T4-4 Greifer | 5,5 mm weiter vorne; Rückwand liegt auf der 1,4-mm-Lasche |
| T4-4 Führungsgehäuse | Vorderwand: Zugang zu beiden Laschenschrauben des Greiferservos (Langloch bei Y +8,4, Kerbe bei Y −19,6); vorher war eine Schraube nicht erreichbar |
| Kinematik | L_GRIP 126,2 → 137,2 mm (Rollservo + Greiferservo je 5,5 länger); Nickmoment waagrecht 1,44 kg·cm (Nenn 1,5 / Spitze 4,5) |

Unabhängige Durchsicht (zweiter Agent): alle drei Servos ohne Überschneidung, Laschenbohrungen fluchten, Hornflächen liegen an, Schraubenlängen ST2,2×9,5 und M2×6 passen weiter. Die Servo-Paare stehen nicht mehr in `IGNORE`.

## V3.8b: STS3032-Feinabgleich mit STEP-Modell (14.12.2026)

Tobias hat ein nachgebautes STEP-Modell des Servos geschickt ("Feetech STS2032 20g v7", Fusion) und zwei Werte nachgemessen.

| Maß | V3.8 | V3.8b | Quelle |
|---|---|---|---|
| Laschenlöcher | 2, mittig | **4** (2 pro Lasche), längs 28,0, quer 7,25 | gemessen (quer außen 9,5) |
| Laschenunterseite bis Hornoberkante | 12,0 | **12,33** | gemessen |
| Welle bis Gehäuseende | 6,0 | **5,7** | STEP |
| Kabelaustritt | Gegenseite (Annahme) | **Wellenseite**, 7,5 über der Unterseite, Block 6 × 4 | gemessen + STEP |

| Teil | Änderung |
|---|---|
| T3-3 Unterarm vorne | Kabel kommt jetzt vorne zur Hand hin heraus: Kanal an der −Z-Seite neben dem Servo, durch die Stirnwand ins Rohr. Altes Kabelloch hinten entfällt. Kabelbogen bleibt innerhalb r 14 um die Nickachse (Quersteg der Hand ab r 15,5) |
| T3-3, T4-1, T4-3 | 4 Vorbohrungen pro Servo |
| T4-4 Führungsgehäuse | Zugänge in der Vorderwand auf Z ±6,3 vergrößert (4 Schrauben) |
| Kabel S6/S7 | Rollservo: Stecker zeigt nach unten, Kabel unter dem Servo nach +Y heraus. Greiferservo: Stecker zur +Y-Seite, Kabel als Bogen r 26,5 um die Rollachse (geprüft Rollen ±150°) |
| Kabellängen bis Verteiler | S5 58 mm, S6 135 mm, S7 188 mm (bei Rollen ±150° bis 250 mm) |

## V3.8d: Lagertest (16.12.2026)

| Lager | Sitz | Ergebnis | Änderung |
|---|---|---|---|
| 6804 (Hand, Rollachse) | 32,20 | passt perfekt | keine |
| 6806 (Unterarm, Drehachse) | 42,20 | geht rein, etwas locker | **42,10** (T3-1/T3-2) |

Neu: **T0-0c Passtest 6806** mit dem neuen Außensitz 42,10 und einem Stufenzapfen 30,0 / 29,9 / 29,8 / 29,7 für den Innenring (Zapfen von T3-3, bisher ungetestet).

Ergebnis T0-0c (16.12.): Außensitz 42,10 passt, Innenring sitzt stramm auf 30,0 → Zapfen von T3-3 bleibt 30,0.

## V3.8e: Kamerahalter für innomaker U20CAM-1080P (16.12.2026)

Gemessen: Platine 32,1 × 32,1 mm, 4 Löcher Ø 2,5, innen zu innen 24,9 → Lochbild 27,4 × 27,4.

| Teil | Änderung |
|---|---|
| T4-9 Kamerahalter | Platte 32,1 statt 38, ein Lochbild 27,4 (vorher 28 und 34 für die Arducam), Distanzhülsen Ø 4,4 |
| T4-9 / T4-1 | Halterschrauben 3,5 mm nach vorn (Einsätze im Handdach bei X 22 statt 18,5): die Schraubenköpfe hätten bei 106–108° Nicken den Unterarm gestreift (vorher nicht geprüft, Köpfe waren nicht modelliert); Fußplatte beginnt bei X 18, M3-Bohrung hatte vorher keinen Rand |



- [x] STS3032 nachgemessen (V3.8)
- [x] STS3032: Kabelaustritt (V3.8b, Wellenseite)
- [x] STS3032: Lochbild im Horn gemessen (V3.8c: innen 10,55, Ø 1,55 → Lochkreis r 6,05; Vorderwand T4-4 jetzt mit Langloch)
- [x] STS3032: Stecker 3 mm, Kabel 150 mm (Greifer braucht Verlängerung)
- [ ] Kamera: Objektiv (Durchmesser, Länge, Blickwinkel) und Kabelabgang messen
- [ ] Passungstest: Lagersitze 6806/6804 auswerten (Welle, Stift, M3 und Gewindeeinsätze erledigt)
- [ ] Kamera: Platinenmaß, Lochabstand und Gewicht nachmessen
- [ ] Drehteller: beim Einbau prüfen, dass die Schraubenköpfe zwischen den Platten nicht streifen
- [ ] STS3032 und STS3215 gemeinsam an einem Bus testen
- [ ] Schultergehäuse: Spiel am Steckfalz nach dem ersten Druck prüfen

## V3.9: Montierbarkeit (25.12.2026)

Für die 3D-Anleitung wurden zum ersten Mal alle Schrauben, Einbauwege und Dreherwege geprüft.

| Teil | Fehler | Änderung |
|---|---|---|
| T1-4/T1-5 Servohalter | Köpfe der Bodenschrauben lagen im Servo | Halterschienen T1-7/T1-8 (M3×8 Senkkopf in vorhandene Einsätze), Halter wird aufgeschoben, gespannt mit 2× M3×10 Gewindestift je Halter |
| T3-3 | Bund Ø 33 hinter dem Lagersitz, 3 von 4 Hornschrauben verdeckt | geteilt: T3-3a Drehzapfen (von vorne durch das 6806), T3-3b Vorderteil (4× M3×8 ISO 7380 radial) |
| T3-1/T3-2 | Wellen-Sackloch 1,9 mm zu flach | Tiefe für Welle 80 korrigiert |
| T6-3/T6-4 | Stirnwand griff hinter die Wangen | zwischen den Wangen offen; vorderste Haubenschraube (X 168) hat kein Material dahinter und bleibt leer |
| Ellbogenservos | M2×4 zu kurz, Köpfe an der Riemenscheibe | M2×6, zwei je Servo mit Senkkopf |

Interaktive Anleitung: `docs/3d-anleitung/` (über einen lokalen Webserver öffnen).

## V3.9b: Elektronik (25.12.2026)

- **Mini560 Pro ist größer als angenommen** (Händlerangaben 29–33 × 18 × 5,4 mm statt 22,3 × 17): Platzhalter korrigiert. Er passt flach ins Unterarm-Vorderteil, muss aber von hinten hinein, bevor T3-3b auf den Zapfen kommt.
- **T0-5 Treiberplatte neu:** Der Waveshare Bus Servo Adapter (A) ist 42 × 33 mm groß, die Abstandshalter in T0-2 stehen 48 × 28. Die Platte hat Langlöcher für M2 (35–39 × 28 mm). Lochabstand noch am Original messen.
- **Sicherung 3 A träge** in der Plusleitung, weil ein 5264-Kontakt höchstens 3 A verträgt.
- Verteiler: drei Lötbahnen mit kurzen Kabeln und Stiftleisten statt Stecker auf der Platine; Greiferkabel 12 cm, die Verlängerung entfällt.
- `tools/servo_einrichten.py`: IDs vergeben, Mitte anfahren, Status, Kraftgrenze. Nur mit simuliertem Bus getestet, noch nicht an echten Servos.
- Interaktive Anleitung: `docs/elektronik-anleitung/` (über einen lokalen Webserver öffnen).

## Software 0.1 (25.12.2026)

- Paket `brettbot` in `src/`: Servobus, Kinematik (gegen die CAD-Frames geprüft, Abweichung 0), überwachte Bahnen, Kalibrierung, Greifen, Kamera, Zugerkennung, Schach.
- **Schulter 1:3:** Der Servo nutzt fast eine volle Umdrehung. Seine Mitte (2048) liegt deshalb bei 60° statt 90°, sonst liefe er über die Grenze 0/4095.
- **Kalibrierung in drei Stufen:** Drehrichtungen, L-Haltung, Antasten von fünf Feldern mit Ausgleichsrechnung (sieben Größen).
- **Keine ArUco-Marker mehr nötig:** Das leere Schachbrett dient als Eichmuster.
- **Zugerkennung** vergleicht die Bildänderung mit jedem erlaubten Zug, einschließlich der schrägen Sicht auf hohe Figuren. Die Bilder werden vorher ausgerichtet, weil der Arm die Kamerahaltung nur auf etwa 1 mm trifft.
- Grundstellung, Kippstellung und alle zehn Eichstellungen am CAD mit Figuren auf dem Brett kollisionsfrei.
- **Offen:** nichts davon lief bisher am echten Arm. Handerkennung und zweites Spiel fehlen noch.
- Interaktive Anleitung: `docs/software-anleitung/`.

## Software 0.2 für V4 (26.12.2026)

- **Acht Servos statt neun:** Ellbogen nur noch Servo 4, Unterarm drehen 5, Nicken 6, Rollen 7, Greifer 8. Reihenfolge am Kabel: 1, 3, 2, 4, 5, 6, 7, 8.
- **Zahnräder statt Riemen:** Schulter 3:1, Ellbogen 2:1. An der Schulter kehrt das Zahnrad die Drehrichtung um, am Ellbogen rollt das Ritzel ab und sie bleibt gleich. Die Drehrichtungen werden weiter am Arm gemessen und mit dem CAD verglichen.
- **Servomitten:** Schulter 60°, Ellbogen −84°, alle anderen 0°. Damit bleibt jeder Servo im ganzen Gelenkbereich zwischen 0 und 4095.
- **Schulterabgleich:** `brettbot schulter` verschiebt die Nullpunkte von Servo 2 und 3 gegeneinander, bis beide gleich viel tragen.
- **Zahnspiel:** Greifen und Absetzen immer von oben, der Durchhang wird schon 12 mm darüber ausgeglichen.
- **Kamerahaltung neu:** Mit senkrechter Hand käme die Kamera nicht hoch genug (Nicken höchstens −92°). Die Hand kippt dort 14° nach vorne, dann ist das ganze Brett im Bild.
- **Kamera und hohe Figuren:** Das Objektiv endete zuerst nur 54 mm über dem Greifpunkt und wäre an einen König auf dem Feld dahinter gestoßen. Der Kamerahalter T4-9 sitzt deshalb jetzt 24 mm weiter hinten, das Objektiv endet 78 mm über dem Greifpunkt.
- **Greifhöhe aus der Figurhöhe:** Über dem Greifpunkt sind bis zum Führungsgehäuse nur 21,1 mm Platz. Das Programm greift deshalb 18 mm unter der Spitze (`kopf_mm`), beim König also auf 77 mm. Die Reisehöhe steigt auf 184 mm über dem Brett, so bleiben 12 mm Luft, auch König über König.
- **Hintere Ecken:** Liegt das Brett etwas zu weit weg, kommt der Arm über a1 und h1 nicht ganz so hoch. Er fährt dann nur dort auf den letzten 15 mm tiefer, wo keine andere Figur stehen kann.
- **Offene Annahme:** Ob die Finger so weit oben genug Halt haben, muss ein Versuch mit den echten Figuren zeigen. Am König liegt im vereinfachten Modell nur ein Bund von wenigen Millimetern an.
- **Rückfrage vor dem Einschalten:** Eine Umdrehung der Schulterservos sind nur 120° am Gelenk. Ob der Arm wirklich so steht wie gelesen, muss der Mensch bestätigen.
- **Kraft:** höchstens 40 % (rund 12 von 30 kg·cm). Die größte ruhende Last liegt bei etwa 21 %.
- **Parkhaltung:** Schulter 100°, Ellbogen −155°, Nicken −10°. Das Schultermoment ist dort fast 0.
- **Alte Werte:** Einstellungen und Kalibrierung von V3 werden erkannt und beiseitegelegt, weil Höhen und IDs nicht mehr stimmen.
- Haltungen und Zwischenstellungen am CAD mit Brett und Figuren geprüft, zuletzt 225 mit der eigenen Figur im Greifer und lauter Königen daneben: keine Berührung.
- **Offen:** Nichts davon lief bisher am echten Arm.
