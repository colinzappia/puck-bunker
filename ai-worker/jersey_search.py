"""Experimental second look for dark, narrow leading digits on white 720p jerseys."""

from collections import defaultdict
from itertools import groupby
import cv2
import numpy as np

from localized import patches


def dark_on_light(patch):
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    center = gray[12:28, 12:27].mean()
    sides = min(gray[8:32, 6:10].mean(), gray[8:32, 30:34].mean())
    return bool(sides - center > 12)


def read_patch(patch, reader):
    tiles = [
        cv2.resize(patch[y:b, x : 40 - x], (56, 48), interpolation=cv2.INTER_CUBIC)
        for x, y, b in [(5, 9, 31), (7, 8, 31), (4, 6, 32), (8, 10, 30)]
    ]
    tensor = np.array(tiles).transpose(0, 3, 1, 2).astype("float32") / 127.5 - 1
    scores = {}
    for sequence in reader.net.run(None, {reader.input: tensor})[0]:
        word, previous, confidence = "", 0, 1.0
        for row in sequence:
            k = int(row.argmax())
            if k and k != previous:
                word += reader.chars[k]
                confidence = min(confidence, float(row[k]))
            previous = k
        if word.isascii() and word.isdigit() and len(word) == 2 and confidence >= 0.65:
            scores[word] = max(scores.get(word, 0), round(confidence, 2))
    return scores


def search(video, reader, *, jpeg=False):
    cv2.setNumThreads(2)
    cap = cv2.VideoCapture(str(video))
    hits = []
    try:
        total = int(cap.get(7))
        if (cap.get(3), cap.get(4), cap.get(5)) != (1280, 720, 30) or total <= 0:
            raise ValueError("Requires indexed 720p30 source")
        for f in range(total):
            if not cap.grab():
                raise ValueError("Truncated video")
            if f % 10:
                continue
            ok, image = cap.retrieve()
            if not ok:
                raise ValueError("Undecodable frame")
            if jpeg:
                # A second contour proposal pass changes edge quantization.
                # It never supplies a second temporal vote for the same frame.
                ok, encoded = cv2.imencode(
                    ".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90]
                )
                if not ok:
                    raise ValueError("JPEG encoding failed")
                image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
            for (x, y, _, _), patch in patches(image):
                if dark_on_light(patch):
                    scores = read_patch(patch, reader)
                    if scores:
                        hits.append([f, x, y, scores])
            if f % 6000 == 0:
                print(f, len(hits), flush=True)
    finally:
        cap.release()
    return hits


def regions(hits, number, total, step=10, radius=180):
    seeds = {f for f, x, y, scores in hits if scores.get(number, 0) >= 0.65}
    strong = {f for f, x, y, scores in hits if scores.get(number, 0) >= 0.90}
    frames = sorted(
        {
            n
            for f in seeds
            for n in range(max(0, f - radius), min(total, f + radius + 1), step)
        }
    )
    for _, run in groupby(enumerate(frames), lambda pair: pair[1] - step * pair[0]):
        sequence = [n for _, n in run]
        if strong.intersection(sequence):
            yield sequence


def attach(row, hits, number):
    """Count crop variants once. Reject strong conflicting numbers on one torso."""
    from broadcast import attach_number

    for x, y, scores in hits:
        for word, score in scores.items():
            attach_number(row, word, x, y, score)
    for box, white, dark, scores in row:
        if any(word != number and value >= 0.90 for word, value in scores.items()):
            scores.pop(number, None)


