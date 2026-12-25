"""Second-pass review of isolated OCR proposals in 720p 30 fps broadcasts."""

import cv2
from broadcast import camera, uniform, support, link_players
from panel_reads import panel_reads


def rescan(video, frame, detector, reader, number):
    cap = cv2.VideoCapture(str(video))
    rows, pans, cuts = [], [], []
    previous = None
    start = max(0, frame - 60)
    try:
        if cap.get(5) != 30 or not cap.set(1, start):
            raise ValueError("Requires seekable 30 fps video")
        for n in range(start, min(frame + 61, int(cap.get(7)))):
            ok, image = cap.read()
            if not ok or image.shape[:2] != (720, 1280):
                raise ValueError("Invalid 720p frame")
            if (n - start) % 5:
                continue
            row = []
            for b in detector(image):
                x, y, u, v = b
                crop = image[y:v, x:u]
                w, d = uniform(crop)
                reads = {}
                if w > 0.06 and abs(n - frame) <= 20:
                    reads = reader(crop)
                    for k, s in panel_reads(reader.reader, crop).items():
                        reads[k] = max(s, reads.get(k, 0))
                row.append([b, w, d, reads])
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            if (
                previous is not None
                and cv2.absdiff(
                    cv2.resize(gray, (64, 36)), cv2.resize(previous, (64, 36))
                ).mean()
                > 42
            ):
                cuts.append(len(rows))
            pans.append(camera(previous, gray) if previous is not None else None)
            previous = gray
            rows.append(row)
    finally:
        cap.release()
    return dict(start=start, rows=rows, pans=pans, cuts=cuts, number=number)


def recover(group):
    """Only relax OCR threshold on strong white, reciprocally linked pairs."""
    rows, pans, number = group["rows"], group["pans"], group["number"]
    bounds = [0, *group["cuts"], len(rows)]
    result = {}
    for a, b in zip(bounds, bounds[1:]):
        local = rows[a:b]
        ids = link_players(local, pans[a:b])
        votes = {}
        for i, row in enumerate(local):
            for k, (_, white, dark, reads) in enumerate(row):
                p = reads.get(number, 0)
                if (
                    white > 0.30
                    and dark < 0.55
                    and p >= 0.75
                    and not any(
                        key != number and len(key) >= len(number) and val >= 0.9
                        for key, val in reads.items()
                    )
                ):
                    votes.setdefault(ids[i][k], []).append((i, k, p))
        eligible = set()
        for hits in votes.values():
            for i, k, p in hits:
                if any(0 < abs(j - i) <= 3 and max(q, p) >= 0.92 for j, _, q in hits):
                    eligible.add((i, k))
        if not eligible:
            continue
        matches, _ = support(local, pans[a:b], number, 6, eligible=eligible)
        for i, k in matches.items():
            result[group["start"] + 5 * (a + i)] = local[i][k][0]
    return result


def isolated_proposals(hits, marked):
    """Schedule isolated high-confidence OCR hits in source frames (30 fps)."""
    strong = sorted(set(frame for frame, score in hits if score >= 0.95))
    return [
        frame
        for i, frame in enumerate(strong)
        if (not i or frame - strong[i - 1] > 60)
        and (i + 1 == len(strong) or strong[i + 1] - frame > 60)
        and not any(abs(frame - t) <= 120 for t in marked)
    ]


def combine_passes(initial, groups):
    # Never overwrite first-pass detections or merge conflicting rescans.
    result = dict(initial)
    conflicts = set()
    for group in groups:
        for frame, box in recover(group).items():
            if frame in result and result[frame] != box:
                conflicts.add(frame)
            else:
                result[frame] = box
    return {t: b for t, b in result.items() if t not in conflicts}


def review_pass(video, number, initial, hits, detector, reader):
    """Use coarse (source frame, confidence) proposals with sparse pixel boxes."""
    groups = [
        rescan(video, t, detector, reader, number)
        for t in isolated_proposals(hits, initial)
    ]
    return combine_passes(initial, groups), groups
