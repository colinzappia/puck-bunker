"""Experimental offline review for light looped digits on maroon uniforms."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import cv2
import numpy as np

from broadcast import Detector, Numbers, camera, link_players
from combine import source_key


def uniform(crop):
    h, w = crop.shape[:2]
    b, g, r = cv2.split(crop[int(.13*h):int(.55*h), int(.18*w):int(.82*w)].astype(float))
    cloth = (r>g+10) & (r>b+3) & (r<140) & (g<80)
    return round(float(cloth.mean()), 3), round(float((g>110).mean()), 3)


def panels(crop):
    """Find enclosed dark regions inside light ink, then vary the margins."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    contours, hierarchy = cv2.findContours((gray>135).astype('uint8'),
                                            cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    for j, contour in enumerate(contours):
        x, y, u, v = cv2.boundingRect(contour)
        cx, cy = x+u//2, y+v//2
        if hierarchy[0,j,3]<0 or not (.16*h<cy<.48*h and .18*w<cx<.82*w):
            continue
        if not (4<=u<=.12*h and 4<=v<=.12*h and .6<=u/v<=1.6 and cx>=u):
            continue
        if (gray[cy-v:cy+v,cx-u:cx+u]>135).mean()<.35:
            continue
        if (gray[cy-v:cy+2*v,max(0,cx-2*u):cx+2*u]<90).mean()<.25:
            continue
        patches = []
        for a in (u-1, u):
            for top in (v, v+1):
                for bottom in (2*v-1, 2*v):
                    patch = gray[cy-top:cy+bottom,cx-a:cx+a]
                    small = cv2.resize(255-patch, (30,40), interpolation=cv2.INTER_CUBIC)
                    patches.append(cv2.copyMakeBorder(small,4,4,9,9,0,value=235))
        yield cx, cy, patches


def reads(crop, reader, number):
    result = []
    for cx, cy, patches in panels(crop):
        tensor = np.repeat(np.array(patches)[:,None],3,axis=1).astype('float32')/127.5-1
        scores = []
        for rows in reader.net.run(None,{reader.input:tensor})[0]:
            word, prev, confidence = '', 0, 1.
            for row in rows:
                k = int(row.argmax())
                if k and k!=prev:
                    word += reader.chars[k]
                    confidence = min(confidence,float(row[k]))
                prev = k
            if word==number and confidence>.5:
                scores.append(confidence)
        if len(scores)>=5 and max(scores)>=.85:
            result.append((cx,cy,round(max(scores),4)))
    return result


def confirmed(first, second, height):
    return (len(first)==len(second)==1 and
            np.linalg.norm(np.subtract(first[0][:2],second[0][:2]))<=.1*height)


def uniform_tracks(rows, pans):
    """Break identity support where the reciprocal link loses maroon cloth."""
    tracks = link_players(rows,pans)
    segment = Counter()
    for row,ids in zip(rows,tracks):
        for k,tid in enumerate(ids):
            if row[k][1]<.25:
                segment[tid]+=1
            ids[k]=(tid,segment[tid])
    return tracks


def select(rows, pans, cuts, anchors, number, identities=None):
    """Only follow a unique reciprocal track in the same camera shot."""
    selected = {}
    for start,end in zip([0,*cuts],[*cuts,len(rows)]):
        tracks = uniform_tracks(rows[start:end],pans[start:end])
        support = defaultdict(list)
        conflicts = defaultdict(Counter)
        for i,ids in enumerate(tracks,start):
            for k,tid in enumerate(ids):
                if (i,k) in anchors:
                    support[tid].append(i)
                conflicts[tid].update(word for word,score in rows[i][k][3].items()
                                      if word!=number and score>=.85)
        for i,ids in enumerate(tracks,start):
            matches = [k for k,tid in enumerate(ids)
                       if rows[i][k][1]>=.25 and any(abs(i-j)<=25 for j in support[tid])
                       and max(conflicts[tid].values(),default=0)<2]
            if len(matches)==1:
                selected[i] = matches[0]
                if identities is not None:
                    identities[i] = (start, ids[matches[0]])
    return selected


def two_digit_anchors(rows, pans, cuts, number):
    """Offline candidates only. Repeated OCR can still repeat the same mistake."""
    anchors = {}
    for start, end in zip([0,*cuts], [*cuts,len(rows)]):
        tracks = uniform_tracks(rows[start:end], pans[start:end])
        hits = defaultdict(list)
        for i, ids in enumerate(tracks,start):
            candidates = [(k,reads[number]) for k,(_,cloth,light,reads) in enumerate(rows[i])
                          if cloth>=.42 and light<=.32 and reads.get(number,0)>=.88
                          and not any(w!=number and s>=.85 for w,s in reads.items())]
            if len(candidates)==1:
                k,score = candidates[0]
                hits[ids[k]].append((i,k,score))
        for group in hits.values():
            for j,(i,k,score) in enumerate(group):
                window = [hit for hit in group[j:] if hit[0]-i<=5]
                if len(window)>=3 and window[-1][0]-i>=3:
                    for frame,index,value in window:
                        anchors[frame,index] = [value]
    return anchors


