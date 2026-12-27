"""Offline paired white-jersey benchmark. Does not contact Runpod or Claude.

From ai-worker, run:
python compare_continuity.py VIDEO LABELS NEW_PRIVATE_DIRECTORY --weights PERSON.onnx --ocr REC.onnx
Use independent exhaustive evaluate.py rectangles plus source_key from combine.source_key.
Use the original footage, not a 5 Hz preview, to test increased detector cadence.
"""
import argparse
import json
import os
from pathlib import Path
from time import monotonic

from broadcast import analyze
from combine import source_key
from evaluate import score


def timeline(result, labels):
    # Geometric screening only. Check overlapping skaters manually.
    metrics = score(result, labels)
    if result['stride'] != 1 or result['source_key'] != labels['source_key']:
        raise ValueError('Need a source-matched full frame timeline')
    points = {p['frame']:p for p in result['points']}
    states = []
    missing = []
    for i in range(result['frames']):
        box, p = labels['targets'][str(i)], points.get(i)
        if box is None:
            state = 'outside' if p else 'absent'
        elif p is None:
            state = 'missing'
        else:
            state = 'inside' if box[0]<=p['x']<=box[2] and box[1]<=p['y']<=box[3] else 'outside'
        if state=='missing':
            if not states or states[-1]!='missing':
                missing.append([i,i])
            else:
                missing[-1][1]=i
        states.append(state)
    metrics['visible_gaps_inclusive'] = missing
    metrics['longest_visible_gap_seconds'] = max((b-a+1 for a,b in missing),default=0)/result['fps']
    return states,metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('video','labels','output'):
        parser.add_argument(name,type=Path)
    for name in ('weights','ocr'):
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    labels = json.loads(args.labels.read_text())
    if source_key(args.video)!=labels['source_key'] or labels['video']!=args.video.name:
        parser.error('Label source mismatch')
    if labels['fps']<10:
        parser.error('Use the original full-rate clip for cadence comparisons')
    score(dict(video=args.video.name, number=labels['number'], fps=labels['fps'],
               frames=labels['frames'], stride=1, points=[]), labels)
    os.umask(0o077)
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    report = {'source_key':labels['source_key'],'number':labels['number'],
              'warning':'Box containment only. Review crossings and every changed highlight.'}
    states = []
    for name in ('baseline','continuity'):
        started = monotonic()
        result = analyze(args.video,args.output/name,labels['number'],args.weights,args.ocr,
                         device='cpu',continuity=name=='continuity')
        elapsed = monotonic()-started
        state,metrics = timeline(result,labels)
        states.append(state)
        metrics.update(seconds=elapsed,detector_stride=result['detector_stride'])
        report[name]=metrics
    report['changes'] = [dict(frame=i,before=a,after=b) for i,(a,b) in enumerate(zip(*states)) if a!=b]
    (args.output/'comparison.json').write_text(json.dumps(report,allow_nan=False,indent=2))
    print('Review comparison.json and both private studio.json files.')


if __name__ == '__main__':
    main()
