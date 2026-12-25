"""Re-detect players at digit observations and verify nearby footage locally."""
import argparse
from collections import defaultdict
import json
import math
import os
from pathlib import Path

import cv2
import numpy as np

from dense import interval
from evidence import group_windows
from identity import continuous, home, uniform
from jersey import source_metadata


def detect(model, image, center, side=480):
    height,width = image.shape[:2]
    x,y = center
    side = min(side,width,height)
    left = min(max(0,int(x-side/2)),width-side)
    top = min(max(0,int(y-side/2)),height-side)
    crop = image[top:top+side,left:left+side]
    result = model(crop,classes=[0],conf=.25,imgsz=480,device='cpu',verbose=False)[0]
    found = []
    for l,t,r,b in result.boxes.xyxy.int().tolist():
        if l<=1 or t<=1 or r>=side-1 or b>=side-1 or r-l<15 or b-t<45:
            continue
        features = uniform(crop[t:b,l:r])
        found.append((left+(l+r)/2,top+(t+b)/2,r-l,b-t,features))
    return found


def associate(states, digit=None, prior=None):
    candidates = []
    for state in states:
        x,y,w,h,features = state
        if digit is not None:
            dx,dy = digit
            if abs(x-dx)>.48*w or not y-.45*h<=dy<=y+.18*h:
                continue
        elif prior is None or not continuous(prior,state):
            continue
        candidates.append(state)
    if len(candidates)!=1:
        return None
    state = candidates[0]
    if not home(state[-1]) or (prior is not None and not continuous(prior,state)):
        return None
    x,y,w,h,_ = state
    # Reject a nearby torso in a crossing, even when it wears the other colour.
    for other in states:
        if other is state:
            continue
        u,v,a,b,_ = other
        if abs(x-u)<.4*(a+w) and abs(y-v)<.32*(b+h):
            return None
    return state


def point(state, frame, track, meta, source):
    x,y,w,h,features = state
    width,height = meta['width'],meta['height']
    return dict(frame=frame,track_id=track,t=frame/meta['fps'],x=x/width,y=y/height,
                box=[(x-w/2)/width,(y-h/2)/height,(x+w/2)/width,(y+h/2)/height],
                uniform=features,source=source,reads={})


def recover_window(model, frames, digits, meta):
    # Require two distinct OCR events spatially contained in a consistent player.
    track = digits[0]['track_id']
    confirmed = []
    for p in digits:
        if p['evidence']!='ocr':
            continue
        center = p['x']*meta['width'],p['y']*meta['height']
        i = p['frame']
        state = associate(detect(model,frames[i],center),digit=center)
        if state:
            confirmed.append((i,state))
    if len(confirmed)<2:
        return []
    result = {}
    step = max(1,round(meta['fps']*.08))

    def walk(start, state, end, sign):
        i = start
        while sign*(end-i)>0:
            j = i+sign*min(step,abs(end-i))
            nearby = detect(model,frames[j],state[:2])
            new = associate(nearby,prior=state)
            if new is None:
                break
            a = point(state,i,track,meta,'local_detector')
            b = point(new,j,track,meta,'local_detector')
            lo,hi = sorted([i,j])
            between = []
            if hi-lo>1:
                between = interval([frames[k] for k in range(lo,hi+1)],
                                   *sorted([a,b],key=lambda p:p['frame']),meta['fps'])
                if not between:
                    break
            result.update({p['frame']:p for p in between+[b]})
            i,state = j,new

    first, initial = confirmed[0]
    last, final = confirmed[-1]
    result[first] = point(initial,first,track,meta,'local_detector')
    walk(first,initial,last,1)
    if last not in result:
        return []
    for i,state in confirmed:
        p = result[i]
        if math.hypot(p['x']*meta['width']-state[0],p['y']*meta['height']-state[1])>.2*state[3]:
            return []
        result[i] = point(state,i,track,meta,'digit_and_detector')
    walk(first,initial,min(frames),-1)
    walk(last,final,max(frames),1)
    return list(result.values())


def chunks(anchors, fps):
    """Bound decoded memory and share the last anchor between windows."""
    start = 0
    while start+1<len(anchors):
        end = start+1
        if not 0<anchors[end]['frame']-anchors[start]['frame']<=.8*fps:
            start += 1
            continue
        while end+1<len(anchors) and anchors[end+1]['frame']-anchors[start]['frame']<=.8*fps:
            end += 1
        yield anchors[start:end+1]
        start = end


def recover(video, digits, model):
    if digits.get('method')!='blue_white_19' or digits.get('number')!='19':
        raise ValueError('Expected digit reader observations for white 19')
    cap = cv2.VideoCapture(str(video))
    output = defaultdict(list)
    try:
        meta = source_metadata(video,int(cap.get(3)),int(cap.get(4)))
        if (any(meta[k]!=digits[k] for k in meta) or not math.isclose(cap.get(5),digits['fps'])
                or int(cap.get(7))!=digits['frames']):
            raise ValueError('Source mismatch')
        tracks = defaultdict(list)
        for p in digits['points']:
            tracks[p['track_id']].append(p)
        margin = int(.6*digits['fps'])
        for group in tracks.values():
            # Split long OCR runs into overlapping local verification windows.
            anchors = [p for p in group if p['evidence']=='ocr']
            for subset in chunks(anchors,digits["fps"]):
                a,b = subset[0],subset[-1]
                start = max(0,a['frame']-margin)
                stop = min(digits['frames'],b['frame']+margin+1)
                if not cap.set(cv2.CAP_PROP_POS_FRAMES,start):
                    raise ValueError('Could not seek')
                frames = {}
                for i in range(start,stop):
                    ok,im = cap.read()
                    if not ok or int(cap.get(1))!=i+1:
                        raise ValueError('Frame mismatch')
                    frames[i] = im
                # A rejected endpoint need not invalidate another verified pair.
                # Never join across pairs at disagreeing locations.
                for first,last in zip(subset,subset[1:]):
                    for p in recover_window(model,frames,[first,last],digits):
                        output[p['frame']].append(p)
    finally:
        cap.release()
    points = []
    for i,items in sorted(output.items()):
        best = min(items,key=lambda p:['digit_and_detector','local_detector','bidirectional_flow'].index(p['source']))
        if any(abs(p['x']-best['x'])>.25*(best['box'][2]-best['box'][0]) or
               abs(p['y']-best['y'])>.18*(best['box'][3]-best['box'][1]) for p in items):
            continue
        points.append(best)
    return dict(digits,video=video.name,points=points,method='white_blue_v1',reader='local_digit_recovery',
                coordinate='box_center',windows=group_windows(points,1),stride=1,
                ambiguous_frames=digits['ambiguous_frames']+len(output)-len(points),
                status='candidate_review_required' if points else 'unresolved',
                coverage_of_sampled_frames=len(points)/digits['frames'])


if __name__=='__main__':
    from ultralytics import YOLO
    parser = argparse.ArgumentParser()
    for name in ('video','digits','weights','output'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    result = recover(args.video,json.loads(args.digits.read_text()),YOLO(args.weights))
    with args.output.open('x') as handle:
        json.dump(result,handle,allow_nan=False)
