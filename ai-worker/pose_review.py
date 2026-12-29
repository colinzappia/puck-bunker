"""Offline crop consistency check for projected leg positions on candidate tracks."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from combine import source_key
from rink import knee_angles


MODEL_SHA256 = '9d89c599319a18fb7d2e28451a883476164543182bafca5f09eb2cf767ed2f3f'


def estimate(net, image, box, padding):
    x,y,u,v = box
    side = max(u-x,v-y)*padding
    scale = 256/side
    transform = np.array([[scale,0,128-scale*(x+u)/2],[0,scale,128-scale*(y+v)/2]])
    crop = cv2.warpAffine(image,transform,(256,256))
    tensor = cv2.cvtColor(crop,cv2.COLOR_BGR2RGB)[None].astype(np.float32)/255
    raw,score = net.run(['Identity','Identity_1'],{'input_1':tensor})
    if not .8<=float(score.item())<=1 or not np.isfinite(raw).all():
        return None
    joints = raw.reshape(39,5)[23:29]
    pose = np.zeros((17,3))
    pose[11:,:2] = (joints[:,:2]-transform[:,2])/scale
    pose[11:,2] = 1/(1+np.exp(-np.clip(joints[:,3:].min(axis=1),-50,50)))
    return pose


def stable_legs(a,b,box):
    if a is None or b is None:
        return {}
    first,second = knee_angles(a),knee_angles(b)
    x,y,u,v = box
    h = v-y
    result = {}
    for side,k in [('left',11),('right',12)]:
        if side not in first or side not in second or abs(first[side]-second[side])>10:
            continue
        p,q = a[k::2,:2],b[k::2,:2]
        if (np.linalg.norm(p-q,axis=1).max()>.05*h or
                any((leg<[x,y]).any() or (leg>[u,v]).any() or
                    np.linalg.norm(np.diff(leg,axis=0),axis=1).min()<.09*h or
                    leg[2,1]-leg[0,1]<.15*h for leg in (p,q))):
            continue
        result[side]=dict(projected_angle_deg=round(first[side],1),
                          crop_difference_deg=round(abs(first[side]-second[side]),1),
                          hip_knee_ankle_px=p.round(1).tolist())
    return result


def scan(video, tracking, weights):
    import onnxruntime as rt
    if tracking['source_key']!=source_key(video):
        raise ValueError('Video does not match tracking')
    model = weights.read_bytes()
    if hashlib.sha256(model).hexdigest()!=MODEL_SHA256:
        raise ValueError('Expected OpenCV Zoo MediaPipe Pose 2023mar')
    opts=rt.SessionOptions()
    opts.intra_op_num_threads=1
    net=rt.InferenceSession(model,opts,providers=['CPUExecutionProvider'])
    cap=cv2.VideoCapture(str(video))
    rows=[]
    tested=0
    try:
        w,h=tracking['width'],tracking['height']
        if (cap.get(3)!=w or cap.get(4)!=h or abs(cap.get(5)-tracking['fps'])>.001
                or cap.get(7)!=tracking['frames']):
            raise ValueError('Mismatched timeline')
        pos=0
        for point in tracking['points']:
            if point.get('source')!='detector' or point.get('track_id') is None:
                continue
            i=point['frame']
            if type(i)!=int or not pos<=i<tracking['frames']:
                raise ValueError('Invalid detector frame')
            box=np.asarray(point['box'])*[w,h,w,h]
            x,y,u,v=box
            if not (0<x<u<w and 0<y<v<h and v-y>=72 and u-x<=v-y):
                continue
            while pos<=i:
                if not cap.grab():
                    raise ValueError('Incomplete video')
                pos+=1
            ok,image=cap.retrieve()
            if not ok:
                raise ValueError('Decode failed')
            tested+=1
            legs=stable_legs(estimate(net,image,box,1.25),estimate(net,image,box,1.45),box)
            if legs:
                rows.append(dict(frame=i,seconds=i/tracking['fps'],track_id=point['track_id'],legs=legs))
    finally:
        cap.release()
    return dict(source_key=tracking['source_key'],number=tracking['number'],tested=tested,
                samples=rows,warning='Unverified candidate identity and projected 2D pose. Crop agreement cannot establish skating mechanics or efficiency.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('video','tracking','weights'):
        parser.add_argument(field,type=Path)
    args=parser.parse_args()
    print(json.dumps(scan(args.video,json.loads(args.tracking.read_text()),args.weights),allow_nan=False))
