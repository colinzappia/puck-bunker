"""Validate and score a period_job payload on the Ottawa development set."""
import argparse
import gzip
import json
from pathlib import Path

from combine import source_key
from period_check import score
from candidate_reel import render, windows

OTTAWA = '5314e7265513c457900b886df2dc41d7ce4ef738b69328ff3a8bd0a9a28af8b6'


def decode(data):
    expected = dict(source_key=OTTAWA,number='12',width=1280,height=720,
                    frames=56340,fps=30,size=849367349)
    if any(data.get(k)!=v for k,v in expected.items()):
        raise ValueError('Unexpected source, timeline or player')
    points = {}
    previous = -1
    for frame, track, box in data['marks']:
        l,t,r,b = box
        if not (type(frame) is int and previous<frame<56340 and
                type(track) is int and 0<=l<r<=1 and 0<=t<b<=1):
            raise ValueError('Invalid or ambiguous candidate')
        points[frame] = [round(x*y) for x,y in zip(box,(1280,720,1280,720))]
        previous = frame
    return points


def overlap(a,b):
    l,t,r,d = a
    x,y,u,v = b
    area = max(0,min(r,u)-max(l,x))*max(0,min(d,v)-max(t,y))
    return area/max(1,(r-l)*(d-t)+(u-x)*(v-y)-area)


def evaluate(points, labels):
    sampled = {str(f//10):box for f,box in points.items() if f%10==0}
    metrics = score(labels,sampled)
    # The old excluded boxes came from another detector. Flag nearby
    # predictions for review without treating an overlap as ground truth.
    alerts = [10*int(k) for k,boxes in labels['excluded_boxes'].items()
              if k in sampled and any(overlap(sampled[k],box)>=.5 for box in boxes)]
    review = {}
    for key,xy in labels['visible'].items():
        state = 'withheld'
        if key in sampled:
            x,y = xy
            l,t,r,b = sampled[key]
            state = 'matched' if l<=x<=r and abs(y-t)<=.25*(b-t) else 'outside'
        review[int(key)*10] = state
    return dict(reference=metrics,reviewed_frames=review,exclusion_overlap_frames=alerts,
                candidate_frames=len(points),outside_reference_grid=len(points)-len(sampled),
                sequences=len(windows(points,56340)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload',type=Path)
    parser.add_argument('video',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--reel',action='store_true')
    parser.add_argument('--ottawa-uniform',action='store_true',
                        help='Apply the development-only Ottawa skater veto')
    args = parser.parse_args()
    if source_key(args.video)!=OTTAWA:
        raise ValueError('Wrong video')
    with gzip.open(args.payload,'rb') as src:
        raw = src.read(16*1024**2)
        if src.read(1):
            raise ValueError('Oversized result')
    data = json.loads(raw)
    points = decode(data)
    if args.ottawa_uniform:
        from uniform_review import restrict
        points = restrict(args.video,data['marks'],points)
    labels = json.loads(Path(__file__).with_name('fixtures').joinpath('ottawa12.json').read_text())
    result = evaluate(points,labels)
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    (args.output/'score.json').write_text(json.dumps(result,indent=2))
    print({k:v for k,v in result.items() if k!='reviewed_frames'},flush=True)
    if args.reel and result['sequences']:
        render(args.video,points,args.output/'review.mp4','12',exact=True)


if __name__=='__main__':
    main()
