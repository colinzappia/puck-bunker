"""Black jerseys with gold block numerals, normalized to a 720p rink view."""

from collections import defaultdict
import cv2 as c
import numpy as np
from broadcast import Numbers
from combine import source_key


def crops(im):
    hsv = c.cvtColor(im, c.COLOR_BGR2HSV)
    mask = c.inRange(hsv, (6, 68, 95), (36, 255, 255))
    contours, _ = c.findContours(mask, c.RETR_EXTERNAL, c.CHAIN_APPROX_SIMPLE)
    for q in contours:
        x, y, w, h = c.boundingRect(q)
        if not (
            7 <= h <= 68
            and 4 <= w <= 80
            and y > 102
            and y < 625
            and x > 20
            and x < 1250
            and 0.33 < w / h < 1.65
        ):
            continue
        if c.contourArea(q) < 0.22 * h * w:
            continue
        a, b = x + w // 2, y + h // 2
        d = h
        if a < d * 2 or a + 2 * d >= 1280:
            continue
        roi = im[b - d * 2 : b + 2 * d, a - 2 * d : a + 2 * d]
        if roi.shape[:2] != (4 * d, 4 * d):
            continue
        p = c.resize(roi, (72, 72))
        g = c.cvtColor(p, c.COLOR_BGR2GRAY)
        if (g[26:47, 20:52] < 86).mean() < 0.19 or (g[44:56, 24:48] > 90).mean() < 0.19:
            continue
        if (g[21:49, 15:57] < 90).mean() < 0.19:
            continue
        yield (a, b, w, h), p


def proposal(p):
    hsv = c.cvtColor(p, c.COLOR_BGR2HSV)
    gold = c.inRange(hsv, (4, 57, 83), (34, 255, 255))
    gray = c.cvtColor(p, c.COLOR_BGR2GRAY)
    # centred bright number, dark home strip
    if np.mean(gold[20:28, 21:27]) < 75 or np.mean(gray[16:32, 12:36] < 79) < 0.23:
        return False
    if np.mean(gold[6:21, 14:34]) < 21:
        return False
    if np.mean(gray[26:40, 16:32] > 110) < 0.14:
        return False
    return True


def run(reader, img):
    tensor = np.array(img).transpose(0, 3, 1, 2).astype("float32") / 127.5 - 1
    data = reader.net.run(None, {reader.input: tensor})[0]
    for seq in data:
        word = ""
        prev = 0
        conf = 1
        for row in seq:
            k = int(row.argmax())
            if k and k != prev:
                word += reader.chars[k]
                conf = min(conf, float(row[k]))
            prev = k
        yield word, round(conf, 3)


def candidates(im, frame):
    for (x, y, w, h), tile in crops(im):
        p = c.resize(tile, (48, 48), interpolation=c.INTER_AREA)
        if not proposal(p):
            continue
        if y > 565 or w / h < 0.57:
            continue
        b, g, r = c.split(p.astype(float))
        if np.mean((r - b)[20:28, 21:27]) < 35:
            continue
        if np.mean((r - b)[7:20, 14:34] > 60) < 0.12:
            continue
        if np.mean((r - b)[16:24, 17:31] > 65) > 0.75:
            continue
        if np.mean(g[13:29, 11:37] < 76) < 0.29:
            continue
        yield (frame, x, y, w, h), p


def recognize(rows, reader):
    tiles = []
    for m, p in rows:
        for l, t, r, b in [(14, 16, 34, 32), (16, 20, 32, 33)]:
            tiles.append(c.resize(255 - p[t:b, l:r], (56, 48), interpolation=2))
    if not tiles:
        return []
    reads = list(run(reader, tiles))
    return [(m, reads[2 * k : 2 * k + 2]) for k, (m, p) in enumerate(rows)]


def scan(video, ocr, device="cpu", progress=None):
    c.setNumThreads(2)
    cap = c.VideoCapture(str(video))
    try:
        total = int(cap.get(7))
        fps = cap.get(5)
        width, height = int(cap.get(3)), int(cap.get(4))
        if total <= 0 or abs(fps - 30) > 0.05 or abs(width - height * 16 / 9) > 3:
            raise ValueError("Black and gold requires indexed 16:9 footage at 30 fps")
        reader = Numbers(ocr, device).reader
        rows = []
        observations = []
        for i in range(total):
            if not cap.grab():
                raise ValueError("Truncated source")
            if i % 6:
                continue
            ok, im = cap.retrieve()
            if not ok:
                raise ValueError("Cannot decode frame")
            rows.extend(candidates(c.resize(im, (1280, 720)), i))
            while len(rows) >= 12:
                observations.extend(recognize(rows[:12], reader))
                del rows[:12]
            if progress and i % 600 == 0:
                progress(15 + int(40 * i / total))
        observations.extend(recognize(rows, reader))
        return dict(
            width=width, height=height, frames=total, fps=fps, observations=observations
        )
    finally:
        cap.release()


