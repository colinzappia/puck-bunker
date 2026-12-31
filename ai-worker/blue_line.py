"""Offline broadcast review cues. Image-space line crossings do not establish possession."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from combine import source_key


def blue_line(frame):
    """Find one long blue stripe bordered on both sides by bright ice."""
    b,g,r = cv2.split(cv2.resize(frame, (480,270), interpolation=cv2.INTER_AREA).astype(np.int16))
    mask = (b-r >= 16) & (b-g >= 10) & (r >= 70)
    mask[:40,:175] = False
    lines = cv2.HoughLinesP(mask.astype(np.uint8), 1, np.pi/180, 45,
                             minLineLength=65, maxLineGap=15)
    if lines is None:
        return None
    ice = (r > 145) & (abs(b-r) < 25)
    candidates = []
    for x,y,u,v in lines.reshape(-1,4):
        if abs(v-y)<60 or abs(u-x) > abs(v-y):
            continue
        slope = float(u-x)/(v-y)
        rows = np.arange(270)
        cols = np.rint(x+slope*(rows-y)).astype(int)
        valid = (cols>=13) & (cols<467)
        i,j = rows[valid],cols[valid]
        hits = i[ice[i,j-13] & ice[i,j+13] & mask[i,j]]
        if len(hits)>=60 and hits[-1]-hits[0]>=75:
            candidates.append((len(hits), slope, float(x+slope*(135-y)), hits))
    if not candidates:
        return None
    count,a,c,hits = max(candidates, key=lambda item:item[0])
    for n,m,k,_ in candidates:
        if n>=.65*count and (abs(k-c)>18 or abs(a-m)>.18):
            return None
    return a,c,hits


def crossings(samples, fps):
    previous = None
    missing_line = False
    prior_crossing = last_sample = None
    for sample in samples:
        if sample is None:
            prior_crossing = previous = None
            continue
        f,track,a,c,d = sample
        if prior_crossing and (track!=prior_crossing[0] or not 0<f-last_sample<=.31*fps):
            prior_crossing = None
        last_sample = f
        if a is None:
            # Permit one occluded stripe sample, never an absent player or cut.
            if missing_line or (previous and previous[1]!=track):
                previous = None
            missing_line = True
            continue
        missing_line = False
        if previous:
            start,tid,m,k,offset = previous
            if track!=tid or f-start>.31*fps or abs(a-m)>.15 or abs(c-k)>min(90,400*(f-start)/fps):
                previous = None
            elif d*offset<0 and abs(d)>=6:
                cue = dict(kind="possible_blue_line_crossing", track_id=track,
                           start_frame=start, end_frame=f, seconds=round(f/fps,3),
                           offsets_in_480px_view=[round(offset,1),round(d,1)])
                # A second stripe seen at the opposite angle is a review cue.
                # The camera-relative offsets do not establish puck control.
                if prior_crossing:
                    _,last,slope,side = prior_crossing
                    if (1.2*fps<=f-last<=6*fps and side*d>0 and slope*a<0
                            and min(abs(slope),abs(a))>=.2):
                        cue['previous_crossing_frame'] = last
                prior_crossing = track,f,a,d
                yield cue
        if abs(d)>=6:
            previous = sample


def lamp_position(frame):
    """Small bright red/pink region in the boards band, excluding scoreboard."""
    image = cv2.resize(frame,(960,540))[80:285]
    b,g,r = cv2.split(image.astype(np.int16))
    mask = (r>175)&(r-g>45)&(r-b>18)&(b>80)
    stats = cv2.connectedComponentsWithStats(mask.astype(np.uint8))[2]
    hits = [(x+w/2,y+h/2) for x,y,w,h,n in stats[1:].tolist()
            if 35<=n<=160 and 6<=w<=21 and 4<=h<=15 and n>=.38*w*h]
    return hits[0] if len(hits)==1 else None


def light_onset(history, fps):
    # Require a dark lead-in, then a sustained light despite camera motion.
    dark = int(np.ceil(.6*fps))
    hold = int(np.ceil(.4*fps))
    for i in range(dark,len(history)-hold):
        if any(p is not None for p in history[i-dark:i]):
            continue
        span = history[i:i+hold+1]
        if not all(span):
            continue
        if all(abs(x-u)<=220/fps and abs(y-v)<=70/fps
               for (x,y),(u,v) in zip(span,span[1:])):
            return dict(kind='red_light',start_frame=i,end_frame=i+hold)


def samples(video, data, lights=None):
    if source_key(video)!=data['source_key']:
        raise ValueError("Tracking belongs to another source")
    points = {p['frame']:p for p in data['points']}
    cuts = set(data['cut_frames'])
    cap = cv2.VideoCapture(str(video))
    try:
        if abs(cap.get(cv2.CAP_PROP_FPS)-data['fps'])>.01:
            raise ValueError("Frame rate mismatch")
        for i in range(data['frames']):
            ok,frame = cap.read()
            if not ok:
                raise ValueError("Incomplete source")
            if lights is not None:
                lights.append(False if i in cuts else lamp_position(frame))
            if i % data['detector_stride'] and i not in cuts:
                continue
            p = points.get(i)
            if i in cuts or not p or p.get('source')!='detector':
                yield None
                continue
            line = blue_line(frame)
            if line is not None:
                a,c,hits = line
                y = p['box'][3]*270
                if min(abs(hits-y))<=20:
                    yield i,p['track_id'],a,c,p['x']*480-(c+a*(y-135))
                    continue
            yield i,p["track_id"],None,None,None
    finally:
        cap.release()


def review_cues(video, result):
    """Bound extra decoding to the short clip pilot."""
    if not result.get('points') or result['frames']>30*result['fps']:
        return []
    lights = []
    cues = list(crossings(samples(video,result,lights),result['fps']))
    light = light_onset(lights,result['fps'])
    return ([light] if light else []) + cues


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('tracking',type=Path)
    args = parser.parse_args()
    data = json.loads(args.tracking.read_text())
    print(json.dumps(list(crossings(samples(args.video,data),data['fps']))))
