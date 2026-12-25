"""Replay frozen Ottawa #12 observations without footage or model weights."""

import json
from pathlib import Path

from broadcast import attach_number, support


def replay(data):
    output = {}
    for group in data["groups"]:
        rows = []
        for boxes, hits in zip(group["rows"], group["hits"], strict=True):
            row = [[*box, {}] for box in boxes]
            for x, y, confidence in hits:
                attach_number(row, "12", x, y, confidence)
            rows.append(row)
        matches, _ = support(rows, group["pans"], "12", 3)
        for i, k in matches.items():
            output[str(group["start"] + i)] = rows[i][k][0]
    return output


def score(data, output):
    visible = data["visible"]
    excluded = data["excluded_boxes"]
    correct = wrong = rejected = unknown = 0
    for sample, box in output.items():
        if sample in visible:
            x, y = visible[sample]
            l, top, r, bottom = box
            if l <= x <= r and abs(y - top) <= 0.25 * (bottom - top):
                correct += 1
            else:
                wrong += 1
        elif box in excluded.get(sample, []):
            rejected += 1
        else:
            unknown += 1
    return dict(
        visible=len(visible),
        matched=correct,
        misplaced=wrong,
        missed=len(visible) - correct - wrong,
        forbidden_marks=rejected,
        ungraded_marks=unknown,
    )


def check():
    data = json.loads(
        Path(__file__).with_name("fixtures").joinpath("ottawa12.json").read_text()
    )
    return score(data, replay(data))


def refresh(data, frames, model):
    import cv2
    from broadcast import Numbers
    from localized import locate

    reader = Numbers(model).reader
    cv2.setNumThreads(1)
    for group in data["groups"]:
        for i in range(len(group["rows"])):
            path = frames / f"{group['start'] + i:05d}.jpg"
            frame = cv2.imread(str(path))
            if frame is None or frame.shape[:2] != (720, 1280):
                raise ValueError(f"Expected 720p frame at {path}")
            group["hits"][i] = list(locate(frame, reader, "12"))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", nargs=2, type=Path, metavar=("FRAMES", "OCR"))
    args = parser.parse_args()
    data = json.loads(
        Path(__file__).with_name("fixtures").joinpath("ottawa12.json").read_text()
    )
    if args.refresh:
        refresh(data, *args.refresh)
    print(json.dumps(score(data, replay(data)), indent=2))