def follow(prev, cur, x, y, h):
    d = int(max(60, min(160, 4 * h)))
    u = max(0, int(x) - d)
    v = max(0, int(y) - d)
    a = prev[v : v + 2 * d, u : u + 2 * d]
    b = cur[v : v + 2 * d, u : u + 2 * d]
    X, Y = int(x - u), int(y - v)
    mask = np.zeros_like(a)
    w = int(h * 0.82)
    mask[max(0, Y - w) : Y + w, max(0, X - w) : X + w] = 255
    pts = c.goodFeaturesToTrack(a, 35, 0.012, 3, mask=mask)
    if pts is None or len(pts) < 5:
        return

    def move(A, B, p):
        return c.calcOpticalFlowPyrLK(A, B, p, None, winSize=(17, 17), maxLevel=2)

    m, ok, e = move(a, b, pts)
    back, z, _ = move(b, a, m)
    good = (
        (ok & z).ravel().astype(bool)
        & (e.ravel() < 25)
        & (np.linalg.norm((back - pts)[:, 0], axis=1) < 1.6)
    )
    if good.sum() < max(4, len(pts) * 0.52):
        return
    ds = (m - pts)[good, 0]
    shift = np.median(ds, axis=0)
    if (
        np.linalg.norm(ds - shift, axis=1) < max(2, h * 0.105)
    ).mean() < 0.6 or np.linalg.norm(shift) > max(17, h * 0.8):
        return
    x, y = np.array([x, y]) + shift
    if min(x, y, 1280 - x, 720 - y) < h:
        return
    return [float(x), float(y), h]


def nearby(a, b):
    return np.hypot(a[0] - b[0], a[1] - b[1]) < 0.9 * max(a[2], b[2])


def seeds(observations, number):
    """One vote per source frame. Opposing high confidence reads veto nearby tracks."""
    hits = defaultdict(list)
    conflicts = defaultdict(list)
    for (f, x, y, w, h), reads in observations:
        pos = (x, y, max(14, h))
        for word, confidence in reads:
            if word == number and confidence >= 0.72:
                hits[f].append((confidence, pos))
            elif (
                word.isascii()
                and word.isdigit()
                and len(word) == 2
                and confidence >= 0.88
            ):
                conflicts[f].append(pos)
    anchors = {}
    blocked = set()
    for f, found in hits.items():
        _, best = max(found)
        if any(not nearby(best, p) for _, p in found):
            blocked.add(f)
        elif not any(nearby(best, p) for p in conflicts[f]):
            anchors[f] = best
    return anchors, blocked, conflicts


def consensus(votes):
    """Require two independent paths. Suppress competing player locations."""
    positions = {}
    for frame, paths in votes.items():
        if len(paths) < 2:
            continue
        best = paths[min(paths, key=lambda k: abs(k - frame))]
        if all(nearby(best, p) for p in paths.values()):
            positions[frame] = best
    return positions


def burst_frames(data, number):
    """Recheck isolated or weak reads without counting repeated crops as votes."""
    anchors, blocked, _ = seeds(data["observations"], number)
    frames = set()
    for (f, *_), reads in data["observations"]:
        if f in blocked or not any(w == number and s >= 0.45 for w, s in reads):
            continue
        if sum(i in anchors for i in range(f - 24, f + 25)) >= 2:
            continue
        frames.update(
            i for i in range(max(0, f - 12), min(data["frames"], f + 13))
            if i % 6
        )
    return sorted(frames)


def refine(video, data, number, ocr, device):
    frames = burst_frames(data, number)
    if not frames:
        return data
    reader = Numbers(ocr, device).reader
    observations = list(data["observations"])
    cap = c.VideoCapture(str(video))
    try:
        rows = []
        for i in frames:
            if int(cap.get(1)) != i and not cap.set(1, i):
                raise ValueError("Burst seek failed")
            ok, img = cap.read()
            if not ok or int(cap.get(1)) != i + 1:
                raise ValueError("Burst frame alignment failed")
            rows.extend(candidates(c.resize(img, (1280, 720)), i))
            while len(rows) >= 12:
                observations.extend(recognize(rows[:12], reader))
                del rows[:12]
        observations.extend(recognize(rows, reader))
    finally:
        cap.release()
    return dict(data, observations=observations)


