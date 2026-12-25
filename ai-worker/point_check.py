"""Compare sampled candidate boxes with previously reviewed approximate centers."""
import argparse
import json
from pathlib import Path


def compare(result, reference):
    fps = result['fps']
    if result['stride'] != 1 or fps != 5:
        raise ValueError('Expected the 5 Hz reconstruction, without a replay footer')
    if str(reference.get('number', result['number'])) != result['number']:
        raise ValueError('Wrong jersey')
    labels = {}
    for sample in reference['samples']:
        frame = round(sample['seconds']*fps)
        if (not 0 <= frame < result['frames'] or frame in labels
                or abs(frame-sample['seconds']*fps) > .001):
            raise ValueError('Reference time mismatch')
        labels[frame] = sample.get('review', sample.get('center_xy'))
    boxes = {p['frame']:p['box'] for p in result['points']}
    if len(boxes)!=len(result['points']):
        raise ValueError('Multiple candidates on a frame')
    marked = {i for i,xy in labels.items() if xy is not None}
    if not marked:
        raise ValueError('Empty reference')
    outside = []
    for i in sorted(marked.intersection(boxes)):
        x,y = labels[i]
        l,t,r,b = boxes[i]
        if not (l<=x<=r and t<=y<=b):
            outside.append(i)
    matches = len(marked.intersection(boxes))-len(outside)
    return dict(reviewed=len(marked), candidates=len(boxes), matches=matches,
                point_coverage=matches/len(marked), outside=outside,
                unscored=sorted(boxes.keys()-marked), missing=sorted(marked-boxes.keys()))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('result',type=Path)
    parser.add_argument('reference',type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(json.loads(args.result.read_text()),
                             json.loads(args.reference.read_text())),indent=2))
