"""Offline comparison on already selected detections. Never alters a track or labels."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
from combine import source_key

# DeepHockeyVision model_registry.RELEASE_COPIES, inference checkpoint only
RELEASE_SHA256 = '7e796fd4210ae01ae3feacca7c129807819b08dbc5531e76cd24c244fdf65d70'


def compare(result, scores, cutoff=.79):
    if not 0 < cutoff <= 1:
        raise ValueError('Invalid exploratory cutoff')
    points = {p['frame']:p for p in result['points'] if p.get('source')=='detector'}
    if set(scores)!=set(points):
        raise ValueError('Expected one score per detector box')
    target = int(result['number'])
    if not 1<=target<=99:
        raise ValueError('The published NHL reader masks zero')
    prior = set(result['ocr_frames']) & points.keys()
    hits, conflicts = [], []
    for f in sorted(scores):
        n, score = scores[f]
        if not (1<=n<=99 and 0<=score<=1):
            raise ValueError('Invalid prediction')
        if score<cutoff:
            continue
        if n==target:
            hits.append(f)
        else:
            conflicts.append(dict(frame=f, number=n, score=round(score,4), prior_read=f in prior))
    return dict(video=result['video'],number=target,fps=result['fps'],detector_boxes=len(points),
                cutoff=cutoff,prior_frames=sorted(prior),reader_frames=hits,
                additional_frames=sorted(set(hits)-prior),shared_frames=sorted(set(hits)&prior),
                competing_reads=conflicts,scope='Selected crops only. No independent identity labels or coverage estimate.')


def probe(video, result, weights):
    if result['source_key']!=source_key(video) or result['size']!=video.stat().st_size:
        raise ValueError('Wrong source video')
    if hashlib.sha256(weights.read_bytes()).hexdigest()!=RELEASE_SHA256:
        raise ValueError('Expected the public DeepHockeyVision-Numbers 1.1.0 release')
    import torch
    from deephockeyvision.identity.number_reader import load_reader, predict, prepare
    reader = load_reader(str(weights), device='cpu')
    boxes = {p['frame']:p['box'] for p in result['points'] if p.get('source')=='detector'}
    scores, batch = {}, []
    cap = cv2.VideoCapture(str(video))
    try:
        with torch.inference_mode():
            for i in range(result['frames']):
                ok,frame = cap.read()
                if not ok:
                    raise ValueError('Incomplete clip')
                if i in boxes:
                    h,w = frame.shape[:2]
                    x,y,u,v = [round(a*b) for a,b in zip(boxes[i],(w,h,w,h),strict=True)]
                    if not (0<=x<u<=w and 0<=y<v<=h):
                        raise ValueError('Invalid crop')
                    batch.append((i,prepare(cv2.cvtColor(frame[y:v,x:u],cv2.COLOR_BGR2RGB))))
                if batch and (len(batch)==32 or i==result['frames']-1):
                    numbers, probs = predict(reader,torch.stack([x for _,x in batch]))
                    for (f,_),n,p in zip(batch,numbers,probs,strict=True):
                        scores[f] = (int(n),float(p))
                    batch.clear()
    finally:
        cap.release()
    return compare(result,scores)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('video','result','weights'):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    print(json.dumps(probe(args.video,json.loads(args.result.read_text()),args.weights),indent=2))
