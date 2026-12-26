"""Source-bound experimental fusion for the Ottawa white #12 benchmark."""

import argparse
import gzip
import json
import os
from pathlib import Path
import cv2
import numpy as np

from broadcast import Detector, Numbers
from candidate_reel import render, windows
from combine import source_key
from jersey_search import bins, burst, detect_regions, resolve, retries, search
from period_result import decode, evaluate, overlap, OTTAWA
from uniform_review import features, consistent, restrict


def guard(points, crop):
    """Verify independent skater colour evidence for each recovery group."""
    result = {}
    for group in windows(points, 56340):
        frames = group["samples"]
        samples = [features(crop(f)) for f in frames]
        # These tracklets already have repeated, localized dark-on-light
        # readings. Allow more jersey trim when the helmet and socks agree.
        helmet, torso, trim, waist, socks = np.median(samples, axis=0)
        skater = (
            helmet >= 0.65
            and torso - trim >= 0.075
            and waist >= 0.15
            and socks >= 0.035
        )
        if len(samples) < 4 or not (consistent(samples) or skater):
            continue
        for f, sample in zip(frames, samples):
            h, w, r, _, s = sample
            if len(samples) < 5 and (s < 0.025 or w - r < 0.1):
                continue
            nearby = [v for v, j in zip(samples, frames) if abs(j - f) <= 40]
            if consistent(nearby) or (h >= 0.55 and w >= r and s >= 0.025):
                result[f] = points[f]
    return result


def veto(video, points):
    cap = cv2.VideoCapture(str(video))

    def crop(f):
        pos = int(cap.get(1))
        if not 0 <= f - pos <= 30:
            if not cap.set(1, f):
                raise ValueError("Seek failed")
        else:
            for _ in range(f - pos):
                if not cap.grab():
                    raise ValueError("Truncated source")
        ok, img = cap.read()
        if not ok or int(cap.get(1)) != f + 1:
            raise ValueError("Decode failed")
        l, t, r, b = points[f]
        return img[t:b, l:r]

    try:
        return guard(points, crop)
    finally:
        cap.release()


def fuse(*passes, conflicts=None):
    """An ambiguous frame stays unmarked, including after a third vote."""
    result = {}
    if conflicts is None:
        conflicts = set()
    for points in passes:
        for f, box in points.items():
            if f in conflicts:
                continue
            if f in result and overlap(result[f], box) < 0.45:
                conflicts.add(f)
                del result[f]
            elif f not in result:
                result[f] = box
    return dict(sorted(result.items()))


def refine_links(video, points, links):
    """Require both jersey continuity and two-way optical flow for added marks."""
    from dense import interval

    cap = cv2.VideoCapture(str(video))
    added = {}
    scale = np.array([1280, 720, 1280, 720])
    try:
        for start, end in links:
            if start not in points or end not in points or end - start != 5:
                continue
            if any(f in points for f in range(start + 1, end)):
                continue
            pos = int(cap.get(1))
            if not 0 <= start - pos < 30:
                if not cap.set(1, start):
                    raise ValueError("Seek failed")
            else:
                for _ in range(start - pos):
                    if not cap.grab():
                        raise ValueError("Truncated source")
            frames = []
            for f in range(start, end + 1):
                ok, img = cap.read()
                if not ok or int(cap.get(1)) != f + 1:
                    raise ValueError("Frame mismatch")
                frames.append(img)
            pair = [
                dict(frame=f, box=points[f] / scale, track_id=start)
                for f in (start, end)
            ]
            for mark in interval(frames, *pair, 30, broadcast=True):
                added[mark["frame"]] = np.rint(mark["box"] * scale).astype(int).tolist()
    finally:
        cap.release()
    return added


def recover(video, initial, hits, detector, reader, cache=None):
    if cache is None:
        cache = {}
    groups = list(detect_regions(video, hits, "12", detector, cache))
    primary = resolve(groups, "12")
    seeds = retries(hits, "12", primary)
    # Revisit every candidate at twice the sample rate. Isolated hits also
    # receive targeted full-frame-rate OCR before binning into distinct votes.
    extra = bins(hits + burst(video, reader, seeds))
    follow = list(detect_regions(video, hits, "12", detector, cache, extra))
    links = []
    recovered = resolve(follow, "12", links)
    conflicts = set()
    guarded = veto(video, fuse(primary, recovered, conflicts=conflicts))
    combined = fuse(initial, guarded, conflicts=conflicts)
    safe = [
        (a, b)
        for a, b in links
        if all(f in guarded and combined.get(f) == recovered[f] for f in (a, b))
    ]
    dense = refine_links(video, combined, safe)
    return fuse(combined, dense, conflicts=conflicts), dict(
        seeds=seeds, primary=groups, follow=follow, flow=list(dense)
    )


def publish(video, points, folder):
    labels = json.loads(
        Path(__file__).with_name("fixtures").joinpath("ottawa12.json").read_text()
    )
    metrics = evaluate(points, labels)
    (folder / "score.json").write_text(json.dumps(metrics, indent=2))
    print({k: v for k, v in metrics.items() if k != "reviewed_frames"}, flush=True)
    if metrics["sequences"]:
        render(video, points, folder / "review.mp4", "12", exact=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("video", "payload", "detector", "ocr", "folder"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if source_key(args.video) != OTTAWA:
        raise ValueError("Wrong source")
    args.folder.mkdir(parents=True, mode=0o700, exist_ok=False)
    with gzip.open(args.payload, "rb") as src:
        data = json.loads(src.read(16 * 1024**2))
    initial = restrict(args.video, data["marks"], decode(data))
    reader = Numbers(args.ocr).reader
    hits = search(args.video, reader) + search(args.video, reader, jpeg=True)
    (args.folder / "hits.json").write_text(json.dumps(hits))
    result, observations = recover(
        args.video, initial, hits, Detector(args.detector), reader
    )
    if source_key(args.video) != OTTAWA:
        raise ValueError("Source changed during analysis")
    (args.folder / "observations.json").write_text(json.dumps(observations))
    publish(args.video, result, args.folder)


if __name__ == "__main__":
    os.umask(0o077)
    main()
