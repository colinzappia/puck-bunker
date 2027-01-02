"""Broadcast hockey analysis with YOLOX raw COCO output and PP-OCRv4."""
from collections import Counter, defaultdict
import math
import cv2
import numpy as np


class Detector:
    def __init__(self, path, device='cpu'):
        import onnxruntime as rt
        rt.disable_telemetry_events()
        options = rt.SessionOptions()
        options.intra_op_num_threads = 2
        provider = 'CPUExecutionProvider' if device=='cpu' else 'CUDAExecutionProvider'
        if provider not in rt.get_available_providers():
            raise ValueError('Requested provider unavailable')
        self.net = rt.InferenceSession(str(path), options, providers=[provider])
        if self.net.get_providers()[0]!=provider:
            raise RuntimeError('Provider fallback')
        inp = self.net.get_inputs()[0]
        self.name = inp.name
        _,_,self.h,self.w = inp.shape
        self.grid = np.concatenate([np.array([(x,y,s) for y in range(self.h//s)
                                    for x in range(self.w//s)],np.float32) for s in (8,16,32)])

    def __call__(self, frame):
        h,w = frame.shape[:2]
        ratio = min(self.h/h,self.w/w)
        resized = cv2.resize(frame,(int(w*ratio),int(h*ratio)))
        canvas = np.full((self.h,self.w,3),114,np.float32)
        canvas[:resized.shape[0],:resized.shape[1]] = resized
        rows = self.net.run(None,{self.name:canvas.transpose(2,0,1)[None]})[0][0]
        score = rows[:,4]*rows[:,5]
        mask = score>.12
        rows,grid,score = rows[mask],self.grid[mask],score[mask]
        wh = np.exp(rows[:,2:4])*grid[:,2:]/ratio
        xy = (rows[:,:2]+grid[:,:2])*grid[:,2:]/ratio-wh/2
        keep = cv2.dnn.NMSBoxes(np.column_stack((xy,wh)).tolist(),score.tolist(),.12,.45)
        boxes = []
        for i in keep:
            x,y,u,v = np.rint(np.concatenate((xy[i],xy[i]+wh[i]))).astype(int)
            box = [max(0,int(x)),max(0,int(y)),min(w,int(u)),min(h,int(v))]
            if box[3]-box[1]>=24 and box[2]-box[0]>=10:
                boxes.append(box)
        return boxes


def uniform(crop):
    """Relative white jersey vs dark jersey, independent of OCR and trim hue."""
    h,w = crop.shape[:2]
    hsv = cv2.cvtColor(crop,cv2.COLOR_BGR2HSV)
    torso = hsv[int(.15*h):int(.46*h),int(.23*w):int(.77*w)]
    val = torso[:,:,2]
    white = (val>=108)&(torso[:,:,1]<70)
    # Dark saturated trim can fill a dark team's jersey even when ice is
    # visible within its bounding box. Penalize that contamination.
    colored = (torso[:,:,1]>82)&(val<105)
    return (round(float(white.mean()-.5*colored.mean()),3),round(float((val<85).mean()),3))


class Numbers:
    def __init__(self, path, device='cpu'):
        from jersey import JerseyReader
        self.reader = JerseyReader(path, device)

    def __call__(self, crop):
        h,w = crop.shape[:2]
        if h<40 or w<16:
            return {}
        gray = cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
        output = {}
        patches = []
        for angle in (0, -22, 22):
            mat = cv2.getRotationMatrix2D((w/2,h*.27),angle,1)
            img = cv2.warpAffine(gray,mat,(w,h),borderMode=cv2.BORDER_REPLICATE)
            for left,top,right,bot in ((.15,.1,.9,.46),(.28,.15,.77,.42)):
                patch = img[int(h*top):int(h*bot),int(w*left):int(w*right)]
                patch = cv2.resize(patch,(56,48),interpolation=cv2.INTER_CUBIC)
                patches.append(patch)
        tensor = np.repeat(np.stack(patches)[:,None],3,axis=1).astype('float32')/127.5-1
        for rows in self.reader.net.run(None,{self.reader.input:tensor})[0]:
            word,prev,conf = '',0,1.
            for row in rows:
                k = int(row.argmax())
                if k and k!=prev:
                    word += self.reader.chars[k]
                    conf = min(conf,float(row[k]))
                prev = k
            if word.isascii() and word.isdigit() and len(word)<=2 and conf>=.7:
                output[word] = max(output.get(word,0),round(conf,4))
        return output


def camera(prev, frame, *, affine=False):
    """Robust pan estimate from background corners, excluding score overlays."""
    h,w = frame.shape
    mask = np.zeros_like(prev)
    mask[int(.15*h):int(.95*h)] = 255
    points = cv2.goodFeaturesToTrack(prev,400,.01,12,mask=mask)
    if points is None:
        return None
    dst,valid,_ = cv2.calcOpticalFlowPyrLK(prev,frame,points,None,winSize=(31,31),maxLevel=4)
    ok = valid.ravel()==1
    if ok.sum()<10:
        return None
    matrix,inliers = cv2.estimateAffinePartial2D(points[ok],dst[ok],ransacReprojThreshold=5)
    if matrix is None or inliers.sum()<max(8,.1*ok.sum()):
        return None
    if affine:
        if not np.isfinite(matrix).all() or not .8<=np.linalg.norm(matrix[:,0])<=1.25:
            return None
        return matrix.tolist()
    return (matrix@np.array([w/2,h/2,1])-[w/2,h/2]).tolist()


def center(box):
    x,y,u,v = box
    return np.array([(x+u)/2,(y+v)/2])


def height(box):
    return box[3]-box[1]


def link_players(rows, pans):
    """Associate all detections one-to-one before assigning jersey identities.

    Use reciprocal best matches. Start a fresh track when either end of a
    proposed link has a similarly plausible alternative.
    """
    tracks = []
    serial = 0
    for i, row in enumerate(rows):
        ids = [None]*len(row)
        edges = []
        if i:
            pan = np.array(pans[i] if pans[i] is not None else [0,0])
            for j, (a, wa, da, _) in enumerate(rows[i-1]):
                for k, (b, wb, db, _) in enumerate(row):
                    scale = max(height(a),height(b))
                    change = abs(math.log(height(a)/height(b)))
                    if change > .68 or (min(wa,wb)<-.1 and max(wa,wb)>.16):
                        continue
                    delta = center(b)-center(a)
                    motion = min(np.linalg.norm(delta-pan),np.linalg.norm(delta)+.12*scale)
                    score = motion/scale + .27*change + .16*(abs(wa-wb)+abs(da-db))
                    if score < .96:
                        edges.append((score,j,k))
            for score,j,k in edges:
                if not any((jj==j or kk==k) and (jj,kk)!=(j,k) and cost<score+.12
                           for cost,jj,kk in edges):
                    ids[k] = tracks[-1][j]
        for k, identity in enumerate(ids):
            if identity is None:
                serial += 1
                ids[k] = serial
        tracks.append(ids)
    return tracks


def confirm_panels(rows, pans, cuts, panels):
    """Require separate frames on one track before admitting tight-crop OCR.

    A high confidence pair can establish a number. For lower confidence
    pairs require wide-crop evidence on the same track in separate frames.
    Track IDs are local to a shot and never confer player identity.
    """
    ids = []
    bounds = [0,*cuts,len(rows)]
    for start,end in zip(bounds,bounds[1:]):
        local = link_players(rows[start:end],pans[start:end])
        ids.extend(local)
        broad = defaultdict(set)
        groups = defaultdict(list)
        for i,track_ids in enumerate(local,start):
            for k,tid in enumerate(track_ids):
                for word,score in rows[i][k][3].items():
                    if score>=.79 and rows[i][k][1]>=.03:
                        broad[tid,word].add(i)
                for word,score in panels[i][k].items():
                    if score>=.85:
                        groups[tid,word,rows[i][k][1]<.03].append((i,k,score))
        # Dim panels cannot corroborate a normal read.
        for (tid,word,dim),hits in groups.items():
            for j,(i,k,score) in enumerate(hits):
                neighbors = hits[max(0,j-7):j]+hits[j+1:j+8]
                if any(abs(i-frame)<=7 and (max(score,other)>=.95 or (not dim and len(broad[tid,word])>=2))
                       for frame,_,other in neighbors):
                    reads = rows[i][k][3]
                    reads[word] = max(reads.get(word,0),score)
    return ids


def attach_number(row, number, x, y, score):
    """Associate a localized digit pair with a single white upper torso."""
    candidates = []
    for box, white, dark, reads in row:
        left, top, right, bottom = box
        if white <= .11 or dark > .72:
            continue
        # A patch near the edge can clip the first digit or belong to
        # a second skater. Let later views supply the missing evidence.
        if .30 <= (x-left)/(right-left) <= .70 and .10 <= (y-top)/(bottom-top) <= .55:
            candidates.append(reads)
    if len(candidates) == 1:
        reads = candidates[0]
        reads[number] = max(score, reads.get(number, 0))


def appearance(frame, box):
    """Colour distribution of jersey and pants, not a unique identity."""
    x,y,u,v = box
    crop = frame[y:v,x:u]
    h,w = crop.shape[:2]
    bands = []
    for top,bottom in ((.15,.43),(.48,.68)):
        band = crop[int(top*h):int(bottom*h),int(.25*w):int(.75*w)]
        hsv = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)
        # Split neutral fabric by brightness, coloured trim by hue.
        hue,sat,val = cv2.split(hsv)
        codes = np.where((sat<55)|(val<50),val//64,4+hue//30)
        hist = np.bincount(codes.ravel(),minlength=10)
        bands.extend((hist/hist.sum()).round(4).tolist())
    return bands


def local_motion(matrix, pos, direction, fallback):
    if matrix is None:
        return np.asarray(fallback if fallback is not None else [0,0])*direction
    transform = np.asarray(matrix,dtype=float)
    if direction<0:
        transform = cv2.invertAffineTransform(transform)
    return transform[:,:2]@pos+transform[:,2]-pos


def crossing_rival(matches, rows, tracks, left, first, last, right):
    """A short isolated run borrows a nearby rival's track on ingress and exits on a different skater."""
    if tracks is None or last==first:
        return False
    incoming = tracks[first][matches[first]]
    outgoing = tracks[last][matches[last]]
    def separate(t, tid):
        if tracks[t].count(tid)!=1 or tracks[t][matches[t]]==tid:
            return False
        box = rows[t][matches[t]][0]
        other = rows[t][tracks[t].index(tid)][0]
        scale = height(box)
        return .6*scale<=height(other)<=1.6*scale and np.linalg.norm(center(box)-center(other))<1.4*scale
    if not separate(left,incoming) or not separate(right,outgoing):
        return False
    # Colour while overlapping is unreliable. Check the incoming skater before contact.
    if left<1 or tracks[left-1].count(incoming)!=1:
        return False
    for t in (left-1,left):
        _,white,dark,_ = rows[t][tracks[t].index(incoming)]
        if white>=0 or dark<.55:
            return False
    return True


def suppress_merged_runs(matches, rows, fps, tracks=None):
    """Veto short isolated bursts when two nearby players collapse into one box."""
    ordered = sorted(matches)
    kept = dict(matches)
    for index,left in enumerate(ordered[:-1]):
        first = ordered[index+1]
        if first-left!=2:
            continue
        last = first
        while last+1 in matches:
            last += 1
        right = last+2
        if right not in matches or last-first+1 > .5*fps:
            continue
        if crossing_rival(matches,rows,tracks,left,first,last,right):
            for t in range(first,last+1):
                kept.pop(t,None)
            continue
        if last-first+1 > .3*fps:
            continue
        a,b = (rows[t][matches[t]][0] for t in (left,right))
        # A nearby non-target skater must be visible on both missing samples.
        def contested(t):
            w = (t-left)/(right-left)
            pos = (1-w)*center(a)+w*center(b)
            scale = (1-w)*height(a)+w*height(b)
            return any(white<.1 and dark>.48 and .6*scale<=height(box)<=1.8*scale
                       and np.linalg.norm(center(box)-pos)<1.05*scale
                       for box,white,dark,_ in rows[t])
        if not contested(first-1) or not contested(last+1):
            continue
        area = lambda box: height(box)*(box[2]-box[0])
        normal = max(area(a),area(b))
        if all(area(rows[t][matches[t]][0])>1.65*normal
               for t in range(first,last+1)):
            for t in range(first,last+1):
                del kept[t]
    return kept


def identity_guard(matches, reads, rows, pans, transforms, features, number, fps, blocked=()):
    """Reacquire only between two verified runs. Never fill an unseen position.

    Check a short break in both directions. A rival skater close to the
    projected path vetoes the link even if that skater has no legible number.
    """
    result = dict(matches)
    anchors = {i for i in reads if i in matches and rows[i][matches[i]][3].get(number,0)>=.79}
    def entry(i):
        return rows[i][matches[i]]
    def projected(i, j, pos):
        step = 1 if j>i else -1
        for f in range(i,j,step):
            t = max(f,f+step)
            if transforms[t] is None and pans[t] is None:
                return None
            pos = pos+local_motion(transforms[t],pos,step,pans[t])
        return pos
    def conflict(row):
        return any(w!=number and p>=.9 for w,p in row[3].items())
    def nearby(i, step):
        count = 0
        for n in range(round(1.5*fps)+1):
            t = i+step*n
            if t not in matches or conflict(entry(t)):
                break
            count += int(t in anchors)
        return count>=2
    ordered = sorted(matches)
    for left,right in zip(ordered,ordered[1:]):
        gap = right-left
        if gap<2 or gap>.6*fps or not nearby(left,-1) or not nearby(right,1):
            continue
        if any(t in blocked for t in range(left,right+1)):
            continue
        a,b = entry(left)[0],entry(right)[0]
        size = min(height(a),height(b))
        if max(height(a),height(b))>1.35*size:
            continue
        end = projected(left,right,center(a))
        if end is None or np.linalg.norm(end-center(b))>1.4*size:
            continue
        fa,fb = [np.asarray(features[t][matches[t]]) for t in (left,right)]
        if np.abs(fa-fb).sum()>1.15:
            continue
        additions = {}
        for t in range(left+1,right):
            weight = (t-left)/gap
            expected = (1-weight)*projected(left,t,center(a))+weight*projected(right,t,center(b))
            close = [k for k,(box,white,dark,_) in enumerate(rows[t])
                     if .55*size<height(box)<1.65*size and
                     np.linalg.norm(center(box)-expected)<.65*size]
            if len(close)>1:
                additions.clear()
                break
            if not close:
                additions.clear()
                break
            k = close[0]
            row = rows[t][k]
            box,white,dark,_ = row
            feat = np.asarray(features[t][k])
            if (white<.17 or dark>.65 or conflict(row)
                    or np.linalg.norm(center(box)-expected)>.28*size
                    or max(np.abs(feat-fa).sum(),np.abs(feat-fb).sum())>1.1):
                additions.clear()
                break
            additions[t] = k
        result.update(additions)
    return dict(sorted(result.items()))


def shadow_read(rows, tracks, i, k, number, fps):
    """A dim number panel needs independent white-team evidence on both sides."""
    box,white,dark,reads = rows[i][k]
    if white<-.06 or dark>.8 or reads.get(number,0)<.85:
        return False
    tid = tracks[i][k]
    bright = set()
    repeat = False
    radius = max(2,round(.5*fps))
    for j in range(max(0,i-radius), min(len(rows),i+radius+1)):
        if tid not in tracks[j]:
            continue
        idx = tracks[j].index(tid)
        other,w,d,words = rows[j][idx]
        if w<-.1 or any(len(word)>=len(number) and word!=number and score>=.8
                        for word,score in words.items()):
            return False
        if j!=i and w>=.15 and d<=.65:
            bright.add(j<i)
        score = words.get(number,0)
        if j!=i and w>=-.06 and d<=.8 and score>=.85 and max(score,reads[number])>=.95:
            repeat = True
    if len(bright)<2 or not repeat:
        return False
    # A combined box or a competing number makes the crop unreliable.
    return not any(m!=k and (r.get(number,0)>=.79 or
                   np.linalg.norm(center(candidate)-center(box))<.55*height(box))
                   for m,(candidate,_,_,r) in enumerate(rows[i]))


def later_team_support(rows, tracks, number, fps, excluded=()):
    """A new track may reveal its colours after two dim jersey reads.

    Only return actual detections from the uninterrupted, isolated run.
    Never walk backwards into an earlier track. Stop at the first conflict.
    """
    if len(number)!=2 or fps<8:
        return {}, []
    runs = []
    for start,row in enumerate(rows[:-1]):
        for k,(_,white,_,words) in enumerate(row):
            if white>=.03 or words.get(number,0)<.9:
                continue
            tid = tracks[start][k]
            if tid in excluded or (start>=2 and tid in tracks[start-2]):
                continue
            path = {}
            strong = 0
            previous = None
            confirmed = None
            partial = False
            for i in range(start,min(len(rows),start+round(1.2*fps)+1)):
                if confirmed is None and i-start>round(.6*fps):
                    break
                if confirmed is not None and i-confirmed>round(.6*fps):
                    break
                if tid not in tracks[i]:
                    break
                j = tracks[i].index(tid)
                box,w,d,reads = rows[i][j]
                if w<-.06 or d>.8 or any(len(word)>=2 and word!=number and score>=.8
                                         for word,score in reads.items()):
                    break
                if any(m!=j and (r.get(number,0)>=.79 or
                       np.linalg.norm(center(other)-center(box))<.65*height(box))
                       for m,(other,_,_,r) in enumerate(rows[i])):
                    break
                if confirmed is not None:
                    if w<.03 or d>.72:
                        break
                    # A single truncated torso is colour evidence only. Leave
                    # its position for the two-scale check between full boxes.
                    if (not partial and .45<height(box)/height(previous)<.75
                            and w>=.18 and d<=.6 and
                            abs(box[1]-previous[1])<.15*height(previous)
                            and abs(center(box)[0]-center(previous)[0])<.35*height(previous)):
                        partial = True
                        continue
                if previous is not None and (not .75<height(box)/height(previous)<1.3 or
                        np.linalg.norm(center(box)-center(previous))>.35*height(previous)):
                    break
                previous = box
                path[i] = j
                if i==start:
                    continue
                if i==start+1:
                    if (w>=.03 or reads.get(number,0)<.9 or
                            max(words[number],reads[number])<.95):
                        break
                    continue
                if confirmed is not None:
                    continue
                strong = strong+1 if w>=.25 and d<=.55 else 0
                if strong==3:
                    confirmed = i
            if confirmed is not None:
                runs.append((path,[start,start+1]))
    return runs[0] if len(runs)==1 else ({}, [])


def recover_before_merge(matches, rows, features, number, fps, blocked):
    """Recover two distinct boxes before a vertical merge. Leave the merge blank."""
    if fps < 8 or features is None:
        return matches
    result = dict(matches)
    for left in matches:
        right = left+4
        if not all(i in matches for i in (left-2,left-1,right,right+1,right+2)):
            continue
        if any(i in matches for i in range(left+1,right)) or any(
                i in blocked for i in range(left-2,right+3)):
            continue
        def box(i):
            return rows[i][matches[i]][0]
        def head(b):
            return np.array([(b[0]+b[2])/2,b[1]])
        size = height(box(right))
        if size<=0 or not .8*size <= height(box(left-2)) <= 1.25*size:
            continue
        velocity = (head(box(right))-head(box(left)))/4
        if not .15*size < abs(velocity[0]) < .6*size or abs(velocity[1])>.12*size:
            continue
        def expected(i):
            return head(box(left))+(i-left)*velocity
        if any(np.linalg.norm(head(box(i))-expected(i))>.28*size
               for i in (left-2,left-1,right+1,right+2)):
            continue
        # The last missing frame must have a single tall proposal spanning both skaters.
        def nearby(i):
            x,y = expected(i)
            return [k for k,(b,*_) in enumerate(rows[i])
                    if abs(head(b)[0]-x)<.65*size and abs(b[1]-y)<.55*size]
        merged = nearby(right-1)
        if len(merged)!=1 or height(rows[right-1][merged[0]][0])<1.7*size:
            continue
        union,_,_,words = rows[right-1][merged[0]]
        if any(w!=number and p>=.8 for w,p in words.items()):
            continue
        # Verify a second skater below the tracked one on both sides.
        def lower(i):
            return [b for b,_,_,_ in rows[i]
                    if abs(head(b)[0]-head(union)[0])<.55*size
                    and .65*size<b[1]-expected(i)[1]<1.3*size
                    and abs(b[3]-union[3])<.3*size]
        before,after = lower(right-2),lower(right)
        if len(before)!=1 or len(after)!=1 or np.linalg.norm(
                head(before[0])-head(after[0]))>.5*size:
            continue
        def similar(i,k,j):
            return np.abs(np.asarray(features[i][k])-features[j][matches[j]]).sum()
        recovered = {}
        for i in (left+1,left+2):
            choices = nearby(i)
            if len(choices)!=1:
                break
            k = choices[0]
            b,white,dark,words = rows[i][k]
            if (not .78*size<=height(b)<=1.22*size or white<.17 or dark>.6
                    or np.linalg.norm(head(b)-expected(i))>.18*size
                    or any(w!=number and p>=.8 for w,p in words.items())
                    or similar(i,k,left-2)>1.2 or similar(i,k,right)>.85
                    or similar(i,k,right+1)>.85):
                break
            recovered[i] = k
        if len(recovered)==2:
            result.update(recovered)
    return dict(sorted(result.items()))


def restore_dim_samples(matches, anchors, rows, tracks, features, number, fps, blocked):
    """Accept one isolated dim detection bracketed by two reads on its own track."""
    if fps<8 or features is None:
        return matches
    result = dict(matches)
    for left in matches:
        mid = left+1
        if mid in matches or mid in blocked or mid+1 not in matches:
            continue
        tid = tracks[left][matches[left]]
        if tid not in tracks[mid] or tracks[mid+1][matches[mid+1]]!=tid:
            continue
        k = tracks[mid].index(tid)
        box,w,d,reads = rows[mid][k]
        if not 0<=w<.03 or d>.8 or reads:
            continue
        nearby = [j for j in range(max(0,mid-round(.4*fps)),min(len(rows),mid+round(.4*fps)+1))
                  if j in matches and j in anchors and tracks[j][matches[j]]==tid
                  and rows[j][matches[j]][3].get(number,0)>=.85]
        if not nearby or not nearby[0]<mid<nearby[-1]:
            continue
        evidence = [rows[j][matches[j]] for j in nearby]
        if (max(r[3][number] for r in evidence)<.95 or
                not any(r[1]>=.15 and r[2]<=.65 for r in evidence)):
            continue
        if any(j!=k and (words.get(number,0)>=.79 or
               np.linalg.norm(center(other)-center(box))<.75*height(box))
               for j,(other,_,_,words) in enumerate(rows[mid])):
            continue
        if all(.85<height(rows[j][matches[j]][0])/height(box)<1.15 and
               np.linalg.norm(center(rows[j][matches[j]][0])-center(box))<.18*height(box) and
               np.abs(np.asarray(features[j][matches[j]])-features[mid][k]).sum()<.6
               for j in (left,mid+1)):
            result[mid] = k
    return result


def conflicting_tracks(rows, tracks, number, fps):
    """Do not start a second identity on a track with an earlier stable number.

    Only compare two-digit readings. Partial readings are common on sleeves.
    A new association after a break must earn its own evidence.
    """
    if len(number)!=2:
        return set()
    previous = {}
    established = {}
    for i,row in enumerate(rows):
        for k,(_,white,dark,words) in enumerate(row):
            if white<-.06 or dark>.8:
                continue
            tid = tracks[i][k]
            for word,score in words.items():
                if len(word)!=2 or score<.85:
                    continue
                last = previous.get((tid,word))
                if last and i-last[0]<=max(2,round(.8*fps)) and max(last[1],score)>=.95:
                    established.setdefault(tid,{}).setdefault(word,i)
                previous[tid,word] = i,score
    return {tid for tid,times in established.items()
            if any(word!=number and t<=times.get(number,float('inf'))
                   for word,t in times.items())}


def support(rows, pans, number, fps, eligible=None, *, transforms=None, features=None, trace=None, fragments=None):
    """Track outward from unique repeated OCR hits. Never mark predicted positions."""
    tracks = link_players(rows,pans)
    excluded = conflicting_tracks(rows,tracks,number,fps) if transforms is not None else set()
    def teammate(i,k):
        _,white,dark,_ = rows[i][k]
        if white>=.105 and dark<=.72:
            return True
        if white<.025 or dark>.8 or (transforms is not None and white<.03):
            return transforms is not None and shadow_read(rows,tracks,i,k,number,fps)
        # Weak visibility needs local team evidence from the same track.
        tid = tracks[i][k]
        return sum(1 for j in range(max(0,i-4),min(len(rows),i+5))
                   if tid in tracks[j] and rows[j][tracks[j].index(tid)][1]>=.15)>=2

    seeds = {}
    blocked = set()
    for i,row in enumerate(rows):
        hits = [k for k,(_,white,dark,reads) in enumerate(row)
                if tracks[i][k] not in excluded and teammate(i,k) and (reads.get(number,0)>=.79 if eligible is None else (i,k) in eligible)]
        if len(hits)>1:
            blocked.add(i)
        elif hits:
            seeds[i] = hits[0]

    votes = Counter(tracks[i][k] for i,k in seeds.items())

    # A later number sighting can start a new run after an exit. Do not
    # follow it backwards across a broken association into an earlier play.
    restarts = set()
    if transforms is not None:
        last_confirmed = None
        for i,k in seeds.items():
            tid = tracks[i][k]
            if votes[tid]<2:
                continue
            if last_confirmed is not None and i-last_confirmed>1.5*fps:
                restarts.add(tid)
            last_confirmed = i

    # A single isolated read cannot establish or redirect a track.
    stops = defaultdict(Counter)
    def walk(start, direction, endings):
        last = start
        origin = tracks[start][seeds[start]]
        bounded = direction<0 and origin in restarts
        box = rows[start][seeds[start]][0]
        pos = center(box)
        velocity = np.zeros(2)
        typical = height(box)
        screen_velocity = np.zeros(2)
        paths = {start:seeds[start]}
        pan = np.zeros(2)
        for i in range(start+direction,len(rows) if direction>0 else -1,direction):
            if bounded and origin not in tracks[i]:
                if trace is not None:
                    endings.append((last+direction, 'restart boundary'))
                break
            gap = abs(i-last)
            if gap>max(2,round(.8*fps)) or i in blocked or abs(i-start)>fps*17:
                if trace is not None:
                    endings.append((last+direction, 'multiple number matches' if i in blocked else 'tracking horizon' if abs(i-start)>fps*17 else 'detection gap'))
                break
            shift = pans[max(i,i-direction)]
            if transforms is not None:
                t = max(i,i-direction)
                pan += local_motion(transforms[t],pos+pan,direction,shift)
            elif shift is not None:
                pan += np.array(shift)*direction
            expected = pos + velocity*gap + pan
            if gap>1:
                expected[0] = .5*expected[0]+.5*(pos[0]+screen_velocity[0]*gap)
                expected[1] = pos[1]+velocity[1]+pan[1]
            choices = []
            for k,(candidate,white,dark,reads) in enumerate(rows[i]):
                h = max(height(box), typical) if gap>1 or height(box)<.65*typical else height(box)
                ratio = height(candidate)/h
                linked = tracks[last][paths[last]]==tracks[i][k]
                if not .5<ratio<1.8 or not teammate(i,k):
                    continue
                dist = np.linalg.norm(center(candidate)-expected)/h
                if gap==1 and len(paths)>2:
                    screen_error = np.linalg.norm(center(candidate)-pos-screen_velocity)/h
                    dist = .55*dist+.45*screen_error
                if linked and dist>.6:
                    dist = min(dist, .65*np.linalg.norm(center(candidate)-pos)/h)
                if len(paths)>3 and gap==1:
                    dist += .4*abs(candidate[1]-box[1]-pan[1])/h
                cost = dist+.36*abs(math.log(height(candidate)/typical))+.35*max(.4-white,0)
                if features is not None:
                    diff = np.abs(np.asarray(features[last][paths[last]])-features[i][k]).sum()
                    if diff>1.55 and seeds.get(i)!=k:
                        continue
                    cost += .09*diff
                if cost<.92+.23*(gap-1):
                    choices.append((cost,k))
            choices.sort()
            if not choices:
                continue
            cost,k = choices[0]
            # Keep competing tracks in the distance ranking. Removing the
            # closest skater could promote an unrelated runner-up.
            if tracks[i][k] in excluded or (bounded and tracks[i][k]!=origin):
                if trace is not None:
                    endings.append((last+direction, 'excluded identity' if tracks[i][k] in excluded else 'restart boundary'))
                break
            if len(choices)>1 and choices[1][0]-cost<.13:
                other = rows[i][choices[1][1]][0]
                if len(paths)>4 and np.linalg.norm(center(other)-center(rows[i][k][0]))<.35*typical:
                    continue
                # Skip split proposals only after two independent crop sizes agree.
                # The following detection still has to pass the missed-frame guards.
                if (fragments and len(paths)>4 and gap==1 and i not in seeds
                        and (len(choices)==2 or choices[2][0]-cost>=.13)
                        and tracks[i][choices[1][1]] not in excluded
                        and fragments(i,rows[i][k],rows[i][choices[1][1]])):
                    continue
                if trace is not None:
                    endings.append((last+direction, 'competing skaters'))
                break
            if i in seeds and k!=seeds[i] and votes[tracks[i][seeds[i]]]>=2:
                if trace is not None:
                    endings.append((last+direction, 'different confirmed track'))
                break
            candidate,_,_,reads = rows[i][k]
            conflict = any(len(word)>=len(number) and word!=number and p>=.93
                           for word,p in reads.items())
            if conflict and reads.get(number,0)<.79:
                if trace is not None:
                    endings.append((last+direction, 'conflicting jersey'))
                break
            # A missed detection breaks continuity. Do not transfer the
            # marker onto a much darker uniform merely because it is close.
            if gap > 1 and not (seeds.get(i) == k and votes[tracks[i][k]] >= 2):
                previous = rows[last][paths[last]]
                current = rows[i][k]
                if previous[1]-current[1] > .22 and current[2]-previous[2] > .18:
                    if trace is not None:
                        endings.append((last+direction, 'uniform change'))
                    break
            delta = (center(candidate)-pos-pan)/gap
            velocity = .45*velocity+.55*delta
            screen_velocity = (center(candidate)-pos)/gap
            typical = .8*typical+.2*height(candidate)
            pos,box,last = center(candidate),candidate,i
            pan[:] = 0
            paths[i] = k
        return paths

    paths = {}
    accepted = []
    for start in seeds:
        endings = []
        path = {**walk(start,1,endings),**walk(start,-1,endings)}
        if not any(0<abs(i-start)<=fps*1.5 and seeds.get(i)==k for i,k in path.items()):
            continue
        accepted.append(start)
        for boundary, cause in endings:
            stops[boundary][cause] += 1
        for i,k in path.items():
            paths.setdefault(i,[]).append(k)
    consensus = {}
    for i, choices in sorted(paths.items()):
        k, count = Counter(choices).most_common(1)[0]
        if count>=2 and count>=.8*len(choices):
            consensus[i] = k
    if trace is not None:
        for i,row in enumerate(rows):
            trace[i] = dict(detections=len(row), team_candidates=[k for k in range(len(row)) if teammate(i,k)],
                            ambiguous_number=i in blocked, votes=dict(Counter(paths.get(i,[]))),
                            consensus=consensus.get(i), path_stops=dict(stops.get(i,{})))
    if transforms is not None:
        if not accepted and not blocked and eligible is None:
            if trace is not None:
                for item in trace.values():
                    item['fallback'] = True
            return later_team_support(rows,tracks,number,fps,excluded)
        # Votes select a detection, not merely a frame. A competing seed
        # can lose that vote and must not lend its number to the winner.
        accepted = [i for i in accepted if consensus.get(i)==seeds[i]]
        guarded = identity_guard(consensus, accepted, rows, pans, transforms, features, number, fps, blocked)
        guarded = recover_before_merge(guarded,rows,features,number,fps,blocked)
        guarded = restore_dim_samples(guarded,set(accepted),rows,tracks,features,number,fps,blocked)
        guarded = {i:k for i,k in guarded.items() if tracks[i][k] not in excluded}
        if trace is not None:
            for i,k in guarded.items():
                trace[i]['guarded'] = k
        kept = suppress_merged_runs(guarded, rows, fps, tracks)
        return kept, sorted(i for i in accepted if i in kept)
    # Recover a single skipped sample only when one actual detection agrees
    # with both surrounding positions and their scale. Never invent a box.
    for i in sorted(set(consensus).intersection(j-2 for j in consensus)):
        mid = i+1
        if mid in consensus or mid in blocked or mid in paths:
            continue
        a = rows[i][consensus[i]][0]
        b = rows[i+2][consensus[i+2]][0]
        size = (height(a)+height(b))/2
        expected = (center(a)+center(b))/2
        if np.linalg.norm(center(a)-center(b))>1.5*size:
            continue
        candidates = [k for k,(box,_,_,reads) in enumerate(rows[mid])
                      if teammate(mid,k) and .65*size<height(box)<1.45*size
                      and np.linalg.norm(center(box)-expected)<.45*size
                      and not any(word!=number and score>=.9 for word,score in reads.items())]
        if len(candidates)==1:
            consensus[mid] = candidates[0]
    return dict(sorted(consensus.items())),sorted(i for i in accepted if consensus.get(i)==seeds[i])


def dedup(row):
    """Consolidate near-identical person proposals from multiple scales."""
    keep = []
    for r in sorted(row,key=lambda r:(bool(r[3]),r[1]),reverse=True):
        if not any(np.linalg.norm(center(r[0])-center(q[0]))<.34*max(height(r[0]),height(q[0]))
                   for q in keep):
            keep.append(r)
    return keep


def observe(frame, detect, read):
    """Read full-view boxes once. Recover small and obscured players in tiles."""
    h,w = frame.shape[:2]
    row = []
    for b in detect(frame):
        x,y,u,v = b
        crop = frame[y:v,x:u]
        score,dark = uniform(crop)
        if score>=.105 and dark<.73:
            reads = read(crop)
        else:
            reads = {}
        row.append([b,score,dark,reads])
    if w>h:
        for left in (0,w-h):
            for x,y,u,v in detect(frame[:,left:left+h]):
                if (left and x<8) or (not left and u>h-8):
                    continue
                x,u = x+left,u+left
                row.append([[x,y,u,v],*uniform(frame[y:v,x:u]),{}])
    return dedup(row)


def scan(video, detector, reader, device='cpu', progress=None, cache=None, *, continuity=False):
    """Checkpoint raw evidence before any number association or track linking."""
    import json
    from game import write_json
    cv2.setNumThreads(2)
    detect,read = Detector(detector,device),Numbers(reader,device)
    cap = cv2.VideoCapture(str(video))
    from panel_reads import enhance
    rows,pans,cuts,panels = [],[],[],[]
    transforms,features = [],[]
    prev = None
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if not 4<=fps<=120 or not cap.isOpened():
            raise ValueError('Expected constant rate video at 4–120 fps')
        stride = max(1,round(fps/10)) if continuity else max(1,int(fps/5))
        if total <= 0 and cache is not None:
            raise ValueError('Checkpointing requires an indexed MP4')
        block = max(1, round(fps * 60 / stride))
        samples = (total + stride - 1) // stride
        if cache is not None:
            cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        count = 0
        last_progress = None
        saved = None
        while cap.grab():
            index = count
            count += 1
            if index%stride:
                continue
            i = len(rows)
            if cache is not None and i % block == 0:
                path = cache / f'{i:08d}.json'
                pending = []
                saved = None
                if path.exists():
                    try:
                        part = json.loads(path.read_text())
                        if part['start'] == i and len(part['items']) == min(block, samples-i):
                            saved = part['items']
                    except (ValueError, KeyError, TypeError):
                        pass  # Recompute an unreadable checkpoint.
            # Decode sequentially even on retry. The last gray frame of each
            # cached block is needed for cut detection and camera compensation.
            if saved is None or i % block == len(saved)-1:
                ok,frame = cap.retrieve()
                if not ok:
                    raise ValueError('Undecodable frame')
                h,w = frame.shape[:2]
                gray = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
            if saved is not None:
                row, panel, pan, cut, *extra = saved[i % block]
                if continuity:
                    matrix, descriptors = extra
            else:
                cut = prev is not None and bool(cv2.absdiff(
                    cv2.resize(prev,(64,36)),cv2.resize(gray,(64,36))).mean()>42)
                if continuity:
                    matrix = camera(prev,gray,affine=True) if prev is not None and not cut else None
                    pan = (local_motion(matrix,np.array([w/2,h/2]),1,None).tolist()
                           if matrix is not None else None)
                else:
                    pan = camera(prev,gray) if prev is not None else [0,0]
                row = observe(frame,detect,read)
                if continuity:
                    descriptors = [appearance(frame,box) for box,_,_,_ in row]
                panel = enhance(frame,row,read.reader,shadows=True) if continuity else enhance(frame,row,read.reader)
                if cache is not None:
                    pending.append([row,panel,pan,cut]+([matrix,descriptors] if continuity else []))
                    if len(pending) == block or i+1 == samples:
                        write_json(path,dict(start=i+1-len(pending),items=pending))
            if continuity:
                transforms.append(matrix)
                features.append(descriptors)
            if cut:
                cuts.append(i)
            pans.append(pan)
            rows.append(row)
            panels.append(panel)
            if saved is None or i % block == len(saved)-1:
                prev = gray
            if progress and total>0:
                percent = min(74,15+int(59*count/total))
                if percent != last_progress:
                    progress(percent)
                    last_progress = percent
        if not count or (total>0 and total!=count):
            raise ValueError('Empty or truncated video')
    finally:
        cap.release()
    ids = confirm_panels(rows, pans, cuts, panels)
    result = dict(rows=rows,pans=pans,cuts=cuts,tracklets=ids,width=w,height=h,frames=count,fps=fps,stride=stride)
    if continuity:
        result.update(transforms=transforms,features=features)
    return result


def zoom_candidate(frame, detect, left, right, row, number):
    """Require a unique full skater in two crop sizes."""
    h,w = frame.shape[:2]
    size = (height(left)+height(right))/2
    expected = (center(left)+center(right))/2
    if (size<48 or size*3.5>min(h,w) or abs(height(left)-height(right))>.3*size
            or np.linalg.norm(center(left)-center(right))>.5*size):
        return None
    def distance(box):
        return np.linalg.norm(center(box)-expected)/size
    nearby = [r for r in row if distance(r[0])<.65 and height(r[0])>.4*size]
    if sum(r[3].get(number,0)>=.79 for r in row)>1:
        return None
    if len(nearby)>1 or any(white<-.06 or dark>.8 or
            any(word!=number and score>=.8 for word,score in reads.items())
            for _,white,dark,reads in nearby):
        return None
    found = []
    torso_votes = 0
    # A partial upper body near the boards needs room for the lower body
    # and surrounding rink. Keep the same agreement and colour checks.
    partial_view = (nearby and height(nearby[0][0])<.7*size and
                    nearby[0][1]>=.18 and nearby[0][2]<=.6 and size*5.2<=min(h,w))
    for factor in ((4.6,5.2) if partial_view else (2.5,3.5)):
        side = round(size*factor) if partial_view else int(size*factor)
        l,t = np.clip(expected.astype(int)-side//2,0,[w-side,h-side])
        boxes = [(np.array(b)+[l,t,l,t]).tolist()
                 for b in detect(frame[t:t+side,l:l+side])]
        close = [b for b in boxes if distance(b)<.65 and height(b)>.4*size]
        if len(close)!=1:
            return None
        box = close[0]
        x,y,u,v = box
        white,dark = uniform(frame[y:v,x:u])
        # A short torso detection can corroborate colour but cannot set position.
        partial = any(.4*size<height(b)<.7*size and score>=.18 and shade<=.6
                      and x<center(b)[0]<u and y<center(b)[1]<y+.55*height(box)
                      and abs(b[1]-y)<.12*size for b,score,shade,_ in nearby)
        if (distance(box)>.18 or not .75*size<height(box)<1.25*size
                or white<(-.06 if partial else .105) or dark>.72):
            return None
        torso_votes += int(partial)
        found.append((box,white,dark))
    # Compare at jersey height so a change in skate extension does not
    # move the identity check. Still bound the whole-body disagreement.
    a,b = (item[0] for item in found)
    def torso(box):
        return np.array([center(box)[0],box[1]+height(box)/3])
    if (np.linalg.norm(torso(a)-torso(b))>.12*size
            or np.linalg.norm(center(a)-center(b))>.15*size):
        return None
    # If a partial torso supports the colour, still require a positive
    # white score on at least one full crop and use only that box.
    eligible = [item for item in found if item[1]>=.03]
    if not eligible or (len(eligible)==1 and torso_votes!=2):
        return None
    return min(eligible,key=lambda item:distance(item[0]))


def split_vertical(video, data, i, left, right, number):
    """Recover the lower skater only when both optical paths and crop detections agree."""
    from pan_reentry import sample_images, step, torso
    if data['stride']!=1 or 'tracklets' not in data or data['frames']>30*data['fps']:
        return None
    tracks = data['tracklets']
    tid = tracks[i-1][left]
    if tid is None or tid<0 or tracks[i+1][right]!=tid or any(
            tracks[k].count(tid)!=1 for k in (i-1,i,i+1)):
        return None
    rows = data['rows']
    a,b = rows[i-1][left],rows[i+1][right]
    size = (height(a[0])+height(b[0]))/2
    if size<48 or abs(height(a[0])-height(b[0]))>.2*size or any(
            w<.2 or dark>.55 for _,w,dark,_ in (a,b)):
        return None
    u,v = torso(a[0]),torso(b[0])
    mid = (u+v)/2
    if np.linalg.norm(u-v)>1.15*size:
        return None
    index = tracks[i].index(tid)
    merged = rows[i][index][0]
    foot = (a[0][3]+b[0][3])/2
    if (not 1.4*size<height(merged)<2.2*size or abs(merged[3]-foot)>.15*size
            or abs(center(merged)[0]-mid[0])>.15*size):
        return None
    for k, (box,_,_,words) in enumerate(rows[i]):
        if k!=index and (np.linalg.norm(torso(box)-mid)<.75*size or words.get(number,0)>=.79):
            return None
        if k==index and any(word!=number and score>=.79 for word,score in words.items()):
            return None
    images = sample_images(video,0,i-1,i+1,1)
    if not images:
        return None
    delta = (v-u)/2
    p = step(images[i-1],images[i],u,delta,size)
    q = step(images[i+1],images[i],v,-delta,size)
    if p is None or q is None or np.linalg.norm(p-q)>.09*size:
        return None
    return (p+q)/2,size,foot


def lower_skater(frame, detect, pos, size, foot):
    from pan_reentry import torso
    hits = []
    y = round(pos[1]-.48*size)
    for factor in (2,3.5):
        side = round(factor*size)
        x = round(pos[0]-side/2)
        if min(x,y)<0 or x+side>frame.shape[1] or y+side>frame.shape[0]:
            return None
        close = []
        for raw in detect(frame[y:y+side,x:x+side]):
            box = (np.asarray(raw)+[x,y,x,y]).tolist()
            if np.linalg.norm(torso(box)-pos)<.65*size:
                close.append(box)
        if len(close)!=1:
            return None
        box = close[0]
        l,t,r,b = box
        white,dark = uniform(frame[t:b,l:r])
        if (not .8*size<height(box)<1.2*size or abs(b-foot)>.12*size or
                np.linalg.norm(torso(box)-pos)>.13*size or white<.12 or dark>.6):
            return None
        hits.append((box,white,dark))
    if np.linalg.norm(torso(hits[0][0])-torso(hits[1][0]))<=.10*size:
        return min(hits,key=lambda h:np.linalg.norm(torso(h[0])-pos))


def zoom_gaps(video, observations, matches, start, end, number, detector, boundaries=None):
    """Check isolated gaps near repeated jersey evidence within a single shot."""
    rows = observations['rows']
    rate = observations['fps']/observations['stride']
    additions = {}
    cap = None
    try:
        for j in sorted(matches):
            if j+1 in matches or j+2 not in matches or j+2>=end-start:
                continue
            def entry(k):
                return rows[start+k][matches[k]]
            if sum(entry(k)[3].get(number,0)>=.85 for k in
                   range(max(0,j+1-round(rate)),min(end-start,j+2+round(rate)))
                   if k in matches)<2:
                continue
            if cap is None:
                cap = cv2.VideoCapture(str(video))
            i = start+j+1
            index = i*observations['stride']
            if not cap.set(cv2.CAP_PROP_POS_FRAMES,index):
                continue
            ok,frame = cap.read()
            if not ok or cap.get(cv2.CAP_PROP_POS_FRAMES)!=index+1:
                continue
            candidate = zoom_candidate(frame,detector,entry(j)[0],entry(j+2)[0],rows[i],number)
            def supported(direction):
                for offset in range(1,round(.85*rate)+1):
                    k = j+1+direction*offset
                    if k not in matches:
                        break
                    words = entry(k)[3]
                    if any(len(word)==len(number) and word!=number and score>=.85
                           for word,score in words.items()):
                        break
                    if words.get(number,0)>=.85:
                        return True
                return False
            if candidate is None and supported(-1) and supported(1):
                split = split_vertical(video,observations,i,matches[j],matches[j+2],number)
                if split is not None:
                    candidate = lower_skater(frame,detector,*split)
                    if candidate and boundaries is not None:
                        # Preserve independent jersey evidence after the overlap.
                        boundaries.add(i+1)
            if candidate:
                additions[j+1] = candidate
    finally:
        if cap is not None:
            cap.release()
    return additions



def pan_crop(frame, detect, pos, scale):
    """Two crop sizes must locate the same white torso."""
    from pan_reentry import torso as pan_torso
    h,w=frame.shape[:2]
    found=[]
    for factor in (2.2,3.0):
        side=int(scale*factor)
        if side>min(h,w):
            return None
        left=min(w-side,max(0,round(pos[0])-side//2))
        top=min(h-side,max(0,round(pos[1]+scale/6)-side//2))
        boxes=[(np.array(box)+[left,top,left,top]).tolist()
               for box in detect(frame[top:top+side,left:left+side])]
        near=[box for box in boxes if height(box)>.5*scale and
              np.linalg.norm(pan_torso(box)-pos)<.55*scale]
        if len(near)!=1:
            return None
        box=near[0]
        x,y,u,v=box
        if (not .7*scale<=v-y<=1.2*scale or u-x>.7*scale or
                np.linalg.norm(pan_torso(box)-pos)>.16*scale):
            return None
        white,dark=uniform(frame[y:v,x:u])
        if white<.12 or dark>.62:
            return None
        found.append((box,white,dark))
    if np.linalg.norm(center(found[0][0])-center(found[1][0]))>.1*scale:
        return None
    return found[0]


def pan_crops(video,detect,targets,start,stride):
    if not targets:
        return {}
    cap=cv2.VideoCapture(str(video))
    result={}
    try:
        for j,(pos,scale) in sorted(targets.items())[:6]:
            index=(start+j)*stride
            if not cap.set(cv2.CAP_PROP_POS_FRAMES,index):
                continue
            ok,frame=cap.read()
            if ok and cap.get(cv2.CAP_PROP_POS_FRAMES)==index+1:
                hit=pan_crop(frame,detect,pos,scale)
                if hit:
                    result[j]=hit
    finally:
        cap.release()
    return result


def single_skater(frame, detect, union):
    """Both wider views must show one white skater enclosing the fragments."""
    x,y,u,v = union
    scale = max(u-x,v-y)
    pos = center(union).astype(int)
    found = []
    for side in (3*scale, int(3.5*scale)):
        l,t = pos-side//2
        if l<0 or t<0 or l+side>frame.shape[1] or t+side>frame.shape[0]:
            return False
        boxes = [(np.asarray(b)+[l,t,l,t]).tolist()
                 for b in detect(frame[t:t+side,l:l+side])]
        close = [b for b in boxes if np.linalg.norm(center(b)-pos)<.85*scale]
        if len(close)!=1:
            return False
        a,c,r,s = close[0]
        if (max(a-x,c-y,u-r,v-s)>.08*scale or r-a>1.12*scale or
                not .9*scale<=s-c<=1.35*scale):
            return False
        white,dark = uniform(frame[c:s,a:r])
        if white<.15 or dark>.6:
            return False
        found.append(close[0])
    return bool(np.max(np.abs(np.subtract(*found)))<=.1*scale)


def fragment_check(video, detect, stride):
    cache = {}
    def check(i, first, second):
        if any(reads or white<.15 or dark>.6 for _,white,dark,reads in (first,second)):
            return False
        a,b = first[0],second[0]
        union = (min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3]))
        w,h = union[2]-union[0],union[3]-union[1]
        if (min(a[2],b[2])<=max(a[0],b[0]) or min(a[3],b[3])<=max(a[1],b[1])
                or not 40<=h<=140 or not .65*h<=w<=1.1*h or min(height(a),height(b))>.75*h):
            return False
        key = (i,union)
        if key not in cache:
            if len(cache)>=4:
                return False
            cap = cv2.VideoCapture(str(video))
            try:
                ok = cap.set(cv2.CAP_PROP_POS_FRAMES,i*stride)
                valid,frame = cap.read()
                cache[key] = bool(ok and valid and cap.get(cv2.CAP_PROP_POS_FRAMES)==i*stride+1
                                  and single_skater(frame,detect,union))
            finally:
                cap.release()
        return cache[key]
    return check


def ending_conflict(data, result):
    """Describe conflicting reads without using them to extend the marker."""
    tracks = data.get('tracklets')
    if not tracks or not result['points'] or data['stride'] != 1:
        return False
    last = result['points'][-1]
    i = last['frame']
    rows = data['rows']
    if (i+2 >= len(rows) or i+1 in data['cuts'] or i+2 in data['cuts']
            or last.get('source') not in ('detector','bidirectional_gap')):
        return False
    box = np.array(last['box'])*([data['width'],data['height']]*2)
    indices = [k for k,row in enumerate(rows[i]) if np.allclose(box,row[0])]
    if len(indices)!=1:
        return False
    tid = tracks[i][indices[0]]
    if tid is None or tid < 0 or tracks[i].count(tid)!=1:
        return False
    number = result['number']
    for j in (i+1,i+2):
        if tracks[j].count(tid)!=1:
            return False
        words = rows[j][tracks[j].index(tid)][3]
        if words.get(number,0)>=.79 or not any(
                len(word)==len(number) and word!=number and score>=.9
                for word,score in words.items()):
            return False
    return True


def resolve(video, observations, number, *, zoom=None, trace=None):
    from combine import source_key, opportunities
    from dense import refine
    from evidence import group_windows

    rows,pans = observations['rows'],observations['pans']
    fps,stride = observations['fps'],observations['stride']
    w,h = observations['width'],observations['height']
    points,anchors = [],[]
    bounds = [0,*observations['cuts'],len(rows)]
    segment = 0
    check = fragment_check(video,zoom,stride) if zoom and observations["frames"]<=30*fps else None
    for start,end in zip(bounds,bounds[1:]):
        extra = {key:observations[key][start:end] for key in ('transforms','features') if key in observations}
        if trace is not None:
            local = {}
            extra['trace'] = local
        if check and "transforms" in extra:
            extra["fragments"] = lambda i,a,b: check(start+i,a,b)
        matches,reads = support(rows[start:end],pans[start:end],number,fps/stride,**extra)
        from pan_reentry import before_pan, after_conflict, two_sample_gaps
        targets = {}
        earlier = before_pan(video,observations,start,end,matches,reads,number,targets) if zoom else {}
        tail = after_conflict(video,observations,start,end,matches,reads,number) if zoom else {}
        earlier.update(tail)
        if zoom:
            earlier.update(two_sample_gaps(video,observations,start,end,matches,reads,number))
        read_indices = set(reads)
        previous = None
        boundaries = set()
        recovered = zoom_gaps(video, observations, matches, start, end, number, zoom, boundaries) if zoom else {}
        if targets:
            recovered.update(pan_crops(video,zoom,targets,start,stride))
        if trace is not None:
            for j,item in local.items():
                item['selected'] = matches.get(j)
                item['zoom'] = j in recovered
                trace[(start+j)*stride] = item
        for j in sorted(matches.keys() | recovered.keys() | earlier.keys()):
            i = start+j
            if j in earlier:
                box,white,dark,_ = rows[i][earlier[j]]
                numbers = {}
                if trace is not None:
                    local[j]['ocr_conflict_tail' if j in tail else 'pan_reentry'] = True
            elif j in recovered:
                box,white,dark = recovered[j]
                numbers = {}
            else:
                box,white,dark,numbers = rows[i][matches[j]]
            # Suppress truncated detections during player crossings.
            neighbors = [height(rows[start+m][matches[m]][0])
                         for m in range(j-2,j+3) if m!=j and m in matches]
            if len(neighbors)>=2 and height(box)<.55*np.median(neighbors):
                if trace is not None:
                    local[j]['truncated'] = True
                continue
            if previous is None or i!=previous+1 or i in boundaries:
                segment += 1
            previous = i
            x,y = center(box)
            # Truncation and crop recovery can remove or replace the source detection.
            if j in read_indices and j not in earlier and j not in recovered and numbers.get(number,0)>=.79:
                anchors.append(i*stride)
            points.append(dict(frame=i*stride,t=i*stride/fps,x=float(x/w),y=float(y/h),
                               box=(np.array(box)/[w,h,w,h]).tolist(),track_id=segment,
                               reads=numbers,uniform=[white,dark],source='bidirectional_gap' if j in earlier else
                               'zoom_detector' if j in recovered else 'detector'))
    result = dict(method='broadcast_white_v2',coordinate='box_center',size=video.stat().st_size,
                  source_key=source_key(video),video=video.name,number=number,points=points,
                  fps=fps,frames=observations['frames'],stride=stride,width=w,height=h,
                  ocr_frames=anchors,detector_stride=stride,cut_frames=[i*stride for i in observations['cuts']],
                  status='candidate_review_required' if points else 'unresolved')
    if stride>1:
        result = refine(video,result)
    if ending_conflict(observations,result):
        result['ending_conflict_frame'] = points[-1]['frame']+1
    result['windows'] = group_windows(result['points'],1)
    result['review_groups'] = opportunities(result['windows'],fps,result['cut_frames'])
    return result


def reread_jersey(crop, reader, number):
    """Recheck a weak original read without counting variants as separate frames."""
    sharp = cv2.addWeighted(crop,2,cv2.GaussianBlur(crop,(5,5),1),-1,0)
    gray = cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    contrast = cv2.createCLAHE(2,(3,3)).apply(gray)
    variants = [reader(sharp),reader(cv2.cvtColor(contrast,cv2.COLOR_GRAY2BGR))]
    if any(word!=number and len(word)==2 and score>=.79
           for words in variants for word,score in words.items()):
        return None
    scores = [words.get(number,0) for words in variants]
    if min(scores)>=.8 or max(scores)>=.93:
        return max(scores)
    return None


def corroborate_reads(video, result, observations, make_reader):
    """Supplement report evidence only on already selected short white tracks."""
    if len(result['number'])!=2 or result['frames']>30*result['fps']:
        return
    number = result['number']
    groups = defaultdict(list)
    for point in result['points']:
        if point['source']=='detector':
            groups[point['track_id']].append(point)
    pending = defaultdict(list)
    anchors = set(result['ocr_frames'])
    for segment,points in groups.items():
        hits = [p['frame'] for p in points if p['frame'] in anchors]
        if len(hits)<2 or hits[-1]-hits[0]>=.15*result['fps']:
            continue
        for p in points:
            score = p['reads'].get(number,0)
            if not .74<=score<.79 or min(abs(p['frame']-f) for f in hits)>.8*result['fps']:
                continue
            i = p['frame']//observations['stride']
            row = observations['rows'][i]
            keys = [k for k,q in enumerate(row) if q[3].get(number,0)>=.74]
            if len(keys)!=1:
                continue
            k = keys[0]
            box,white,dark,words = row[k]
            if white<.15 or dark>.6 or any(w!=number and s>=.79 for w,s in words.items()):
                continue
            pending[segment,observations['tracklets'][i][k]].append((p,box))
    checks = [(key,p,box) for key,items in pending.items() if len(items)>=2 for p,box in items]
    if not checks:
        return
    reader = make_reader()
    cap = cv2.VideoCapture(str(video))
    passed = defaultdict(list)
    try:
        for key,p,(x,y,u,v) in checks[:12]:
            if not cap.set(cv2.CAP_PROP_POS_FRAMES,p['frame']):
                continue
            ok,frame = cap.read()
            if not ok or cap.get(cv2.CAP_PROP_POS_FRAMES)!=p['frame']+1:
                continue
            score = reread_jersey(frame[y:v,x:u],reader,number)
            if score:
                passed[key].append((p,score))
    finally:
        cap.release()
    for items in passed.values():
        if items[-1][0]['frame']-items[0][0]['frame']<.15*result['fps']:
            continue
        for p,score in items:
            p['reads'] = {**p['reads'],number:score}
            p['read_method'] = 'contrast_recheck'
            anchors.add(p['frame'])
    result['ocr_frames'] = sorted(anchors)


def analyze(video,folder,number,weights,ocr,device='cpu',progress=None,cache_root=None,continuity=False,reader_weights=None):
    """Run locally or inside an isolated job attempt, without manual seeds."""
    import hashlib
    from pathlib import Path
    from game import write_json
    from combine import source_key
    if reader_weights and not continuity:
        raise ValueError('Optional number recovery requires --continuity')
    if not number.isascii() or not number.isdigit() or len(number)>2:
        raise ValueError('Expected one or two jersey digits')
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    source = source_key(video)
    code = hashlib.sha256()
    for name in ('broadcast.py','pan_reentry.py','panel_reads.py','combine.py','dense.py','jersey.py','evidence.py'):
        code.update(Path(__file__).with_name(name).read_bytes())
    if reader_weights:
        for name in ('reader_fallback.py','reader_field.py','reader_evidence.py','reader_probe.py'):
            code.update(Path(__file__).with_name(name).read_bytes())
    fingerprints = [source,source_key(weights),source_key(ocr),None]
    cache = None
    if cache_root is not None:
        key = repr((fingerprints,code.hexdigest(),device,cv2.__version__,continuity))
        cache = cache_root / hashlib.sha256(key.encode()).hexdigest()
    observations = scan(video,weights,ocr,device,progress,cache,continuity=continuity)
    zoom = Detector(weights,device) if continuity else None
    result = resolve(video,observations,number,zoom=zoom)
    if reader_weights and not result['points']:
        from reader_fallback import recover
        observations['source_key'] = source
        result = recover(video,result,observations,reader_weights,zoom=zoom)
    if continuity and result['frames']<=30*result['fps'] and observations['stride']==1:
        corroborate_reads(video,result,observations,lambda: Numbers(ocr,device))
    if result['source_key']!=source:
        raise ValueError('Source changed during processing')
    manifest = dict(continuity=continuity,method=result['method'],video=video.name,number=number,code=code.hexdigest(),
                    stride=observations['stride'],device=device,
                    fingerprints=fingerprints)
    if 'number_reader' in result:
        manifest['number_reader'] = result['number_reader']
    write_json(folder/'manifest.json',manifest)
    write_json(folder/'detections.json',observations)
    write_json(folder/'studio.json',result)
    return result


if __name__=='__main__':
    import argparse
    import os
    from pathlib import Path
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('video',type=Path)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--continuity',action='store_true',help='Experimental 10 Hz tracking with local camera motion and appearance checks')
    parser.add_argument('--number',required=True)
    parser.add_argument('--weights',type=Path,required=True)
    parser.add_argument('--ocr',type=Path,required=True)
    parser.add_argument('--reader-weights',type=Path,help='Optional local DeepHockeyVision Numbers checkpoint for empty short white tracks')
    parser.add_argument('--cache-root',type=Path,help='Private directory for resumable detection blocks')
    parser.add_argument('--device',choices=['cpu','cuda'],default='cpu')
    args=parser.parse_args()
    result=analyze(**vars(args))
    print(result['status'],len(result['points']),'candidate frames')
