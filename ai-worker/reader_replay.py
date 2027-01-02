"""Paired offline replay. Change only evidence supplied to the white jersey tracker."""
import argparse
import json
from pathlib import Path

from broadcast import Detector, resolve
from combine import source_key
from reader_evidence import read_scores, supplement
from reader_field import detections


def changes(before, after):
    def by_frame(r):
        return {p['frame']:(p['box'],p.get('source')) for p in r['points']}
    a,b = by_frame(before),by_frame(after)
    return dict(marked_before=len(a),marked_after=len(b),
                added=sorted(b.keys()-a.keys()),removed=sorted(a.keys()-b.keys()),
                changed=sorted(i for i in a.keys()&b.keys() if a[i]!=b[i]),
                reads_before=before['ocr_frames'],reads_after=after['ocr_frames'])


def replay(video, baseline, data, scores, zoom=None, mask_target=False):
    if source_key(video)!=baseline['source_key'] or video.stat().st_size!=baseline['size']:
        raise ValueError('Wrong video')
    if mask_target:
        from copy import deepcopy
        data = deepcopy(data)
        for row in data['rows']:
            for detection in row:
                detection[3].pop(baseline['number'],None)
    evidence = read_scores(baseline,data,scores)
    augmented = supplement(data,evidence)
    original = resolve(video,data,baseline['number'],zoom=zoom)
    trial = resolve(video,augmented,baseline['number'],zoom=zoom)
    if original['source_key']!=baseline['source_key'] or trial['source_key']!=baseline['source_key']:
        raise ValueError('Source changed during replay')
    return dict(mask_target=mask_target,evidence=evidence,comparison=changes(original,trial),
                baseline=original,trial=trial)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('video','result','data','scores','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--detector',type=Path,help='Optional local ONNX person detector for both zoom passes')
    parser.add_argument('--mask-target',action='store_true',
                        help='Remove baseline target-number reads in both arms to simulate failed OCR')
    args = parser.parse_args()
    experiment = replay(args.video,json.loads(args.result.read_text()),detections(args.data),
                        args.scores,Detector(str(args.detector)) if args.detector else None, mask_target=args.mask_target)
    with args.output.open('x') as out:
        json.dump(experiment,out,allow_nan=False)
    print(json.dumps(experiment['comparison']))
