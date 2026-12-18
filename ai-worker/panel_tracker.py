"""Conservative CPU fallback for isolated bright number panels in close shots."""
import csv
import io
import math
import os
import subprocess

import cv2
import numpy as np


def read_number(patch):
    """Recognize exactly one complete word. Do not combine partial detections."""
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    original = gray
    gray = cv2.resize(gray, (round(gray.shape[1]*160/gray.shape[0]), 160),
                      interpolation=cv2.INTER_CUBIC)
    ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    ink = cv2.copyMakeBorder(ink, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
    number = recognize(ink, "7")
    if number and number == recognize(original, "8"):
        return number
    return None


def recognize(image, mode):
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", mode,
         "-c", "tessedit_char_whitelist=0123456789", "tsv"],
        input=cv2.imencode(".png", image)[1].tobytes(), capture_output=True,
        timeout=10, check=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    records = csv.DictReader(io.StringIO(result.stdout.decode()), delimiter="\t")
    words = [r for r in records if r["level"] == "5" and r["text"].strip()]
    if len(words) == 1 and float(words[0]["conf"]) >= 75:
        return words[0]["text"]
    return None


def panels(frame):
    """Bound OCR work and ignore clipped regions, flat white backgrounds and noise."""
    mask = cv2.inRange(cv2.cvtColor(frame, cv2.COLOR_BGR2HSV), (0, 0, 155), (179, 62, 255))
    h, w = mask.shape
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:24]:
        x, y, width, height = cv2.boundingRect(contour)
        if min(width, height) < 36 or not .55 <= width/height <= 2:
            continue
        if x == 0 or y == 0 or x+width >= w or y+height >= h:
            continue
        if cv2.contourArea(contour) < .75*width*height:
            continue
        margin = max(2, round(.06*min(width, height)))
        region = mask[y+margin:y+height-margin, x+margin:x+width-margin]
        if .04 <= np.mean(region == 0) <= .45:
            yield (x, y, width, height), frame[y+margin:y+height-margin, x+margin:x+width-margin]


def adjacent(a, b):
    x, y, w, h = a
    u, v, s, t = b
    return (.7 < w/s < 1.4 and .7 < h/t < 1.4
            and math.hypot(x+w/2-u-s/2, y+h/2-v-t/2) < .6*min(h,t))


class PanelTracker:
    """Only join consecutive, independently read panels with a unique spatial match."""
    def __init__(self, number):
        self.number = str(number)
        self.previous = {}
        self.sequence = 0

    def sample(self, frame):
        boxes = [box for box, patch in panels(frame) if read_number(patch) == self.number]
        # A second possible target prevents continuity across the ambiguous frame.
        current = {}
        for box in boxes:
            if len(boxes) == len(self.previous) == 1 and adjacent(box, next(iter(self.previous.values()))):
                key = next(iter(self.previous))
            else:
                self.sequence += 1
                key = self.sequence
            current[key] = box
        self.previous = current if len(current) == 1 else {}
        return current
