"""Startet mac_kamera.py mit einer nachgestellten Kamera: sie zeigt das Bild, dessen Name in
$FRAMES/current.txt steht (nur fuer tests/mac.cjs)."""
import os
import runpy
import sys
import time
from pathlib import Path

import cv2
import numpy as np

frames = Path(os.environ["FRAMES"])
rng = np.random.default_rng(1)
cache = {}


class FakeCapture:
    def __init__(self, *a):
        pass

    def isOpened(self):
        return True

    def set(self, *a):
        return True

    def read(self):
        time.sleep(0.05)
        name = (frames / "current.txt").read_text().strip() or "p0"
        if name == "weg":
            return False, None
        if name not in cache:
            cache[name] = cv2.imread(str(frames / f"{name}.jpg"))
        noise = rng.integers(0, 4, cache[name].shape, dtype=np.uint8)
        return True, cv2.add(cache[name], noise)

    def release(self):
        pass


cv2.VideoCapture = FakeCapture
script = str(Path(__file__).resolve().parent.parent / "mac_kamera.py")
sys.argv = [script, *sys.argv[1:]]
runpy.run_path(script, run_name="__main__")