def bridge_path(gray, masks, left, right, conflicts, votes):
    """Both endpoints must independently traverse the entire gap."""
    a, b = min(gray), max(gray)
    images = {
        i: c.GaussianBlur(c.addWeighted(gray[i], .55, masks[i], .45, 0), (7, 7), 0)
        for i in gray
    }
    paths = []
    for start, end, step, pos in ((a, b, 1, left), (b, a, -1, right)):
        path = {start: pos}
        for i in range(start + step, end + step, step):
            pos = follow(images[i - step], images[i], *pos)
            if pos is None or any(nearby(pos, p) for p in conflicts.get(i, ())):
                return {}
            x, y, h = map(int, pos)
            radius = int(1.25 * h)
            area = np.s_[max(0, y-radius):y+radius, max(0, x-radius):x+radius]
            if masks[i][area].mean() < 10 or (gray[i][area] < 86).mean() < .18:
                return {}
            path[i] = pos
        paths.append(path)
    forward, reverse = paths
    if not all(nearby(forward[i], reverse[i]) for i in gray):
        return {}
    result = {}
    for i in range(a + 1, b):
        # Multiple votes in an unresolved frame already failed consensus.
        prior = votes.get(i, {})
        position = tuple((x + y) / 2 for x, y in zip(forward[i], reverse[i]))
        if len(prior) > 1 or any(not nearby(position, p) for p in prior.values()):
            return {}
        result[i] = position
    return result


def recover_gaps(cap, positions, cuts, blocked, conflicts, votes):
    frames = sorted(positions)
    recovered = {}
    for a, b in zip(frames, frames[1:]):
        if not 2 <= b - a <= 75 or any(i in cuts or i in blocked for i in range(a + 1, b + 1)):
            continue
        if not cap.set(1, a):
            raise ValueError("Gap seek failed")
        gray, masks = {}, {}
        for i in range(a, b + 1):
            ok, img = cap.read()
            if not ok or int(cap.get(1)) != i + 1:
                raise ValueError("Gap frame alignment failed")
            img = c.resize(img, (1280, 720))
            gray[i] = c.cvtColor(img, c.COLOR_BGR2GRAY)
            masks[i] = c.inRange(c.cvtColor(img, c.COLOR_BGR2HSV),
                                 (5, 72, 81), (36, 255, 255))
        recovered.update(bridge_path(gray, masks, positions[a], positions[b], conflicts, votes))
    return recovered


def track(video, data, number, progress=None):
    anchors, blocked, conflicts = seeds(data["observations"], number)
    horizon = 150
    # Bounded groups keep memory independent of game length.
    groups = []
    for f in sorted(anchors):
        if not groups or f - groups[-1][0] > 60:
            groups.append([])
        groups[-1].append(f)
    votes = defaultdict(dict)
    cuts = set()
    clock = {}
    cap = c.VideoCapture(str(video))
    try:
        for idx, group in enumerate(groups):
            if progress:
                progress(55 + int(19 * idx / len(groups)))
            start = max(0, group[0] - horizon)
            end = min(data["frames"], group[-1] + horizon + 1)
            if not cap.set(1, start):
                raise ValueError("Seek failed")
            gray = {}
            masks = {}
            for i in range(start, end):
                ok, img = cap.read()
                if not ok or int(cap.get(1)) != i + 1:
                    raise ValueError("Frame alignment failed")
                img = c.resize(img, (1280, 720))
                gray[i] = c.cvtColor(img, c.COLOR_BGR2GRAY)
                if i % 6 == 0:
                    clock[i] = clock_mask(gray[i])
                small = c.resize(gray[i], (64, 36))
                if i > start and c.absdiff(small, prev).mean() > 32:
                    cuts.add(i)
                prev = small
                hsv = c.cvtColor(img, c.COLOR_BGR2HSV)
                masks[i] = c.inRange(hsv, (5, 72, 81), (36, 255, 255))
            for f in group:
                votes[f][f] = anchors[f]
                for direction in (-1, 1):
                    pos = anchors[f]
                    for j in range(1, horizon + 1):
                        i = f + direction * j
                        if (
                            i not in gray
                            or i in blocked
                            or max(i, i - direction) in cuts
                        ):
                            break
                        pos = follow(gray[i - direction], gray[i], *pos)
                        if pos is None or any(
                            nearby(pos, p) for p in conflicts.get(i, ())
                        ):
                            break
                        x, y, h = map(int, pos)
                        d = int(1.25 * h)
                        region = np.s_[max(0, y - d) : y + d, max(0, x - d) : x + d]
                        if (
                            masks[i][region].mean() < 10
                            or (gray[i][region] < 86).mean() < 0.18
                        ):
                            break
                        if i in anchors and not nearby(pos, anchors[i]):
                            break
                        votes[i][f] = pos
            del masks, gray
        positions = consensus(votes)
        recovered = recover_gaps(cap, positions, cuts, blocked, conflicts, votes)
        positions.update(recovered)
    finally:
        cap.release()
    points = []
    segment = 0
    for i in sorted(positions):
        x, y, h = positions[i]
        if (
            i - 1 not in positions
            or i in cuts
            or (
                i not in recovered
                and i - 1 not in recovered
                and not set(votes[i]).intersection(votes[i - 1])
            )
            or not nearby(positions[i], positions[i - 1])
        ):
            segment += 1
        r = 1.85 * h
        box = [
            max(0, (x - r) / 1280),
            max(0, (y - r) / 720),
            min(1, (x + r) / 1280),
            min(1, (y + r) / 720),
        ]
        points.append(
            dict(
                frame=i,
                source="bidirectional_gap" if i in recovered else "consensus",
                t=i / data["fps"],
                track_id=segment,
                x=x / 1280,
                y=y / 720,
                box=box,
            )
        )
    return points, sorted(anchors.keys() & positions.keys()), sorted(cuts), clock


