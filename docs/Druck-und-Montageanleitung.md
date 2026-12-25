# Brettspiel-Roboter V3.6 – Druck- und Montageanleitung

> **Stand V3.9:** Für den Zusammenbau gilt die 3D-Anleitung in `docs/3d-anleitung/`. Schrauben und Reihenfolge weiter unten sind teilweise überholt.

Stand 4.12.2026 · Tobias Bohn. Lebende Fassung: [Claude-Doc](https://claude.ai/artifact/N11q7Jenntky4RBRVmCYn6)

## Überblick

Du druckst zuerst eine kleine Passungsplatte, dann den Roboter von unten nach oben. Die Teile, die am STS3032 hängen (Unterarm vorne, Hand, Greifer, Kamerahalter), kommen zuletzt: Die Servomaße sind seit V3.8c vollständig gemessen; Greifer und Lagerzinke kannst du jetzt drucken, Handkörper, Rollflansch und Unterarm vorne warten noch auf den Lagertest (6804 bzw. 6806). Alle Teile passen auf den Centauri Carbon (256 × 256 × 256 mm), das größte ist der Ellbogenkopf mit 212 mm.

**Druckereinstellungen (Centauri Carbon, Düse 0,4)**

| Teilegruppe | Material | Wände | Füllung | Hinweis |
| --- | --- | --- | --- | --- |
| Tragende Teile (Basis, Schulter, Nabe, Köpfe, Unterarm, Hand, Greifer) | PETG | 4 | 40 % Gyroid | Schicht 0,2 mm |
| Oberarm-Trägerschalen T6-1/2 | PETG | 6 | 40 % | tragen den Oberarm |
| Hauben, Deckel, Abdeckungen | PETG | 3 | 15 % | |
| Ritzel T4-6, Zahnstangen T4-7 | PETG | – | 100 % | Schicht 0,12 mm für die Zähne |
| Finger T4-8, Manschette T0-3 | TPU 95A | 3 | 15 % | langsam, ca. 25 mm/s |

Für alle PETG-Teile: Elephant-Foot-Kompensation 0,15 mm, Brücken mit 100 % Lüfter. Auf der glatten PEI-Platte Klebestift als Trennmittel.

## Was du wann druckst

Insgesamt ca. 880 g Filament und grob 75 Stunden, aus dem Volumen geschätzt (ca. 15 g/h PETG, 6 g/h TPU). Die genaue Zeit zeigt der Slicer.

| Phase | Teil | Lage auf dem Bett | Stützen | ca. g | ca. h |
| --- | --- | --- | --- | --- | --- |
| 0 | T0-0 Passungstest | flach, Schrift oben | keine | 27 | 2 |
| 1 Basis | T0-1 Basis-Gehäuse | Deckfläche unten (kopfüber) | keine | 82 | 5,5 |
| 1 | T0-2 Bodendeckel | Unterseite | keine | 42 | 3 |
| 1 | T0-4 Brettanschlag, 1× normal + 1× gespiegelt | flach | keine | 25 | 2 |
| 1 | T0-3 Manschette (TPU) | Lippe unten | keine | 26 | 4,5 |
| 2 Schulter | T1-1 Grundplatte | Oberseite, Nabe oben | keine | 57 | 4 |
| 2 | T1-2 / T1-3 Wangen (14,5 mm) | Außenfläche | keine | 69 | 4,5 |
| 2 | T1-4 / T1-5 Servohalter + T1-6 GT2-Scheibe 4× | Hornseite / äußere Bordscheibe | keine | 32 | 3 |
| 2 | T5-1 / T5-2 Schultergehäuse rechts / links | Seitenwand (Außenfläche) | keine | 130 | 9 |
| 3 Oberarm | T2-1 Oberarm-Nabe | Zahnkranzseite | nur unter dem freien Ende der Aufnahme | 102 | 7 |
| 3 | T2-2 / T2-3 Ellbogenköpfe | Oberseite | nur unter dem Halsübergang | 84 | 6 |
| 3 | T6-1 / T6-2 Trägerschalen | Außenseite | keine | 63 | 4,5 |
| 3 | T2-4 / T2-5 Riemenabdeckungen | Außenfläche | keine | 32 | 2,5 |
| 4 Unterarm | T3-1 / T3-2 Unterarm-Wangen | Wangen-Außenfläche | unter der Gehäusehälfte | 107 | 7,5 |
| 4 | T6-3 / T6-4 Unterarmhauben | Vorderkante | keine | 44 | 3 |
| 5 Hand (erst nach Messung Horn-Lochbild und Kabelaustritt) | T3-3 Unterarm vorne | Hornzapfen unten, 8-mm-Brim | keine | 32 | 2,5 |
| 5 | T4-1 Handkörper | Oberseite | unter dem Lagerring | 13 | 1 |
| 5 | T4-2, T4-3, T4-4, T4-5, T4-9 | Innenfläche / Rückseite / Seite / Flanschseite / Fußplatte | keine | 20 | 2 |
| 5 | T4-6 Ritzel + T4-7 Zahnstange 2× | Flanschseite / Rückenfläche | keine | 7 | 1 |
| 5 | T4-8 Finger 2× (TPU) | flach | keine | 3 | 1 |

T4-9 erst drucken, wenn Platinenmaß und Lochabstand der Kamera nachgemessen sind.

## Vorbereitung

**Passungstest T0-0 / Stufentest T0-0b**

| Bohrung | Gezeichnet | Soll | Ergebnis |
| --- | --- | --- | --- |
| 6806 | 42,20 mm | Lager mit festem Daumendruck oder im Schraubstock einpressbar | offen, Lager noch nicht da |
| 6804 | 32,20 mm | wie oben | offen, Lager noch nicht da |
| W | **8,30 mm** | Welle 8 h6 schiebt sich von Hand hinein, kein Spiel | 11.12.: 8,25 zu eng, 8,30 passt |
| S | **8,25 mm** | Stift 8 × 16 nur im Schraubstock einpressbar | 11.12.: 8,15 zu eng, knapp unter W festgelegt |
| − / o / + | 3,8 / 4,0 / 4,2 mm | Gewindeeinsatz sitzt gerade | 4.12.: alle passen, festgelegt 4,0 mm |
| M3 | **3,70 mm** | Schraube geht ohne Druck durch | 11.12.: 3,4 zu eng, 3,5–4,1 passen, 3,7 am besten |

**Drehteller**: Lochbild gemessen 11.12.: innen 77,35 mm, Löcher Ø 4 → **81,35 mm Mitte zu Mitte** (vorher 83 angenommen), obere und untere Platte gleich. Gesamthöhe 8,9 mm (gemessen 12.12.).

**Drehteller montieren (V3.7c)**
1. Untere Platte **um 45° gedreht** auf das Deck von T0-1 legen (ihre Ecklöcher zeigen nach vorne, hinten, links und rechts) und mit 3× M3×6 Flachkopf (ISO 7380) von oben in die Einsätze schrauben. Das vierte Loch über dem Servo-Treiber bleibt frei. Die obere Platte dafür so drehen, dass sie die Löcher nicht verdeckt.
2. Grundplatte T1-1 auf die obere Platte setzen und mit 4× M3×16 auf das Basis-Horn schrauben.
3. Bodendeckel abnehmen, Arm auf J1 = 0 drehen (Grundplatte gerade zur Basis). Dann liegen die Löcher der oberen Platte genau über den vier Rohren im Basis-Gehäuse.
4. Je eine M3×6 Flachkopf auf einen langen 2-mm-Inbus stecken, von unten durch das Rohr führen und in die Einsätze der Grundplatte schrauben.

Flachköpfe deshalb, weil die Köpfe der unteren und der oberen Schrauben zwischen den beiden Platten aneinander vorbeilaufen (je 1,65 mm hoch). Prüf beim Einbau einmal von Hand, dass sich der Drehteller ganz herum drehen lässt, ohne dass Köpfe streifen.

**Gewindeeinsätze M3** (57 Stück, Lötkolben ca. 230 °C): T0-1 6, T0-2 4, T1-1 8, T1-2/T1-3 je 4, T2-1 6, T2-2/T2-3 je 6, T3-2 4, T4-1 4, T4-5 2, T6-2 6.

**Servos**: IDs 1 Basis, 2/3 Schulter, 4/5 Ellbogen, 6 Unterarm-Drehen, 7 Nicken, 8 Rollen, 9 Greifer. Vor dem Aufsetzen von Horn oder Scheibe auf Mittelstellung 2048 fahren. STS3032 und STS3215 vorher gemeinsam an einem Bus testen. STS3215 an 12 V, STS3032 an 5 V vom Mini560, nie direkt an 12 V.

**Kabel**: Längen K1–K7 siehe [Einkaufsliste](Einkaufsliste_Elektrik.csv) und `cad/README.md`. Pigtails auf 4 cm kürzen, an Silikonlitze löten, Schrumpfschlauch, keine Lötstelle in eine Gelenkschlaufe.

**Kamera**: Fokus auf ca. 30 cm stellen und sichern. Mitgeliefertes Kabel 10 cm hinter dem Stecker abschneiden und an ein 3-m-USB-2.0-Kabel löten (Adern vorher mit dem Multimeter zuordnen).

## Montage

1. **Basis**: Basisservo unter das Deck (4× M2×6 DIN 965). Drehteller-Unterteil aufs Deck. Schalter, DC-Buchse, Elko einbauen. Treiber auf den Bodendeckel (4× M3×6), K1 stecken, USB durch den Durchlass bei 195°. Bodendeckel 3× M3×8 ISO 10642.
2. **Schulter**: Wangen an die Grundplatte, 608 einpressen. Grundplatte auf Drehteller und Horn (4× M3×16), K2 vorher durch den Schlitz. Servohalter montieren, Schulterservos mit GT2-Scheiben. Nabe mit Welle 8 × 80 und Passscheibe 8 × 14 × 0,5. Riemen 350 spannen, K3/K4 stecken. Manschette aufsetzen. Schultergehäuse: rechte Hälfte seitlich aufschieben und mit 2× M3×8 Senkkopf (ISO 10642) in die Einsätze der rechten Wange schrauben, dann die linke Hälfte so aufschieben, dass ihr Falz in die rechte greift, ebenfalls 2× M3×8 Senkkopf. Basis mit 3 Holzschrauben 4 × 20 festschrauben.
3. **Oberarm und Ellbogen**: Servo A links, Servo B rechts (je 4× M2), 40er-Scheiben, 608 einpressen. K4/K5 einlegen, Hälften verschrauben (vorne 2× M3×25, hinten 2× M3×16). Trägerschalen verkleben und anschrauben.
4. **Unterarm**: Drehservo und 6806 in eine Hälfte, T3-3 aufs Horn, zweite Hälfte. Welle 8 × 80, Riemen 200/320, Quersteg 2× M3×45 (Kopf in der linken Wange), Rohrwand 2× M3×16. Riemenabdeckungen, K6/K7, Mini560 und Verteiler, Hauben.
5. **Handgelenk und Greifer**: Stift 8 × 16 einpressen, Nickservo, Handkörper aufs Horn, 608 in die Zinke, Zinke 2× M3×12. Rollservo, 6804, Rollflansch (2× M2×6). Greifer in dieser Reihenfolge: Servo in die Basis, Führungsgehäuse auf die Laschen, alle vier Laschenschrauben (4× ST2,2×9,5) von vorne durch Langloch und Kerbe der Vorderwand. Dann das Horn seitlich ins Gehäuse schieben, auf die Verzahnung drücken und die Mittelschraube durch das mittlere Loch anziehen. Danach das Ritzel seitlich einschieben (2× M2×8 durch die Löcher der Vorderwand), dann die Zahnstangen, die TPU-Finger und 2× M3×10 an den Flansch. Bei Nick- und Rollservo die vier Laschenschrauben vor dem Aufsetzen des Horns anziehen (zwei liegen unter dem Horn). Servokabel vorher einstecken: Nicken durch den Kanal an der Unterseite ins Rohr, Rollen nach unten und zur Lagerzinkenseite heraus.
6. **Kamera**: Platine 4× M2×12 mit Mutter an T4-9, Halter 2× M3×8 aufs Handdach, USB-Kabel am Bus entlang bis in die Basis.
7. **Brett**: Feldkante 120 mm vor der Basisachse, mittig. Anschläge an die beiden Ecken auf der Roboterseite, je 3 Holzschrauben 4 × 16.

## Inbetriebnahme

1. Ohne Riemen jeden Servo einzeln fahren, Richtung und Nullage prüfen.
2. Schulter und Ellbogen immer mit Sync Write. Ellbogen: Servo B dreht umgekehrt, Gelenkwinkel = Servowinkel / 1,5.
3. Software-Grenzen: Unterarm ±90°, Ellbogen höchstens 156° gefaltet, Seitgriff erst ab Reihe 5.
4. Greifer: Load-Wert leer und mit Figur vergleichen, daraus die Greiferkennung.
5. Seitgriff: Last und Temperatur von Servo 7 beobachten (bei 5 V knapp über Nennmoment, kurz halten ist ok).
6. Kamera: Scanpose ca. 32 cm über dem Brett, Brettecken mit dem Greifer antippen und kalibrieren.
