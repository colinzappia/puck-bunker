"""Offline puck proposals on open ice, with no possession or event attribution."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from combine import source_key


def candidates(gray, players):
    """Dark, compact objects surrounded by clear ice at 960px frame width."""
    h,w = gray.shape
    contours,_ = cv2.findContours((gray<100).astype(np.uint8),cv2.RETR_EXTERNAL,
                                  cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x,y,a,b = cv2.boundingRect(contour)
        if not (3<=a<=13 and 2<=b<=7 and a>=b and a<=4*b):
            continue
        if y<h*.14 or y+b>=h*.94 or x<8 or x+a>=w-8:
            continue
        if cv2.contourArea(contour)<.25*a*b:
            continue
        cx,cy = x+a/2,y+b/2
        if any(l-4<=cx<=r+4 and t-4<=cy<=bottom+4 for l,t,r,bottom in players):
            continue
        patch = gray[y-5:y+b+5,x-5:x+a+5]
        ring = np.concatenate((patch[:3].ravel(),patch[-3:].ravel(),
                               patch[:, :3].ravel(),patch[:, -3:].ravel()))
        if ring.mean()<153 or ring.min()<110 or gray[y:y+b,x:x+a].min()>73:
            continue
        yield (cx,cy)


def near_line(gray, point):
    """Reject likely glass fasteners and blades aligned with a long edge."""
    x,y = map(round,point)
    patch = gray[y-28:y+28,x-28:x+28]
    if patch.shape!=(56,56):
        return True
    lines = cv2.HoughLinesP(cv2.Canny(patch,24,60),1,np.pi/180,12,
                            minLineLength=16,maxLineGap=6)
    if lines is not None:
        for l,t,u,b in lines.reshape(-1,4).astype(float):
            distance = abs((u-l)*(28-t)-(b-t)*(28-l))/np.hypot(u-l,b-t)
            if distance<=4:
                return True
    return False


def triplets(rows, matrices, cuts, fps):
    """Require coherent displacement relative to camera across three detections."""
    for i in range(1,len(rows)-1):
        if i in cuts or i+1 in cuts or matrices[i] is None or matrices[i+1] is None:
            continue
        m,n = np.asarray(matrices[i]),np.asarray(matrices[i+1])
        paths = []
        for a in rows[i-1]:
            start = m@[*a,1]
            for b in rows[i]:
                delta = b-start
                speed = np.linalg.norm(delta)*fps
                if not 65<=speed<=1200:
                    continue
                predicted = n@[*b,1]+n[:,:2]@delta
                for c in rows[i+1]:
                    if np.linalg.norm(c-predicted)<=max(3,.24*speed/fps):
                        paths.append((a,b,c))
        if len(paths)==1:
            yield i,paths[0]


def player_context(path, rows, marks, width, height):
    """Screen-space proximity only. Require three unambiguous detector samples."""
    track = None
    distances = []
    for frame,xy,players in zip(path['frames'],path['positions'],rows,strict=True):
        point = marks.get(frame)
        if (not point or point.get('source')!='detector' or point.get('track_id') is None
                or (track is not None and point['track_id']!=track)):
            return 'unresolved'
        track = point['track_id']
        x,y = np.array(xy)*[width,height]
        target = np.array(point['box'])*[width,height,width,height]
        def distance(box):
            l,t,r,b = box
            return np.hypot(x-(l+r)/2,y-b)
        h = target[3]-target[1]
        if h<height*.06 or target[3]>=height-1:
            return 'unresolved'
        gap = distance(target)
        same = [np.allclose(row[0],target,atol=.5,rtol=0) for row in players]
        if sum(same)!=1:
            return 'unresolved'
        if any(distance(row[0])<=gap+.25*h for row,matched in zip(players,same) if not matched):
            return 'competing_detection'
        distances.append(gap/h)
    if len(distances)==3 and max(distances)<=1.0 and min(distances)<=.65:
        return 'near_candidate_in_image'
    return 'unresolved'


def scan(video, folder):
    result = json.loads((folder/'studio.json').read_text())
    if source_key(video)!=result['source_key']:
        raise ValueError('Wrong source')
    data = json.loads((folder/'detections.json').read_text())
    stride = data['stride']
    if not data.get('transforms') or len(data['transforms'])!=len(data['rows']):
        raise ValueError('Requires camera transforms from continuity mode')
    if any(data[k]!=result[k] for k in ('width','height','frames','fps')) or (
            stride!=result['detector_stride'] or len(data['rows'])!=(data['frames']+stride-1)//stride):
        raise ValueError('Mismatched detector timeline')
    scale = 960/data['width']
    rows,matrices,obstructed = [],[],[]
    cap = cv2.VideoCapture(str(video))
    try:
        for i,players in enumerate(data['rows']):
            if i:
                for _ in range(stride-1):
                    if not cap.grab():
                        raise ValueError('Incomplete video')
            ok,frame = cap.read()
            if not ok:
                raise ValueError('Incomplete video')
            gray = cv2.cvtColor(cv2.resize(frame,(960,round(data['height']*scale))),
                                cv2.COLOR_BGR2GRAY)
            proposals = list(candidates(gray,[np.asarray(p[0])*scale for p in players]))
            # Reject cluttered frames before cubic association.
            rows.append(proposals if len(proposals)<=16 else [])
            obstructed.append({p for p in rows[-1] if near_line(gray,p)})
            mat = data['transforms'][i]
            if mat is not None:
                mat = np.array(mat,dtype=float)
                mat[:,2] *= scale
            matrices.append(mat)
    finally:
        cap.release()
    marks = {p['frame']:p for p in result['points']}
    for i,path in triplets(rows,matrices,set(data['cuts']),data['fps']/stride):
        if path[1] in obstructed[i]:
            continue
        cue = dict(kind='possible_puck',frames=[(i+k)*stride for k in (-1,0,1)],
                   positions=[[round(x/960,6),round(y/gray.shape[0],6)] for x,y in path])
        cue['player_context'] = player_context(cue,data['rows'][i-1:i+2],marks,
                                               data['width'],data['height'])
        yield cue


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('folder',type=Path)
    args = parser.parse_args()
    print(json.dumps(list(scan(args.video,args.folder))))
