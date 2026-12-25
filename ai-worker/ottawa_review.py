"""Reproduce the adaptive development run using cached observations."""

import argparse
from pathlib import Path
import hashlib
import json
from adaptive import combine_passes
from period_check import replay, score
from candidate_reel import render, studio_candidates


def evaluate():
    folder = Path(__file__).with_name("fixtures")
    base = json.loads((folder / "ottawa12.json").read_text())
    groups = json.loads((folder / "ottawa12-rescan.json").read_text())
    points = combine_passes(
        {int(t) * 10: box for t, box in replay(base).items()}, groups
    )
    metrics = score(
        base, {str(t // 10): box for t, box in points.items() if t % 10 == 0}
    )
    return points, metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", nargs=2, type=Path, metavar=("SOURCE", "OUTPUT"))
    parser.add_argument("--studio", nargs=2, type=Path, metavar=("SOURCE", "JSON"))
    args = parser.parse_args()
    points, metrics = evaluate()
    print(metrics, flush=True)
    if args.render and args.studio:
        parser.error("Select one output")
    if args.render or args.studio:
        video, output = args.render or args.studio
        with video.open("rb") as source:
            if (
                hashlib.file_digest(source, "md5").hexdigest()
                != "929f3cfb23dcf82db1de09b679a02891"
            ):
                raise ValueError("Unexpected footage")
        if args.studio:
            payload = studio_candidates(video, points, "12")
            with output.open("x") as handle:
                json.dump(payload, handle, allow_nan=False)
        else:
            render(video, points, output, "12")
