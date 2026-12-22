"""Fehlerklassen des Robot-Service (eigene Datei, damit Hilfsmodule sie ohne Zirkelimport nutzen)."""


class CommandError(Exception):
    """Befehl abgelehnt oder fehlgeschlagen; der Text geht an die App."""