def detect_regions(video, hits, number, detector, cache=None, extra=None):
    from broadcast import camera, uniform

    index = defaultdict(list)
    for f, x, y, scores in hits:
        index[f].append((x, y, scores))
    cap = cv2.VideoCapture(str(video))
    try:
        step = 5 if extra is not None else 10
        for frames in regions(
            hits, number, int(cap.get(7)), step, 60 if extra is not None else 180
        ):
            if not cap.set(1, frames[0]):
                raise ValueError("Cannot seek")
            rows, pans, cuts = [], [], []
            prev = None
            for f in range(frames[0], frames[-1] + 1):
                if not cap.grab():
                    raise ValueError("Truncated stream")
                if f % step:
                    continue
                ok, img = cap.retrieve()
                if not ok or int(cap.get(1)) != f + 1:
                    raise ValueError("Decode alignment failure")
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                if (
                    prev is not None
                    and cv2.absdiff(
                        cv2.resize(gray, (64, 36)), cv2.resize(prev, (64, 36))
                    ).mean()
                    > 42
                ):
                    cuts.append(len(rows))
                pans.append(camera(prev, gray) if prev is not None else [0, 0])
                prev = gray
                row = []
                if cache is not None and f in cache:
                    boxes = cache[f]
                else:
                    boxes = list(detector(img))
                    if cache is not None:
                        cache[f] = boxes
                for box in boxes:
                    l, t, r, b = box
                    row.append([box, *uniform(img[t:b, l:r]), {}])
                attach(row, index[f] if extra is None else extra.get(f, []), number)
                rows.append(row)
            yield dict(start=frames[0], rows=rows, pans=pans, cuts=cuts, step=step)
    finally:
        cap.release()


def resolve(groups, number, links=None):
    """Only extend within a reciprocal tracklet supported by two distinct reads."""
    from broadcast import link_players, support

    out = {}
    for g in groups:
        step = g.get("step", 10)
        bounds = [0, *g["cuts"], len(g["rows"])]
        for a, b in zip(bounds, bounds[1:]):
            rows, pans = g["rows"][a:b], g["pans"][a:b]
            matches, reads = support(rows, pans, number, 30 / step)
            ids = link_players(rows, pans)
            accepted = {}
            for i, k in matches.items():
                box, _, _, scores = rows[i][k]
                if any(w != number and score >= 0.90 for w, score in scores.items()):
                    continue
                anchors = [
                    j
                    for j in reads
                    if j in matches
                    and ids[j][matches[j]] == ids[i][k]
                    and abs(i - j) * step <= 120
                ]
                if len(anchors) < 2:
                    continue
                # A conflicting jersey between the anchor and the candidate
                # invalidates that chain, even if motion looked plausible.
                track = ids[i][k]
                conflict = False
                for j in range(min(i, *anchors), max(i, *anchors) + 1):
                    other = rows[j][ids[j].index(track)][3]
                    if any(w != number and score >= 0.90 for w, score in other.items()):
                        conflict = True
                        break
                if not conflict:
                    frame = g["start"] + (i + a) * step
                    out[frame] = box
                    accepted[i] = track
                    if links is not None and accepted.get(i - 1) == track:
                        links.append((frame - step, frame))
    return out


def burst(video, reader, seeds):
    """Read every frame near isolated proposals. One vote per five-frame bin."""
    cap = cv2.VideoCapture(str(video))
    hits = []
    try:
        for seed in seeds:
            start = max(0, seed - 30)
            if not cap.set(1, start):
                raise ValueError("Seek failed")
            for f in range(start, min(seed + 31, int(cap.get(7)))):
                ok, img = cap.read()
                if not ok or int(cap.get(1)) != f + 1:
                    raise ValueError("Bad frame alignment")
                for (x, y, _, _), patch in patches(img):
                    if dark_on_light(patch):
                        scores = read_patch(patch, reader)
                        if scores:
                            hits.append([f, x, y, scores])
    finally:
        cap.release()
    return hits


def bins(hits):
    index = defaultdict(list)
    for f, x, y, scores in hits:
        index[5 * ((f + 2) // 5)].append((x, y, scores))
    return index


def retries(hits, number, marked):
    from adaptive import isolated_proposals

    return isolated_proposals(
        [(f, scores.get(number, 0)) for f, x, y, scores in hits], marked
    )