def analyze(video, weights, ocr, number, adjacent=None, device='cpu', progress=None):
    double = len(number)==2 and number.isascii() and number.isdigit()
    if not double and number not in ('0','6','8','9'):
        raise ValueError('Use two digits or one of 0, 6, 8, 9')
    cv2.setNumThreads(2)
    detector, reader = Detector(weights,device), Numbers(ocr,device)
    cap = cv2.VideoCapture(str(video))
    rows, pans, cuts, anchors = [], [], [], {}
    prev = None
    missing = []
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if abs(fps-(5 if adjacent else 30))>.05:
            raise ValueError('Use 30 fps video or 5 fps samples with adjacent source frames')
        stride = 1 if adjacent else 6
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total <= 0:
            raise ValueError('Expected indexed video')
        for index in range(total):
            if progress and index % 150 == 0:
                progress(15 + int(55*index/total))
            if not cap.grab():
                raise ValueError('Truncated video')
            if index%stride:
                if index%stride==1 and pending:
                    ok, neighbor = cap.retrieve()
                    if not ok:
                        raise ValueError('Cannot decode neighboring frame')
                    check_neighbor(neighbor, pending, reader, number, anchors, i)
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError('Cannot decode sample')
            i = len(rows)
            gray = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
            if prev is not None and cv2.absdiff(cv2.resize(prev,(64,36)),cv2.resize(gray,(64,36))).mean()>42:
                cuts.append(i)
            pans.append(camera(prev,gray) if prev is not None else [0,0])
            prev = gray
            row, pending = [], []
            for box in detector(frame):
                x,y,u,v = box
                crop = frame[y:v,x:u]
                score, light = uniform(crop)
                broad = reader(255-crop) if score>.2 else {}
                if not double and score>=.25 and v-y>=50:
                    first = reads(crop,reader.reader,number)
                    if first:
                        pending.append((len(row),box,first,crop))
                row.append([box,score,light,broad])
            rows.append(row)
            if adjacent and pending:
                path = adjacent/f'f{6*i+1}.png'
                if path.is_file():
                    neighbor = cv2.imread(str(path))
                    if neighbor is None or neighbor.shape!=frame.shape:
                        raise ValueError('Invalid neighboring sample')
                    check_neighbor(neighbor,pending,reader,number,anchors,i)
                else:
                    missing.append(i)
        if not rows:
            raise ValueError('No video frames')
    finally:
        cap.release()
    if double:
        anchors = two_digit_anchors(rows,pans,cuts,number)
    identities = {}
    selected = select(rows,pans,cuts,anchors,number,identities)
    segment = 0
    tracks = {}
    for i in selected:
        if identities.get(i-1) != identities[i]:
            segment += 1
        tracks[i] = segment
    return dict(method='maroon_double_pilot' if double else 'maroon_loop_pilot',number=number,team='maroon',source=source_key(video),
                fps=fps/stride,samples=len(rows),missing_neighbors=missing,
                status='candidate_review_required' if selected else 'unresolved',
                cuts=cuts, frames=total, width=frame.shape[1], height=frame.shape[0],
                points=[dict(sample=i,track_id=tracks[i],seconds=i*stride/fps,box=rows[i][k][0],
                             pair_scores=anchors.get((i,k))) for i,k in selected.items()])


def check_neighbor(frame, pending, reader, number, anchors, i):
    for k,(x,y,u,v),first,crop in pending:
        other = frame[y:v,x:u]
        if np.array_equal(crop,other) or uniform(other)[0]<.2:
            continue
        second = reads(other,reader.reader,number)
        if confirmed(first,second,v-y):
            anchors[i,k] = [first[0][2],second[0][2]]


def studio_analysis(video, weights, ocr, number, device='cpu', progress=None):
    """Convert adjacent-frame confirmations to source-bound Studio evidence."""
    from dense import refine
    key = source_key(video)
    raw = analyze(video, weights, ocr, number, device=device, progress=progress)
    w, h = raw['width'], raw['height']
    fps = raw['fps'] * 6
    points, anchors = [], []
    for point in raw['points']:
        frame = point['sample'] * 6
        if point['pair_scores']:
            anchors.append(frame)
        l,t,r,b = (np.array(point['box']) / [w,h,w,h]).tolist()
        points.append(dict(frame=frame, t=frame/fps, x=(l+r)/2, y=(t+b)/2,
                           box=[l,t,r,b], track_id=point['track_id']))
    result = refine(video, dict(method='broadcast_maroon_v1', coordinate='box_center',
        video=video.name, size=video.stat().st_size, source_key=key, number=number,
        colour='maroon', fps=fps, frames=raw['frames'], stride=6, width=w, height=h,
        ocr_frames=anchors, cut_frames=[i*6 for i in raw['cuts']], points=points, status=raw['status']))
    if raw['source'] != key or source_key(video) != key:
        raise ValueError('Source changed during analysis')
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--weights',type=Path,required=True)
    parser.add_argument('--ocr',type=Path,required=True)
    parser.add_argument('--number',required=True)
    parser.add_argument('--adjacent',type=Path)
    print(json.dumps(analyze(**vars(parser.parse_args())),indent=2))
