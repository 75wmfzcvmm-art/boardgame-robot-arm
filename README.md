# Arm-Fernsteuerung (App)

App für Handy und Laptop zum [Brettspiel-Roboterarm](https://github.com/75wmfzcvmm-art/boardgame-robot-arm): Sie zeigt das Bild der Handkamera und steuert den Arm. Die App ist eine Web-App (PWA) ohne Build-Schritt und lässt sich auf den Home-Bildschirm legen.

**App öffnen:** https://75wmfzcvmm-art.github.io/boardgame-robot-arm/

Diese Dateien liegen im Branch `gh-pages` des Robot-Repos (eigene Historie). Lokal als Ordner neben dem Robot-Repo:

```bash
git clone -b gh-pages https://github.com/75wmfzcvmm-art/boardgame-robot-arm ../robot-arm-remote
```

```
Roboter ──USB──▶ Laptop (python -m remote.server) ◀──WebSocket──▶ diese App
```

## Was sie kann

- **Kamerabild** live (10 fps), Foto in voller Auflösung teilen oder speichern, Fadenkreuz, Vollbild
- **Stopp** immer sichtbar, von jedem Gerät; am Laptop auch mit Esc
- **Steuern:** Drehmoment ein/aus (mit Rückfrage), Parken, Scanpose, Tempo, Tippen in X/Y relativ zum Kamerabild, Z, Drehen; Greifer
- **Schach:** Zug auf dem Brett antippen (nur erlaubte Züge, Umwandlung wählbar), über ein Feld fahren, neue Partie, Partien aus `games/` nachspielen (schrittweise oder am Stück)
- **Gegen den Roboter spielen:** Farbe und Stärke wählen. Der Arm scannt das Brett mit der Handkamera, erkennt Ihren Zug (mit Sicherheit und Alternativen), Sie bestätigen, er antwortet. Kamerablick als entzerrte Draufsicht
- **Status:** Greifpunkt, Gelenkwinkel, Versorgung 12 V / 5 V mit Strom gegen Netzteilgrenze, Servo-Temperatur, -Spannung, -Strom, -Last und Fehlerbits, letzte Greifkontrolle, Protokoll
- **Simulation:** „Mensch zieht“ und „Fehlgriff“ zum Ausprobieren ohne Arm
- **Sicherheit:** Nur ein Gerät steuert, die anderen schauen zu. Ohne Lebenszeichen der App hält der Arm nach 2,5 s an. Ein unterbrochener Zug muss erst geklärt werden.
- hell und dunkel, Handy hoch und quer, Laptop zweispaltig

## Züge live mit dem Handy erkennen (ohne Arm, ohne Laptop)

`live.html` öffnen, Kamera erlauben, die vier Punkte auf die Brettecken ziehen, „Los geht’s“. Das Handy fest über das Brett halten (Stativ oder Bücherstapel). Jeder Zug wird erkannt, sobald die Hand wieder weg ist. Alles läuft auf dem Handy, es wird nichts gesendet. Braucht HTTPS (GitHub Pages).

**Am Mac mit der iPhone-Kamera**, wenn der Browser das iPhone nicht anbietet, OpenCV es aber als Kamera 0 sieht:

Am einfachsten: im Finder doppelt auf `Schach-Kamera.command` klicken. Oder im Terminal:

```bash
python mac_kamera.py --camera 0     # braucht opencv-python-headless; oeffnet den Browser
```

Mit „Eigene Stellung“ startet die Partie aus jeder Stellung (Figuren antippen oder FEN einfügen). Der Schalter „Live-Analyse“ zeigt während der Partie Bewertungsbalken, Urteil zum letzten Zug und den besten Zug als Pfeil (auf dem Brett und im Kamerabild). „3 beste Züge“ zeigt drei Pfeile in Grün, Blau und Orange mit Bewertung. „Analysieren“ bewertet die Partie mit Stockfish auf dem Gerät (Regeln wie in Zugzy): Genauigkeit, Verlauf, Fehler, bester Zug, „Nochmal“. „Partie speichern“ liefert eine PGN-Datei, „Auf chess.com öffnen“ kopiert sie und öffnet dort die Analyse zum Einfügen (chess.com hat keine Schnittstelle zum Hochladen). „Trainingsmaterial speichern“ legt je Zug das Bild davor und danach in eine JSON-Datei.

`engine/` enthält unverändert [Stockfish.js](https://github.com/nmrugg/stockfish.js) (GPL-3.0, `engine/COPYING.txt`) und die Eröffnungsliste von Lichess (CC0).

Test: `FRAMES=<Bilder aus der Simulation> node tests/live.cjs`. Schachregeln: [chess.js](https://github.com/jhlywa/chess.js) (BSD-2-Clause).

## Verbinden

1. Am Laptop im Robot-Repo starten (Simulation: `--sim`):
   ```bash
   cd src && python -m remote.server --port COM3 --camera 0
   ```
2. **Im selben WLAN:** Den QR-Code im Terminal mit dem Handy scannen. Die App kommt dann direkt vom Laptop (`http://<laptop>:8765/`), und das Token ist schon eingetragen.
3. **Über GitHub Pages / unterwegs:** Die Seite läuft über HTTPS und braucht deshalb `wss://`. Am einfachsten mit Tailscale:
   ```bash
   tailscale serve --bg 8765
   ```
   Danach den Server mit `--public-url https://<laptop>.<tailnet>.ts.net` starten und den Link aus dem Terminal öffnen.

Details, Sicherheit und alle Befehle stehen in [`docs/Fernsteuerung.md`](https://github.com/75wmfzcvmm-art/boardgame-robot-arm/blob/feature/fernsteuerung/docs/Fernsteuerung.md) im Robot-Repo. Das Protokoll ist in [PROTOCOL.md](PROTOCOL.md) beschrieben.

## Entwickeln

Die App braucht keinen Build-Schritt. Am einfachsten lässt man sie vom Server ausliefern:

```bash
cd ../boardgame-robot-arm/src && python -m remote.server --sim --app-dir ../../robot-arm-remote
```

Ende-zu-Ende-Test (Playwright, iPhone und Laptop, Simulation):

```bash
python -m remote.server --sim --token e2e-test-token-1 --app-dir ../../robot-arm-remote --time-scale 8
```

```bash
node tests/e2e.cjs
```

| Datei | Inhalt |
| --- | --- |
| `index.html` | Oberfläche (Apple-HIG-Stil: gruppierte Listen, Tab-Leiste, Segmente) |
| `css/app.css` | Systemfarben hell/dunkel, Layout Handy/Laptop |
| `js/conn.js` | WebSocket, Lebenszeichen, Wiederverbinden, Befehle als Promise |
| `js/board.js` | Schachbrett |
| `js/app.js` | Zustand anzeigen, Befehle, Kopplung, Tastatur |
| `sw.js` | Offline-Hülle (Netz zuerst, Verbindungen zum Laptop nie aus dem Cache) |

Lizenz: MIT
