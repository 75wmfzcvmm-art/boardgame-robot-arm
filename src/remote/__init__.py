"""Fernsteuerung: Robot-Service (Laptop) + WebSocket-Server fuer die Handy-App.

    Roboter (Servos am Bus-Adapter, UVC-Kamera)  --USB-->  Laptop: remote.server
    remote.server  --WebSocket (WLAN oder Tailscale)-->  App auf Handy/Laptop-Browser

Siehe docs/Fernsteuerung.md.
"""

PROTOCOL = 1
VERSION = "0.1.0"
