"""Offline all-player jersey probe. Store scores separately from tracking output."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
from combine import source_key
from reader_probe import RELEASE_SHA256


def provenance(result, data):
    boxes = [[p[0] for p in row] for row in data['rows']]
    return dict(source_key=result['source_key'], weights=RELEASE_SHA256,
                boxes_sha256=hashlib.sha256(json.dumps(boxes,allow_nan=False).encode()).hexdigest())


def validate(result, data):
    if (any(result[k]!=data[k] for k in ('width','height','frames','fps')) or
            data['stride']!=1 or len(data['rows'])!=data['frames']):
        raise ValueError('Expected matching per-frame detections')
    if (not math.isfinite(data['fps']) or data['fps']<=0 or len(data['pans'])!=data['frames']
            or data['cuts']!=sorted(set(data['cuts']))
            or any(type(i)!=int or not 0<i<data['frames'] for i in data['cuts'])):
        raise ValueError('Invalid camera timeline')
    if not data.get('source_key') or data['source_key']!=result['source_key']:
        raise ValueError('Wrong detection source')
    w,h = data['width'],data['height']
    selected = {}
    for p in result['points']:
        if p.get('source')!='detector':
            continue
        box = [round(a*b) for a,b in zip(p['box'],(w,h,w,h),strict=True)]
        i = p['frame']
        if type(i)!=int or not 0<=i<data['frames']:
            raise ValueError('Invalid marker index')
        hits = [k for k,row in enumerate(data['rows'][i]) if list(row[0])==box]
        if len(hits)!=1 or i in selected:
            raise ValueError('Expected one matching candidate detection')
        selected[i] = hits[0]
    return selected


def detections(path):
    data = json.loads(path.read_text())
    manifest = path.with_name('manifest.json')
    if manifest.exists():
        key = json.loads(manifest.read_text())['fingerprints'][0]
        if data.setdefault('source_key',key)!=key:
            raise ValueError('Source and manifest disagree')
    return data


def run(video,result,data,weights,output):
    validate(result,data)
    if source_key(video)!=result['source_key'] or video.stat().st_size!=result['size']:
        raise ValueError('Wrong video')
    if hashlib.sha256(weights.read_bytes()).hexdigest()!=RELEASE_SHA256:
        raise ValueError('Unexpected number reader checkpoint')
    import torch
    from deephockeyvision.identity.number_reader import load_reader, prepare, predict
    model = load_reader(str(weights),device='cpu')
    cap = cv2.VideoCapture(str(video))
    try:
        with output.open('x') as out,torch.inference_mode():
            out.write(json.dumps(provenance(result,data))+"\n")
            batch = []
            def flush():
                if not batch:
                    return
                numbers,scores = predict(model,torch.stack([x for _,_,x in batch]))
                for (i,k,_),n,s in zip(batch,numbers,scores,strict=True):
                    out.write(json.dumps([i,k,int(n),float(s)])+'\n')
                batch.clear()
                out.flush()
            for i,row in enumerate(data['rows']):
                ok,image = cap.read()
                if not ok or image.shape[:2]!=(data['height'],data['width']):
                    raise ValueError('Unexpected video frame')
                for k,(box,*_) in enumerate(row):
                    x,y,u,v = map(int,box)
                    if not 0<=x<u<=data['width'] or not 0<=y<v<=data['height']:
                        raise ValueError('Invalid detection box')
                    batch.append((i,k,prepare(cv2.cvtColor(image[y:v,x:u],cv2.COLOR_BGR2RGB))))
                    if len(batch)==32:
                        flush()
                if i%25==0:
                    print('Reader frame',i,'of',len(data['rows']),flush=True)
            flush()
    finally:
        cap.release()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('video','result','data','weights','output'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    run(args.video,json.loads(args.result.read_text()),detections(args.data),args.weights,args.output)
