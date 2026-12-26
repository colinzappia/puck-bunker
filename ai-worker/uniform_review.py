"""Development-only postfilter for Ottawa white helmets, jerseys and red trim.

This is a team/role veto. It cannot establish a number or fill missing frames.
Thresholds were tuned on Ottawa and must not be used to grade unseen teams.
"""
from collections import defaultdict
import cv2
import numpy as np


def features(crop):
    image = cv2.resize(crop,(64,112))
    hue,sat,val = cv2.split(cv2.cvtColor(image,cv2.COLOR_BGR2HSV))
    white = (sat<65)&(val>=125)
    red = (sat>90)&((hue>145)|(hue<12))&(val<185)
    return [white[:19,20:44].mean(),white[19:46,12:52].mean(),
            red[19:46,12:52].mean(),red[53:72,12:52].mean(),
            red[77:106].mean()]


def consistent(samples):
    if len(samples)<5:
        return False
    helmet,torso,trim,waist,socks = np.median(samples,axis=0)
    return bool(helmet>=.55 and torso-trim>=.20 and waist>=.15 and socks>=.025)


def filter_tracks(marks, get_crop):
    tracks = defaultdict(list)
    for frame,track,_ in marks:
        tracks[track].append(frame)
    from candidate_reel import windows
    allowed = set()
    for frames in tracks.values():
        if len(frames)<24:
            continue
        samples = [features(get_crop(f)) for f in frames]
        if not consistent(samples):
            continue
        # Withhold local changes of uniform even on a supported track.
        local = []
        for i,f in enumerate(frames):
            nearby = [samples[j] for j in range(max(i-12,0),min(i+13,len(frames)))
                      if abs(frames[j]-f)<=12]
            if consistent(nearby):
                local.append(f)
        # Brief fragments after a loss of support can be a different player.
        for group in windows(local,frames[-1]+1):
            if len(group['samples'])>=24:
                allowed.update(group['samples'])
    return allowed


def restrict(video, marks, points):
    cap = cv2.VideoCapture(str(video))
    def crop(f):
        pos = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
        if pos>f or f-pos>30:
            if not cap.set(cv2.CAP_PROP_POS_FRAMES,f):
                raise ValueError('Seek failed')
        else:
            for _ in range(f-pos):
                if not cap.grab():
                    raise ValueError('Truncated source')
        ok,image=cap.read()
        if not ok or int(cap.get(cv2.CAP_PROP_POS_FRAMES))!=f+1:
            raise ValueError('Source frame mismatch')
        l,t,r,b = points[f]
        return image[t:b,l:r]
    try:
        keep = filter_tracks(marks,crop)
        return {f:box for f,box in points.items() if f in keep}
    finally:
        cap.release()
