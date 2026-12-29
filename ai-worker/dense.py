"""Verify intermediate frames by bidirectional torso motion between supported observations."""
import argparse
import json
import math
import os
from pathlib import Path

import cv2
import numpy as np

from evidence import group_windows
from identity import home, uniform


def follow(images, box):
    """Follow textured torso points. Reject unstable flow or abrupt changes."""
    l,t,r,b = box
    w,h = r-l,b-t
    mask = np.zeros_like(images[0])
    mask[int(t+.12*h):int(t+.56*h), int(l+.15*w):int(r-.15*w)] = 255
    pts = cv2.goodFeaturesToTrack(images[0],60,.01,3,mask=mask)
    if pts is None or len(pts)<6:
        return None
    path = [np.array(box,dtype=float)]
    for prev,cur in zip(images,images[1:]):
        moved,ok,err = cv2.calcOpticalFlowPyrLK(prev,cur,pts,None)
        back,valid,_ = cv2.calcOpticalFlowPyrLK(cur,prev,moved,None)
        keep = ((ok & valid).ravel().astype(bool) & (err.ravel()<25)
                & (np.linalg.norm((back-pts)[:,0],axis=1)<1.5))
        if keep.sum()<max(5,len(pts)*.6):
            return None
        delta = (moved-pts)[keep,0]
        shift = np.median(delta,axis=0)
        stable = np.linalg.norm(delta-shift,axis=1)<max(3,h*.04)
        if stable.sum()<max(5,len(delta)*.6) or np.linalg.norm(shift)>h*.25:
            return None
        pts = moved[keep][stable]
        path.append(path[-1]+np.tile(shift,2))
    return np.array(path)


def held_frames(frames, first, last, fps):
    """Recognize repeated broadcast frames between adjacent detections."""
    if (first.get('source')!='detector' or last.get('source')!='detector'
            or len(frames)-1 > .125*fps):
        return []
    h,w = frames[0].shape[:2]
    x,y,u,v = np.rint(np.array(first['box'])*[w,h,w,h]).astype(int)
    if x<0 or y<0 or u>w or v>h or u-x<12 or v-y<40:
        return []
    from broadcast import uniform as broadcast_uniform
    original = frames[0][y:v,x:u]
    if original.std()<18:
        return []
    points = []
    for j,frame in enumerate(frames[1:-1],1):
        crop = frame[y:v,x:u]
        diff = cv2.absdiff(original,crop)
        if (diff.mean()>.5 or np.mean(diff>8)>.01
                or max(cv2.mean(cv2.absdiff(frame,frames[0]))[:3])>1):
            return []
        white,dark = broadcast_uniform(crop)
        if white<.105 or dark>.72:
            return []
        i = first['frame']+j
        points.append(dict(frame=i,t=i/fps,x=first['x'],y=first['y'],box=first['box'],
                           track_id=first['track_id'],uniform=[white,dark],reads={},
                           source='repeated_frame',endpoints=[first['frame'],last['frame']]))
    return points


def interval(frames, first, last, fps, broadcast=False, maroon=False):
    """All or nothing. No extrapolation beyond the two identity observations."""
    if (first['track_id']!=last['track_id'] or len(frames)<3 or len(frames)-1>.25*fps
            or last['frame']-first['frame'] != len(frames)-1):
        return []
    if broadcast and not maroon:
        held = held_frames(frames,first,last,fps)
        if held:
            return held
    height,width = frames[0].shape[:2]
    scale = np.array([width,height,width,height])
    boxes = np.array([first['box'],last['box']])*scale
    gray = [cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in frames]
    ahead = follow(gray,boxes[0])
    back = follow(gray[::-1],boxes[1])
    if ahead is None or back is None:
        return []
    back = back[::-1]
    difference = ahead-back
    errors = np.linalg.norm((difference[:,:2]+difference[:,2:])/2,axis=1)
    if errors.max()>.15*min(boxes[:,3]-boxes[:,1]):
        return []
    points = []
    for j,frame in enumerate(frames[1:-1],1):
        weight = j/(len(frames)-1)
        rect = (1-weight)*ahead[j]+weight*back[j]
        if (rect<0).any() or (rect>scale).any():
            return []
        x,y,u,v = rect.astype(int)
        if u-x<12 or v-y<40:
            return []
        if maroon:
            from maroon import uniform as maroon_uniform
            features = maroon_uniform(frame[y:v,x:u])
            accepted = features[0]>=.25
        elif broadcast:
            from broadcast import uniform as broadcast_uniform
            features = broadcast_uniform(frame[y:v,x:u])
            accepted = features[0]>=.105 and features[1]<=.72
        else:
            features = uniform(frame[y:v,x:u])
            accepted = home(features)
        if not accepted:
            return []
        i = first['frame']+j
        l,t,r,b = (rect/scale).tolist()
        points.append(dict(frame=i,t=i/fps,x=(l+r)/2,y=(t+b)/2,box=[l,t,r,b],
            track_id=first['track_id'],uniform=features,reads={},source='bidirectional_flow',
            endpoints=[first['frame'],last['frame']],disagreement_px=float(errors[j])))
    return points


def refine(video, result):
    stride = result['stride']
    if (result['method'] not in ('white_blue_v1','broadcast_white_v2','broadcast_maroon_v1') or video.name!=result['video']
            or video.stat().st_size!=result['size'] or stride<2 or stride>min(30,.25*result['fps'])):
        raise ValueError('Require matching guarded source at 4 Hz or higher, stride 2 to 30')
    source = cv2.VideoCapture(str(video))
    output = []
    previous = None
    cached = None
    try:
        if (not math.isclose(source.get(cv2.CAP_PROP_FPS),result['fps'])
                or source.get(3)!=result['width'] or source.get(4)!=result['height']):
            raise ValueError('Source metadata mismatch')
        for p in result['points']:
            i = p['frame']
            if i%stride or not 0<=i<result['frames'] or (previous and i<=previous['frame']):
                raise ValueError('Invalid timeline')
            if previous and i-previous['frame']==stride and previous['track_id']==p['track_id']:
                start = previous['frame']
                if cached is not None and cached[0] == start:
                    frames = [cached[1]]
                    start += 1
                else:
                    if not source.set(cv2.CAP_PROP_POS_FRAMES,start):
                        raise ValueError('Source cannot seek')
                    frames = []
                for index in range(start,i+1):
                    ok,frame = source.read()
                    if not ok or int(source.get(cv2.CAP_PROP_POS_FRAMES))!=index+1:
                        raise ValueError('Source frame mismatch')
                    frames.append(frame)
                cached = (i,frames[-1])
                output.extend(interval(frames,previous,p,result['fps'],result['method']=='broadcast_white_v2',
                                       maroon=result['method']=='broadcast_maroon_v1'))
            kind = p.get('source')
            output.append(dict(p,source=kind if kind in ('zoom_detector','bidirectional_gap') else 'detector'))
            previous = p
    finally:
        source.release()
    return dict(result,points=output,stride=1,detector_stride=stride,
                windows=group_windows(output,1),coverage_of_sampled_frames=len(output)/result['frames'])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    for arg in ('video','result','output'):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    data = refine(args.video,json.loads(args.result.read_text()))
    with args.output.open('x') as handle:
        json.dump(data,handle,allow_nan=False)
