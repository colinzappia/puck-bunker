"""Offline proposals between two reviewed views of the same ice markings."""
import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np

from combine import source_key


def follow(images, points):
    """Follow measured landmark pixels only. Drop a point permanently on failure."""
    h,w = images[0].shape
    path = [points]
    live = np.ones(len(points),dtype=bool)
    for a,b in zip(images,images[1:]):
        moved,ok,err = cv2.calcOpticalFlowPyrLK(a,b,points,None,maxLevel=2)
        back,valid,_ = cv2.calcOpticalFlowPyrLK(b,a,moved,None,maxLevel=2)
        live &= (ok.ravel()==1)&(valid.ravel()==1)&(err.ravel()<15)
        live &= np.linalg.norm(back-points,axis=1)<1
        live &= np.linalg.norm(moved-points,axis=1)<.12*w
        live &= ((moved>=3)&(moved<[w-3,h-3])).all(axis=1)
        if live.sum()<6:
            return None
        path.append(moved)
        points = moved
    return np.array(path),live


def propose(images,left,right):
    """Pairs are [normalized image point, rink point in metres]."""
    if len(images)<3 or any(im.shape!=images[0].shape for im in images):
        return {}
    h,w = images[0].shape
    scale = np.array([w,h],np.float32)
    def indexed(pairs):
        items = {tuple(ice):xy for xy,ice in pairs}
        if len(items)!=len(pairs):
            raise ValueError('Duplicate ice landmark')
        return items
    a,b = indexed(left),indexed(right)
    keys = sorted(a.keys()&b.keys())
    if len(keys)<6:
        return {}
    ice = np.asarray(keys,np.float32)
    if ice.shape!=(len(keys),2) or not np.isfinite(ice).all():
        raise ValueError('Invalid rink landmarks')
    def pixels(view):
        xy = np.array([view[key] for key in keys],np.float32)
        if xy.shape!=ice.shape or not ((xy>=0)&(xy<=1)).all():
            raise ValueError('Expected normalized landmarks')
        return xy*scale
    ahead = follow(images,pixels(a))
    backwards = follow(images[::-1],pixels(b))
    if ahead is None or backwards is None:
        return {}
    forward,reverse = ahead[0],backwards[0][::-1]
    keep = ahead[1]&backwards[1]&(np.linalg.norm(forward-reverse,axis=2).max(axis=0)<=2)
    if keep.sum()<6:
        return {}
    output = {}
    for i,xy in enumerate((forward[:,keep]+reverse[:,keep])/(2*scale)):
        xy = np.ascontiguousarray(xy,dtype=np.float32)
        if cv2.contourArea(cv2.convexHull(xy))<.05:
            return {}
        target = ice[keep]
        matrix,_ = cv2.findHomography(xy,target,0)
        if matrix is None or not np.isfinite(matrix).all() or np.linalg.matrix_rank(matrix)<3:
            return {}
        depth = xy @ matrix[2,:2]+matrix[2,2]
        if not ((depth>1e-8).all() or (depth< -1e-8).all()):
            return {}
        projected = cv2.perspectiveTransform(xy[:,None,:],matrix)[:,0]
        error = float(np.linalg.norm(projected-target,axis=1).max())
        if not math.isfinite(error) or error>.5:
            return {}
        if 0<i<len(images)-1:
            output[i] = dict(verified=False,image_to_ice=matrix.tolist(),
                             landmarks=int(keep.sum()),max_fit_error_m=error)
    return output


def proposals(video,result,anchors):
    key = source_key(video)
    if result.get('source_key')!=key or anchors.get('source_key')!=key:
        raise ValueError('Source mismatch')
    fps = result['fps']
    cuts = set(result.get('cut_frames',[]))
    views = {int(f):s['landmarks'] for f,s in anchors['samples'].items() if s.get('verified') is True}
    indices = sorted(views)
    cap = cv2.VideoCapture(str(video))
    output = {}
    try:
        if not math.isclose(cap.get(5),fps) or cap.get(7)!=result['frames']:
            raise ValueError('Timeline mismatch')
        for a,b in zip(indices,indices[1:]):
            if a<0 or b>=result['frames']:
                raise ValueError('Anchor outside source')
            if not 2<=b-a<=min(30,fps) or any(a<c<=b for c in cuts):
                continue
            if not cap.set(cv2.CAP_PROP_POS_FRAMES,a):
                raise ValueError('Cannot seek')
            frames = []
            for i in range(a,b+1):
                ok,frame = cap.read()
                if not ok or cap.get(1)!=i+1:
                    raise ValueError('Frame mismatch')
                frames.append(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY))
            for offset,row in propose(frames,views[a],views[b]).items():
                output[str(a+offset)] = dict(row,anchor_frames=[a,b])
    finally:
        cap.release()
    return dict(source_key=key,samples=output)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('video','result','anchors'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    print(json.dumps(proposals(args.video,json.loads(args.result.read_text()),
                               json.loads(args.anchors.read_text())),allow_nan=False))
