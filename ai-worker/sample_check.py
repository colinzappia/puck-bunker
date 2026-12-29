"""Compare selected visual landmarks without treating unsampled frames as absences."""
import argparse
import json
from pathlib import Path


def compare(result, reference):
    # Native white broadcast results predate the explicit colour field.
    if result.get("method") == "broadcast_white_v2" and "colour" not in result:
        result = dict(result, colour="white")
    if not result.get("colour") or not result.get("source_key") or any(
        result[k] != reference[k] for k in ("source_key", "frames", "number", "colour", "fps")
    ):
        raise ValueError("Mismatched source, timeline or player")
    marks = {p["frame"]: p for p in result["points"]}
    if len(marks) != len(result["points"]):
        raise ValueError("Duplicate tracking positions")
    groups = {k: [] for k in ("inside", "outside", "missed", "marked_absence",
                              "correct_absence", "unresolved")}
    for key, box in reference["samples"].items():
        i = int(key)
        if str(i) != key or not 0 <= i < result["frames"]:
            raise ValueError("Invalid sample frame")
        mark = marks.get(i)
        if box == "unresolved":
            state = "unresolved"
        elif box is None:
            state = "marked_absence" if mark else "correct_absence"
        else:
            x, y, u, v = box
            if not (0 <= x < u <= 1 and 0 <= y < v <= 1):
                raise ValueError("Invalid sample box")
            state = "missed"
            if mark:
                state = "inside" if x <= mark["x"] <= u and y <= mark["y"] <= v else "outside"
        groups[state].append(i)
    return dict(counts={k: len(v) for k, v in groups.items()}, samples=groups,
                limitation="Selected spatial checks only. Identity precision and full coverage remain unknown.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(json.loads(args.result.read_text()),
                             json.loads(args.reference.read_text())), indent=2))
