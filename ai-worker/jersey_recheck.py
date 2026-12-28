"""Offline review proposals for two-digit white jerseys. Never promotes a shape match to OCR."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from broadcast import Numbers
from combine import source_key
from panel_reads import panel_reads
import cv2
import numpy as np


def pairs(crop):
    h,w=crop.shape[:2]
    if h<50 or w<20:return
    gray=cv2.cvtColor(crop[:round(.55*h)],cv2.COLOR_BGR2GRAY)
    lo,hi=np.percentile(gray,[10,85])
    if hi-lo<30:return
    for p in (.25,.4,.55,.7):
        mask=(gray<lo+(hi-lo)*p).astype('uint8')
        contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        digits=[]
        for c in contours:
            x,y,u,v=cv2.boundingRect(c)
            if .1*h<v<.30*h and 1.05*v<u<1.85*v and y>.08*h and y+v<gray.shape[0] and x>0 and x+u<w:
                yield cv2.resize(mask[y:y+v,x:x+u].astype("float32"),(32,20))
            if .1*h<v<.29*h and .35*v<u<1.05*v and y>.08*h and y+v<gray.shape[0] and x>0 and x+u<w:
                digits.append((x,y,u,v,cv2.resize(mask[y:y+v,x:x+u].astype('float32'),(16,20))))
        for x,y,u,v,l in digits:
            for a,b,s,t,r in digits:
                if -.15*v<=a-x-u<.32*v and abs(y-b)<.35*v and .72<t/v<1.35:
                    yield np.hstack((l,r))


def similarity(crop, bank):
    if len(crop)<50 or crop.shape[1]<21 or not bank:
        return 0.
    gray = cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray,(round(gray.shape[1]*110/len(gray)),110))[9:60]
    score = 0.
    for angle in (-24,-12,0,12,24,36):
        transform = cv2.getRotationMatrix2D((gray.shape[1]/2,25),angle,1)
        rotated = cv2.warpAffine(gray,transform,gray.shape[::-1],borderMode=cv2.BORDER_REPLICATE)
        for size in (16,21,26):
            patch = cv2.resize(rotated,None,fx=20/size,fy=20/size).astype('float32')
            if patch.shape[1]>=38:
                for template in bank:
                    score = max(score,float(cv2.matchTemplate(
                        patch,template,cv2.TM_CCOEFF_NORMED).max()))
    return score


def corroborate(events, number, radius):
    # Events contain sample index, similarity, torso white score, OCR and crop.
    for i,score,white,_,_ in events:
        if score<.70 or white<.1:
            continue
        nearby = [e for e in events if abs(e[0]-i)<=radius]
        if any(v>=.8 for _,_,_,reads,_ in nearby for k,v in reads.items()
               if len(k)==2 and k!=number):
            continue
        if not any(j!=i and abs(j-i)<=2 and s>=.70 and w>=.1 for j,s,w,_,_ in nearby):
            continue
        for j,s,_,reads,_ in nearby:
            if s<.70 and reads.get(number,0)>=.8:
                yield i,j,score
                break


def review(video, directory, reader):
    result = json.loads((directory/'studio.json').read_text())
    data = json.loads((directory/'detections.json').read_text())
    if source_key(video)!=result['source_key']:
        raise ValueError('Wrong source')
    number = result['number']
    stride = data['stride']
    if len(number)!=2 or stride<1:
        raise ValueError('Use two-digit white')
    if data["frames"] > 30*data["fps"] or data["width"]>1920 or data["height"]>1080:
        raise ValueError("Short HD research clips only")
    anchors = set(result['ocr_frames'])
    bank, seeds, tracks = [],set(),defaultdict(list)
    cap = cv2.VideoCapture(str(video))
    shot = 0
    try:
        for i,row in enumerate(data['rows']):
            if i:
                for _ in range(stride-1):
                    if not cap.grab():
                        raise ValueError('Incomplete clip')
            ok,frame = cap.read()
            if not ok:
                raise ValueError('Incomplete clip')
            if i in data['cuts']:
                shot += 1
            for j,((x,y,u,v),white,dark,reads) in enumerate(row):
                crop = frame[y:v,x:u]
                key = shot,data['tracklets'][i][j]
                if i*stride in anchors and reads.get(number,0)>=.8:
                    if len(bank)<12:
                        for pair in pairs(crop):
                            padded = np.pad(1-pair,((2,2),(3,3)),constant_values=1)
                            bank.append(cv2.GaussianBlur(padded,(5,5),1.2))
                            seeds.add(i)
                    continue
                if len(seeds)>=2 and i>max(seeds)+data['fps']/stride:
                    score = similarity(crop,bank[::3]) if white>=.1 else 0.
                    tracks[key].append((i,score,white,dict(reads),crop.copy()))
    finally:
        cap.release()
    radius = round(data['fps']*.7/stride)
    for (shot,tid),events in tracks.items():
        strong = [i for i,s,_,_,_ in events if s>=.70]
        if len(strong)<2:
            continue
        for i,_,_,reads,crop in events:
            if any(abs(i-j)<=radius for j in strong):
                for word,value in panel_reads(reader,crop).items():
                    reads[word] = max(reads.get(word,0),value)
        for i,j,score in corroborate(events,number,radius):
            yield dict(kind='review_only',frame=i*stride,track=tid,shot=shot,
                       supporting_frame=j*stride,similarity=round(score,3))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('directory',type=Path)
    parser.add_argument('ocr',type=Path)
    args = parser.parse_args()
    print(json.dumps(list(review(args.video,args.directory,Numbers(args.ocr).reader))))


def review_windows(proposals, result):
    marked = {p['frame'] for p in result['points']}
    groups = {}
    for proposal in proposals:
        start,end = sorted((proposal['frame'],proposal['supporting_frame']))
        if start<0 or end>=result['frames'] or any(i in marked for i in range(start,end+1)):
            continue
        key = proposal['shot'],proposal['track']
        if key not in groups:
            groups[key] = dict(start_frame=start,end_frame=end)
        elif start<=groups[key]['end_frame']+result['fps']*.25:
            groups[key]['end_frame'] = max(groups[key]['end_frame'],end)
    return sorted(groups.values(),key=lambda item:item['start_frame'])[:5]
