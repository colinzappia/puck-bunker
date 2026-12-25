"""Experimental white-jersey OCR for narrow leading digits in 720p broadcasts."""

import math
import cv2 as c
import numpy as np


def patches(f):
    mask = c.inRange(f, (0, 0, 0), (95, 80, 100))
    contours, _ = c.findContours(mask, c.RETR_LIST, c.CHAIN_APPROX_SIMPLE)
    digits = []
    for q in contours:
        x, y, w, h = c.boundingRect(q)
        if h < 8 or w < 2 or h > 70 or w > 70 or y < 95 or y > 610 or w / h > 1.35:
            continue
        (x, y), (a, b), ang = c.minAreaRect(q)
        if min(a, b) < 1 or max(a, b) < 9:
            continue
        if a > b:
            a, b = b, a
            ang -= 90
        if ang > 50:
            ang -= 90
        if abs(ang) > 47 or a / b > 0.87:
            continue
        if c.contourArea(q) / (a * b) < 0.23:
            continue
        digits.append((x, y, a, b, ang))
    for x, y, a, b, ang in digits:
        if a / b > 0.54:
            continue
        for X, Y, A, B, Ang in digits:
            if (
                X <= x
                or X - x > b
                or abs(Y - y) > b * 0.85
                or not 0.63 < B / b < 1.5
                or A / B < 0.3
            ):
                continue
            theta = math.degrees(math.atan2(Y - y, X - x))
            if abs(theta) > 45 or abs(theta - ang) > 30:
                continue
            H = (b + B) * 0.5
            if not 0.28 < math.hypot(X - x, Y - y) / H < 0.95:
                continue
            cx = (x + X) / 2
            cy = (y + Y) / 2
            mat = c.getRotationMatrix2D((cx, cy), theta, 18 / H)
            mat[:, 2] += [20 - cx, 20 - cy]
            p = c.warpAffine(f, mat, (40, 50))
            gray = c.cvtColor(p, c.COLOR_BGR2GRAY)
            if np.mean(gray[10:30] > 108) < 0.29:
                continue
            if np.mean(gray[13:27, 12:29] < 83) < 0.26:
                continue
            if np.mean(gray[32:42, 10:30] < 105) < 0.3:
                continue
            yield (cx, cy, H, theta), p


def locate(frame, reader, number):
    """Return one vote per digit pair across four crop margins."""
    for (x, y, _, _), patch in patches(frame):
        gray = c.cvtColor(patch, c.COLOR_BGR2GRAY)
        if np.mean(gray[10:30, 9:31] > 115) < 0.31:
            continue
        tiles = [
            c.resize(
                patch[top:bottom, left : 40 - left],
                (56, 48),
                interpolation=c.INTER_CUBIC,
            )
            for left, top, bottom in [(5, 9, 31), (7, 8, 31), (4, 6, 32), (8, 10, 30)]
        ]
        tensor = np.array(tiles).transpose(0, 3, 1, 2).astype("float32") / 127.5 - 1
        best = 0
        for sequence in reader.net.run(None, {reader.input: tensor})[0]:
            word, previous, confidence = "", 0, 1.0
            for row in sequence:
                k = int(row.argmax())
                if k and k != previous:
                    word += reader.chars[k]
                    confidence = min(confidence, float(row[k]))
                previous = k
            if word == number:
                best = max(best, round(confidence, 2))
        if best >= 0.65:
            yield [round(x, 2), round(y, 2), best]
