"""Audit individual highlight identities separately from spatial agreement."""
import argparse
import json
import hashlib
import math
from pathlib import Path

from evaluate import score


def prediction_digest(result):
    return hashlib.sha256(json.dumps(result,sort_keys=True,allow_nan=False).encode()).hexdigest()


def interruptions(result, labels=None):
    """Half-open intervals. Without labels only measure marker absence."""
    fps = result['fps']
    if not math.isfinite(fps) or fps <= 0 or result['stride'] != 1:
        raise ValueError('Timing requires exhaustive frames and a positive finite frame rate')
    marked = {p['frame'] for p in result['points']}
    gaps = []
    for frame in range(result['frames']):
        key = str(frame)
        if labels is None:
            if frame in marked:
                continue
            reason = 'unmarked'
        else:
            reason = labels['identities'].get(key, 'unmarked')
            if labels['targets'][key] is None or reason == 'target':
                continue
        if not gaps or gaps[-1]['end_frame_exclusive'] != frame:
            gaps.append(dict(start_frame=frame, start_seconds=frame/fps, counts={}))
        gap = gaps[-1]
        counts = gap['counts']
        counts[reason] = counts.get(reason, 0) + 1
        gap.update(end_frame_exclusive=frame+1, end_seconds=(frame+1)/fps,
                   duration_seconds=(frame+1-gap['start_frame'])/fps)
    return dict(scope='visible_without_correct_identity' if labels else 'marker_absence_only',
                longest_seconds=max((g['duration_seconds'] for g in gaps), default=0),
                intervals=gaps)


def marker_support(result, labels=None):
    """Describe evidence within uninterrupted runs. Never infer identity from OCR."""
    from bisect import bisect_left
    if result['stride'] != 1 or not math.isfinite(result['fps']) or result['fps'] <= 0:
        raise ValueError('Expected an exhaustive timeline with positive fps')
    reads = set(result.get('ocr_frames', []))
    cuts = set(result.get('cut_frames', []))
    groups = {}
    run = []

    def finish():
        anchors = [p['frame'] for p in run if p['frame'] in reads
                   and p.get('source') in ('detector', 'zoom_detector')]
        for p in run:
            frame = p['frame']
            i = bisect_left(anchors, frame)
            distance = min((abs(frame-f) for f in anchors[max(0,i-1):i+1]), default=None)
            if distance is None:
                name = 'no_read_in_run'
            elif distance == 0:
                name = 'read_frame'
            elif distance <= result['fps']:
                name = 'within_one_second'
            else:
                name = 'over_one_second'
            row = groups.setdefault(name, dict(markers=0, sources={}))
            row['markers'] += 1
            source = p.get('source', 'unknown')
            row['sources'][source] = row['sources'].get(source, 0)+1
            if labels is not None:
                counts = row.setdefault('identities', {})
                decision = labels['identities'][str(frame)]
                counts[decision] = counts.get(decision, 0)+1
                row['precision'] = counts.get('target', 0)/row['markers']

    for point in sorted(result['points'], key=lambda p:p['frame']):
        if run and (point['frame'] != run[-1]['frame']+1 or point['frame'] in cuts
                    or point.get('track_id') != run[-1].get('track_id')):
            finish()
            run = []
        run.append(point)
    finish()
    return groups


def audit(result, labels):
    # Older manual exports predate the lock and sample-stride fields.
    if labels.get('locked', True) is not True:
        raise ValueError('Visibility review is not locked')
    if 'stride' in labels and (type(labels['stride']) is not int or labels['stride']!=result['stride']):
        raise ValueError('Review is for a different sample stride')
    if result.get('colour','white') != labels.get('colour','white'):
        raise ValueError('Review is for a different jersey colour')
    source = result.get('source_key') or result.get('sha256')
    if source and labels.get('source_key') != source:
        raise ValueError('Review is for a different source')
    geometry = score(result,labels)
    if not labels.get('reviewer','').strip() or labels.get('manual') is not True:
        raise ValueError('Independent manual review required')
    digest = prediction_digest(result)
    if labels.get('prediction_sha256') != digest:
        raise ValueError('Identity decisions must refer to this exact run')
    predictions = {str(p['frame']):p for p in result['points']}
    decisions = labels['identities']
    if decisions.keys()!=predictions.keys():
        raise ValueError('Review every highlight, including absences')
    errors = []
    switches = []
    returns = []
    last = None
    for key in sorted(predictions,key=int):
        identity = decisions[key]
        if identity not in ('target','opponent','teammate','other','uncertain'):
            raise ValueError('Invalid identity')
        if identity=='target':
            box = labels['targets'][key]
            p = predictions[key]
            if not box or not (box[0]<=p['x']<=box[2] and box[1]<=p['y']<=box[3]):
                raise ValueError('Reconcile target decision with ground truth')
        else:
            errors.append([int(key),identity])
        if last and int(key)-last[0]==result['stride'] and last[1]=='target' and identity in ('opponent','teammate'):
            switches.append(int(key))
        # Score the first marker after a break separately from adjacent switches.
        if last and last[1]=='target' and int(key)-last[0]>result['stride']:
            returns.append(dict(previous_frame=last[0], frame=int(key),
                                seconds=int(key)/result['fps'], identity=identity,
                                visible=labels['targets'][key] is not None,
                                skipped_samples=(int(key)-last[0])//result['stride']-1))
        last = int(key),identity
    hits = len(predictions)-len(errors)
    return dict(visible=geometry['visible'],correct=hits,highlights=len(predictions),
                precision=hits/len(predictions) if predictions else None,
                coverage=hits/geometry['visible'] if geometry['visible'] else None,
                interruptions=interruptions(result, labels) if result['stride']==1 else None,
                marker_support=marker_support(result, labels) if result["stride"]==1 else None,
                returns_after_gap=returns, errors=errors,switches_from_target=switches,stride=result['stride'])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('result',type=Path)
    parser.add_argument('labels',type=Path,nargs='?')
    parser.add_argument('--marker-support', action='store_true',
                        help='Count highlights by proximity to a jersey read, without scoring identity')
    parser.add_argument('--marker-gaps', action='store_true',
                        help='Show unmarked intervals without inferring visibility')
    args = parser.parse_args()
    if args.marker_support and (args.labels or args.marker_gaps):
        parser.error('Use --marker-support alone with the candidate result')
    if args.marker_gaps and args.labels:
        parser.error('Omit labels for raw marker gaps')
    result = json.loads(args.result.read_text())
    if args.marker_support:
        print(json.dumps(marker_support(result), indent=2))
    elif args.marker_gaps:
        print(json.dumps(interruptions(result),indent=2))
    elif args.labels:
        print(json.dumps(audit(result,json.loads(args.labels.read_text())),indent=2))
    else:
        print(prediction_digest(result))
