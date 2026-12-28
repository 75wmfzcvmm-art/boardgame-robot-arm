#!/bin/bash
# Doppelklick im Finder: zeigt die Handykamera am Mac und oeffnet die Live-Erkennung im Browser.
# Beenden: dieses Fenster anklicken, Ctrl+C.
cd "$(dirname "$0")" || exit 1
PY="$HOME/roboterarm/.venv/bin/python"
[ -x "$PY" ] || PY=python3
"$PY" mac_kamera.py "$@" || read -r -p "Zum Schliessen Enter druecken."
