"""Explicit local-only retry for empty white tracks. No network or model downloads."""
from pathlib import Path
from tempfile import TemporaryDirectory

from reader_evidence import read_scores, supplement
from reader_field import run, RELEASE_SHA256


def recover(video, result, data, weights, *, zoom=None):
    if result['points']:
        return result
    if (result.get('colour','white')!='white' or not 1<=int(result['number'])<=99 or
            result['stride']!=1 or data['stride']!=1 or result['frames']>30*result['fps']):
        return result
    from broadcast import resolve
    # Scan all skaters, including the other team, to catch ambiguous numbers.
    with TemporaryDirectory() as temp:
        path = Path(temp)/'scores.jsonl'
        run(video,result,data,weights,path)
        evidence = read_scores(result,data,path)
    if len(evidence['repeated_detections'])<2:
        return result
    retry = resolve(video,supplement(data,evidence),result['number'],zoom=zoom)
    if retry['source_key']!=result['source_key']:
        raise ValueError('Source changed during recovery')
    # The repeated reads must survive assignment on the same uninterrupted segment.
    by_frame = {p['frame']:p for p in retry['points'] if p.get('source')=='detector'}
    reads = set(retry['ocr_frames'])
    anchors = {}
    for i,k in evidence['repeated_detections']:
        p = by_frame.get(i)
        if i not in reads or not p or p.get('track_id') is None:
            continue
        box = [round(x*s) for x,s in zip(p['box'],(data['width'],data['height'])*2,strict=True)]
        if box==list(data['rows'][i][k][0]):
            anchors.setdefault(p['track_id'],[]).append(i)
    accepted = set()
    for frames in anchors.values():
        for i in frames:
            if any(.15*retry['fps']<=abs(i-j)<=retry['fps'] for j in frames):
                accepted.add(i)
    if not accepted:
        return result
    retry['number_reader'] = dict(model='DeepHockeyVision-Numbers 1.1.0',
                                  sha256=RELEASE_SHA256,frames=sorted(accepted))
    return retry
