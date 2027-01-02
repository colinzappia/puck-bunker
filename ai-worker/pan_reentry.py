"""Recover isolated detections around pans and OCR conflicts. Optical flow never supplies a marker."""
import cv2
import numpy as np


def torso(box):
    x,y,u,v = box
    return np.array([(x+u)/2,y+(v-y)/3])


def step(prev, cur, pos, pan, scale):
    """Require a majority motion among independently round-tripped features."""
    if pan is None:
        return None
    x,y = np.rint(pos).astype(int)
    side = round(scale*2/3)
    if x<side//3 or y<side//2 or x+side//3>=prev.shape[1] or y+side//2>=prev.shape[0]:
        return None
    mask = np.zeros_like(prev)
    mask[y-side//2:y+side//2,x-side//3:x+side//3] = 255
    pts = cv2.goodFeaturesToTrack(prev,80,.01,3,mask=mask)
    if pts is None or len(pts)<15:
        return None
    delta = np.asarray(pan,np.float32)
    opts = dict(winSize=(21,21),maxLevel=2,flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
    moved,ok,err = cv2.calcOpticalFlowPyrLK(prev,cur,pts,pts+delta,**opts)
    back,valid,_ = cv2.calcOpticalFlowPyrLK(cur,prev,moved,moved-delta,**opts)
    keep = ((ok&valid).ravel().astype(bool)&(np.linalg.norm((back-pts)[:,0],axis=1)<2)
            &(err.ravel()<35))
    vectors = (moved-pts)[keep,0]
    if len(vectors)<max(14,.38*len(pts)):
        return None
    shift = np.median(vectors,axis=0)
    if (np.sum(np.linalg.norm(vectors-shift,axis=1)<4)<max(12,.53*len(vectors))
            or np.linalg.norm(shift-delta)>.36*scale or np.linalg.norm(shift)>.65*scale):
        return None
    return pos+shift


def nearby(row, pos, scale, number):
    indices = []
    for k,(box,_,_,words) in enumerate(row):
        x,y,u,v = box
        if np.linalg.norm(torso(box)-pos)>.6*scale:
            if words.get(number,0)>=.79:
                return None
            continue
        if any(len(word)>=len(number) and word!=number and score>=.8
               for word,score in words.items()):
            return None
        if v-y>=.55*scale:
            indices.append(k)
    if len(indices)>1:
        # A wide duplicate must contain the narrower skater almost entirely.
        if len(indices)!=2:
            return None
        small,big = sorted(indices,key=lambda k:row[k][0][2]-row[k][0][0])
        x,y,u,v = row[small][0]
        l,t,r,b = row[big][0]
        area = max(0,min(u,r)-max(x,l))*max(0,min(v,b)-max(y,t))
        if r-l<1.3*(b-t) or area<.85*(u-x)*(v-y):
            return None
        return [small]
    return indices


def edge_samples(run, rows, tracks, width, number):
    """Accept at most two clipped boxes leading into a confirmed, isolated pan return."""
    first = min(run)
    if first<1 or first+2 not in run:
        return {}
    tid = tracks[first][run[first]]
    boxes = [rows[i][run[i]][0] for i in range(first,first+3)]
    scale = boxes[0][3]-boxes[0][1]
    if scale<=0:
        return {}
    # Measure the inside edge, which stays visible as the outer shoulder leaves the image.
    left = boxes[0][0]<width/2
    def bounds(box):
        return (box[0],box[2]) if left else (width-box[2],width-box[0])
    if bounds(boxes[0])[0]>.35*scale:
        return {}
    positions = [bounds(b)[1] for b in boxes]
    speed = (positions[2]-positions[0])/2
    if not .08*scale<=speed<=.45*scale or abs(positions[1]-positions[0]-speed)>.08*scale:
        return {}
    extra = {}
    previous = positions[0]
    for i in range(first-1,max(-1,first-3),-1):
        if tracks[i].count(tid)!=1:
            break
        k = tracks[i].index(tid)
        box,white,dark,words = rows[i][k]
        outer,inner = bounds(box)
        if (outer!=0 or white<.18 or dark>.6 or words or inner<.3*scale
                or not .68*scale<=box[3]-box[1]<=1.15*scale
                or abs(box[3]-boxes[0][3])>.15*scale or inner>=previous
                or abs(inner-positions[0]+speed*(first-i))>.13*scale
                or nearby(rows[i],torso(box),scale,number)!=[k]):
            break
        extra[i] = k
        previous = inner
    return extra


def recover(images, rows, tracks, pans, number, right, index, fps, crop_targets=None):
    box,white,dark,_ = rows[right][index]
    scale = box[3]-box[1]
    if scale<72 or white<.15 or dark>.65:
        return {}
    reverse = {right:torso(box)}
    for i in range(right-1,min(images)-1,-1):
        if pans[i+1] is None:
            return {}
        pos = step(images[i+1],images[i],reverse[i+1],-np.asarray(pans[i+1]),scale)
        if pos is None:
            return {}
        reverse[i] = pos
        close = nearby(rows[i],pos,scale,number)
        if close is None:
            return {}
        if not close or right-i<.5*fps:
            continue
        k = close[0]
        target,w,d,_ = rows[i][k]
        if (w<.18 or d>.65 or not .85*scale<=target[3]-target[1]<=1.25*scale
                or np.linalg.norm(torso(target)-pos)>.16*scale):
            continue
        if np.linalg.norm(pos-reverse[right])<1.5*scale:
            return {}
        forward = torso(target)
        for j in range(i+1,right+1):
            forward = step(images[j-1],images[j],forward,pans[j],scale)
            if forward is None or np.linalg.norm(forward-reverse[j])>.16*scale:
                return {}
        # Only return a consistent run of existing, isolated team detections.
        tid = tracks[i][k]
        run = {}
        for j in range(i,max(-1,i-round(2.5*fps)),-1):
            if tid not in tracks[j]:
                break
            k = tracks[j].index(tid)
            candidate,w,d,_ = rows[j][k]
            x,y,u,v = candidate
            if (w<.15 or d>.65 or x<=0 or u>=images[right].shape[1]
                    or not .8*scale<=v-y<=1.5*scale
                    or nearby(rows[j],torso(candidate),v-y,number)!=[k]):
                break
            run[j] = k
        if len(run)<.6*fps:
            return {}
        run.update(edge_samples(run,rows,tracks,images[right].shape[1],number))
        if crop_targets is not None:
            for j in range(i+1,min(i+4,right)):
                if tracks[j].count(tid)!=1:
                    break
                k=tracks[j].index(tid)
                box,w,d,words=rows[j][k]
                if (nearby(rows[j],reverse[j],scale,number)!=[k] or words
                        or w<.15 or d>.65 or not .75*scale<=box[3]-box[1]<=1.25*scale):
                    break
                crop_targets[j]=(reverse[j],scale)
        return run
    return {}


def before_pan(video, data, start, end, matches, reads, number, crop_targets=None):
    """Require repeated jersey evidence both before the absence and after re-entry."""
    fps = data['fps']/data['stride']
    if (not 8<=fps<=12 or data['frames']>30*data['fps'] or
            data['width']>1920 or data['height']>1080 or len(reads)<4 or
            'tracklets' not in data or 'transforms' not in data):
        return {}
    tracks = data['tracklets'][start:end]
    rows = data['rows'][start:end]
    pans = data['pans'][start:end]
    ordered = sorted(matches)
    recovered = {}
    for left,right in zip(ordered,ordered[1:]):
        if right-left<4*fps or sum(j<=left and j in matches for j in reads)<2:
            continue
        tid = tracks[right][matches[right]]
        hits = [j for j in reads if right<=j<=right+fps and j in matches
                and tracks[j][matches[j]]==tid and rows[j][matches[j]][3].get(number,0)>=.85]
        if (len(hits)<2 or max(hits)-min(hits)<.15*fps or
                max(rows[j][matches[j]][3][number] for j in hits)<.95):
            continue
        def isolated(j):
            if tid not in tracks[j]:
                return False
            k = tracks[j].index(tid)
            box = rows[j][k][0]
            return nearby(rows[j],torso(box),box[3]-box[1],number)==[k]
        if not all(isolated(j) for j in range(right,max(hits)+1)):
            continue
        first = right-round(1.3*fps)
        images = sample_images(video,start,first,right,data['stride'])
        if images:
            targets = {}
            run = recover(images,rows,tracks,pans,number,right,matches[right],fps,targets)
            if run and min(run)>left+1:
                recovered.update(run)
                if crop_targets is not None:
                    crop_targets.update(targets)
    return recovered


def isolated_box(row, k, scale, number):
    box, white, dark, _ = row[k]
    if (white < 0 or dark > .75 or not .62*scale <= box[3]-box[1] <= 1.25*scale
            or box[2]-box[0] > .72*scale):
        return False
    for j,(other,_,_,words) in enumerate(row):
        if j == k:
            continue
        if words.get(number,0) >= .79 or np.linalg.norm(torso(other)-torso(box)) < .55*scale:
            return False
    return True


def follow_tail(images, rows, tracks, pans, number, left, tid, scale):
    """Return existing boxes only while competing OCR hypotheses share one trajectory."""
    pos = torso(rows[left][tracks[left].index(tid)][0])
    run = {}
    ambiguous = False
    first = set()
    for i in range(left+1,len(rows)):
        if i not in images or tracks[i].count(tid)!=1:
            break
        k = tracks[i].index(tid)
        if not isolated_box(rows[i],k,scale,number):
            break
        pos = step(images[i-1],images[i],pos,pans[i],scale)
        if pos is None or np.linalg.norm(pos-torso(rows[i][k][0])) > .16*scale:
            break
        words = {word for word,score in rows[i][k][3].items()
                 if len(word)==len(number) and score>=.90}
        if i == left+1:
            if len(words)!=1 or number in words or max(rows[i][k][3][w] for w in words)<.95:
                return {}
            first = words
        elif words:
            if not first < words or number in words:
                break
            ambiguous = True
        run[i] = k
    return run if ambiguous else {}


def after_conflict(video, data, start, end, matches, reads, number):
    """Short 10 Hz replay suffix only. Never establish or transfer identity."""
    fps = data['fps']/data['stride']
    if (not matches or len(number)!=2 or not 8<=fps<=12
            or data['frames']>30*data['fps'] or data['width']>1920 or data['height']>1080
            or 'transforms' not in data or 'tracklets' not in data):
        return {}
    rows = data['rows'][start:end]
    tracks = data['tracklets'][start:end]
    left = max(matches)
    if not 2 <= len(rows)-1-left <= 2*fps:
        return {}
    tid = tracks[left][matches[left]]
    hits = [i for i in reads if left-3*fps<=i<=left and i in matches
            and tracks[i][matches[i]]==tid and rows[i][matches[i]][3].get(number,0)>=.85]
    if (len(hits)<2 or max(hits)-min(hits)<.15*fps or
            max(rows[i][matches[i]][3][number] for i in hits)<.95):
        return {}
    box = rows[left][matches[left]][0]
    scale = box[3]-box[1]
    if left<round(.4*fps) or scale<90 or any(i not in matches or tracks[i][matches[i]]!=tid or
                       not isolated_box(rows[i],matches[i],scale,number)
                       for i in range(left-round(.4*fps),left+1)):
        return {}
    images = sample_images(video,start,left,len(rows)-1,data['stride'])
    if not images:
        return {}
    return follow_tail(images,rows,tracks,data['pans'][start:end],number,left,tid,scale)


def sample_images(video, start, first, last, stride):
    """Read detector samples at absolute source frames within a single camera shot."""
    cap = cv2.VideoCapture(str(video))
    try:
        if not cap.set(cv2.CAP_PROP_POS_FRAMES,(start+first)*stride):
            return {}
        images = {}
        for i in range(first,last+1):
            if i!=first:
                for _ in range(stride-1):
                    if not cap.grab():
                        return {}
            ok,frame = cap.read()
            if not ok or cap.get(cv2.CAP_PROP_POS_FRAMES)!=(start+i)*stride+1:
                return {}
            images[i] = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        return images
    finally:
        cap.release()


def short_bridge(images, boxes, pans):
    """Check torso motion both ways using one scale when a skate is cropped."""
    scale = np.median([b[3]-b[1] for b in boxes])
    if scale<60 or any(not .6*scale<=b[3]-b[1]<=1.25*scale for b in boxes):
        return False
    centers = [np.array([(x+u)/2,y+scale/3]) for x,y,u,_ in boxes]
    for start,direction in ((0,1),(3,-1)):
        pos = centers[start]
        for j in range(start+direction,start+4*direction,direction):
            k = j-direction
            pan = pans[max(j,k)]
            if pan is None:
                return False
            pos = step(images[k],images[j],pos,direction*np.asarray(pan),scale)
            if pos is None or np.linalg.norm(pos-centers[j])>.18*scale:
                return False
    return True


def isolated_pan_bridge(video, start, a, rows, tracks, pans, matches, stride, number):
    """Check a persistent track during a rapid pan using screen-relative flow."""
    tid = tracks[a][matches[a]]
    span = range(a,a+4)
    if tracks[a+3][matches[a+3]]!=tid or any(tracks[i].count(tid)!=1 for i in span):
        return {}
    keys = [tracks[i].index(tid) for i in span]
    samples = [rows[i][k] for i,k in zip(span,keys)]
    boxes = [sample[0] for sample in samples]
    scale = float(np.median([v-y for x,y,u,v in boxes]))
    if scale<60 or len(number)!=2:
        return {}
    motion = pans[a+1:a+4]
    if any(p is None or not .4*scale<=abs(p[0])<=scale or abs(p[1])>.2*scale
           or p[0]*motion[0][0]<=0 for p in motion):
        return {}
    for i,k,(box,white,dark,words) in zip(span,keys,samples):
        if (white<.12 or dark>.6 or not isolated_box(rows[i],k,scale,number)
                or any(w!=number and (len(w)>=2 or s>=.9) for w,s in words.items())
                or any(j!=k and np.linalg.norm(torso(other[0])-torso(box))<scale
                       for j,other in enumerate(rows[i]))):
            return {}
    images = sample_images(video,start,a,a+3,stride)
    if not images:
        return {}
    for i in range(a,a+3):
        x,y = torso(boxes[i-a]),torso(boxes[i-a+1])
        if np.linalg.norm(y-x)>.4*scale:
            return {}
        # Start at zero displacement so neither the pan nor a candidate
        # location supplies the motion that we are attempting to verify.
        left = step(images[i],images[i+1],x,np.zeros(2),scale)
        right = step(images[i+1],images[i],y,np.zeros(2),scale)
        if (left is None or right is None or np.linalg.norm(left-y)>.21*scale
                or np.linalg.norm(right-x)>.21*scale
                or np.linalg.norm((left-x)+(right-y))>.05*scale):
            return {}
    return {a+1:keys[1],a+2:keys[2]}


def two_sample_gaps(video, data, start, end, matches, reads, number):
    """Recover two isolated detector boxes on the returning skater's track."""
    stride = data['stride']
    fps = data['fps']/stride
    if (not 8<=fps<=12 or data['frames']>30*data['fps'] or len(reads)<2
            or 'transforms' not in data or 'tracklets' not in data
            or data['width']>1920 or data['height']>1080):
        return {}
    rows = data['rows'][start:end]
    tracks = data['tracklets'][start:end]
    result = {}
    ordered = sorted(matches)
    for a,b in zip(ordered,ordered[1:]):
        if b-a!=3 or a-1 not in matches:
            continue
        if (tracks[a-1][matches[a-1]]==tracks[a][matches[a]]
                and sum(b<=i<=b+5*fps and i in matches and rows[i][matches[i]][3].get(number,0)>=.79
                        for i in reads)>=2):
            bridge = isolated_pan_bridge(video,start,a,rows,tracks,data['pans'][start:end],
                                         matches,stride,number)
            if bridge:
                result.update(bridge)
                continue
        if (tracks[a-1][matches[a-1]]!=tracks[a][matches[a]]
                or sum(a-3*fps<=i<=a and i in matches for i in reads)<2):
            continue
        tid = tracks[b][matches[b]]
        if any(tracks[i].count(tid)!=1 for i in (a+1,a+2)):
            continue
        keys = [matches[a],tracks[a+1].index(tid),tracks[a+2].index(tid),matches[b]]
        samples = [rows[a+j][k] for j,k in enumerate(keys)]
        if any(w<.07 or dark>.65 or words for _,w,dark,words in samples[1:3]):
            continue
        if any(samples[i][1]<.15 or samples[i][2]>.65 for i in (0,3)):
            continue
        boxes = [r[0] for r in samples]
        scale = boxes[-1][3]-boxes[-1][1]
        if any(not isolated_box(rows[a+j],keys[j],scale,number) for j in (1,2,3)):
            continue
        images = sample_images(video,start,a,b,stride)
        if images and short_bridge([images[i] for i in range(a,b+1)],boxes,
                                   data['pans'][start+a:start+b+1]):
            result.update({a+1:keys[1],a+2:keys[2]})
    return result
