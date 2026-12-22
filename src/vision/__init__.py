"""Bildauswertung der Handkamera: Brett ueber ArUco-Marker finden, Draufsicht, Zug erkennen.

``layout``     Lage der Marker (eine Quelle fuer Druckvorlage, Simulation und Erkennung)
``board``      Marker finden, Homographie Bild -> Brett, Draufsicht, Feldaenderungen (OpenCV)
``moves``      aus Feldaenderungen den wahrscheinlichsten erlaubten Zug bestimmen (ohne OpenCV)
``calibrate``  Kamera mit ChArUco-Tafel kalibrieren (Weitwinkel: Verzeichnung entfernen)
``markers``    Druckvorlagen erzeugen (Brettmarker, ChArUco-Tafel)
"""
