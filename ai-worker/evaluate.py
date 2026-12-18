"""Score an offline candidate track against independent, exhaustive frame labels."""
import argparse
import json
from pathlib import Path


def score(result, labels):
    """Each sampled frame has a normalized target rectangle or explicit absence."""
    if (result["video"] != labels["video"] or result["number"] != labels["number"]
            or result["fps"] != labels["fps"] or result["frames"] != labels["frames"]):
        raise ValueError("Labels refer to a different clip, jersey or timeline")
    frames = range(0, result["frames"], result["stride"])
    if not frames or set(labels["targets"]) != {str(i) for i in frames}:
        raise ValueError("Label every sampled frame, including absences")
    predictions = {p["frame"]: p for p in result["points"]}
    if len(predictions) != len(result["points"]) or not set(predictions).issubset(frames):
        raise ValueError("Duplicate or unsampled prediction")
    visible = correct = wrong = missed = false_positives = 0
    for frame in frames:
        box = labels["targets"][str(frame)]
        p = predictions.get(frame)
        if p and not (0 <= p["x"] <= 1 and 0 <= p["y"] <= 1):
            raise ValueError("Invalid coordinate")
        if box is None:
            false_positives += int(p is not None)
            continue
        left, top, right, bottom = box
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("Invalid target rectangle")
        visible += 1
        if p is None:
            missed += 1
        elif left <= p["x"] <= right and top <= p["y"] <= bottom:
            correct += 1
        else:
            wrong += 1
    return dict(samples=len(frames), visible=visible, correct=correct, outside_target=wrong,
                absent_target_predictions=false_positives, missed=missed,
                precision=correct/len(predictions) if predictions else None,
                visible_recall=correct/visible if visible else None)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("result",type=Path)
    parser.add_argument("labels",type=Path)
    args=parser.parse_args()
    print(json.dumps(score(json.loads(args.result.read_text()),json.loads(args.labels.read_text())),indent=2))