def analyze(video, ocr, number, device="cpu", progress=None, *, scan_data=None):
    from evidence import group_windows

    if not number.isascii() or not number.isdigit() or len(number) != 2:
        raise ValueError("Black and gold requires two jersey digits")
    key = source_key(video)
    if scan_data is None:
        data = scan(video, ocr, device, progress)
    else:
        if scan_data["source_key"] != key:
            raise ValueError("Scan source mismatch")
        data = scan_data
    if ocr is not None:
        c.setNumThreads(2)
        data = refine(video, data, number, ocr, device)
    points, reads, cuts, clock = track(video, data, number, progress)
    if source_key(video) != key:
        raise ValueError("Source changed")
    windows = group_windows(points, 1)
    return dict(
        method="black_gold_v1",
        coordinate="box_center",
        video=video.name,
        size=video.stat().st_size,
        source_key=key,
        number=number,
        colour="black",
        width=data["width"],
        height=data["height"],
        frames=data["frames"],
        fps=data["fps"],
        stride=1,
        points=points,
        ocr_frames=reads,
        cut_frames=cuts,
        windows=windows,
        review_intervals=review_groups(windows, clock, cuts),
        status="candidate_review_required" if points else "unresolved",
    )


def clock_mask(gray):
    """Only recognize the bordered top-left timer layout on this broadcast."""
    tile = gray[44:83, 365:447]
    if (tile[:2] > 152).mean(axis=1).max() < 0.8 or (tile[:, -2:] > 152).mean(
        axis=0
    ).max() < 0.8:
        return None
    digits = tile[6:29, 9:72] > 150
    if not 0.10 < digits.mean() < 0.48 or (tile[3:-2, 3:-2] < 85).mean() < 0.55:
        return None
    return digits


def clock_state(samples):
    # Conservative: missing graphics or transitions leave the state unknown.
    if len(samples) < 10 or any(mask is None for mask in samples):
        return "unknown"
    differences = [np.mean(a != b) for a, b in zip(samples, samples[1:])]
    if max(np.mean(samples[0] != b) for b in samples[1:]) < 0.014:
        return "clock_stopped"
    if sum(v > 0.025 for v in differences) >= 2:
        return "clock_running"
    return "unknown"


def review_groups(windows, clock, cuts):
    """Nearby sightings are review intervals. No inferred points in gaps."""
    groups = []
    for w in windows:
        a, b = w["start_frame"], w["end_frame"]
        state = clock_state([clock.get(i) for i in range(a - a % 6, b + 1, 6)])
        if (
            not groups
            or a - groups[-1]["end_frame"] > 90
            or state != groups[-1]["clock"]
            or (
                state == "clock_running"
                and not timer_present(groups[-1]["end_frame"], a, clock)
            )
            or any(groups[-1]["end_frame"] < cut <= a for cut in cuts)
        ):
            groups.append(
                dict(start_frame=a, end_frame=b, clock=state, marked_frames=0)
            )
        groups[-1]["end_frame"] = b
        groups[-1]["marked_frames"] += w["samples"]
    # A moving timer can connect sightings, never fill missing player positions.
    shift = 0
    previous = None
    for g in groups:
        if g["clock"] != "clock_running":
            previous = None
            continue
        a = g["start_frame"]
        if previous is None or not same_shift(previous, a, clock, cuts):
            shift += 1
        g["possible_shift"] = shift
        previous = g["end_frame"]
    return groups


def timer_present(end, start, clock):
    samples = [clock.get(i) for i in range(end - end % 6, start + 1, 6)]
    return all(mask is not None for mask in samples) and all(
        clock_state(samples[i : i + 10]) != "clock_stopped"
        for i in range(len(samples) - 9)
    )


def same_shift(end, start, clock, cuts):
    """Conservative 30 fps review hint, never a measurement of ice time."""
    if start - end > 360 or any(end < cut <= start for cut in cuts):
        return False
    samples = [clock.get(i) for i in range(end - end % 6, start + 1, 6)]
    return clock_state(samples) == "clock_running" and timer_present(end, start, clock)
