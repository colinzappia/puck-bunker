"""Broadcast hockey analysis with YOLOX raw COCO output and PP-OCRv4."""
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
    def __init__(self, path):
        from jersey import JerseyReader
        self.reader = JerseyReader(path)

    def __call__(self, crop):
        h,w = crop.shape[:2]
        if h<40 or w<16:
            return {}
        gray = cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
        output = {}
        for angle in (0, -22, 22):
            mat = cv2.getRotationMatrix2D((w/2,h*.27),angle,1)
            img = cv2.warpAffine(gray,mat,(w,h),borderMode=cv2.BORDER_REPLICATE)
            for left,top,right,bot in ((.15,.1,.9,.46),(.28,.15,.77,.42)):
                patch = img[int(h*top):int(h*bot),int(w*left):int(w*right)]
                patch = cv2.resize(patch,(56,48),interpolation=cv2.INTER_CUBIC)
                tensor = np.repeat(patch[None,None],3,axis=1).astype('float32')/127.5-1
                rows = self.reader.net.run(None,{self.reader.input:tensor})[0][0]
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


def camera(prev, frame):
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
    return (matrix@np.array([w/2,h/2,1])-[w/2,h/2]).tolist()


def center(box):
    x,y,u,v = box
    return np.array([(x+u)/2,(y+v)/2])


def height(box):
    return box[3]-box[1]


def support(rows, pans, number, fps):
    """Track outward from unique repeated OCR hits. Never mark predicted positions."""
    seeds = {}
    blocked = set()
    for i,row in enumerate(rows):
        hits = [k for k,(_,white,dark,reads) in enumerate(row)
                if white>=.12 and dark<=.7 and reads.get(number,0)>=.79]
        if len(hits)>1:
            blocked.add(i)
        elif hits:
            seeds[i] = hits[0]

    def walk(start, direction):
        last = start
        box = rows[start][seeds[start]][0]
        pos = center(box)
        velocity = np.zeros(2)
        typical = height(box)
        screen_velocity = np.zeros(2)
        paths = {start:seeds[start]}
        pan = np.zeros(2)
        for i in range(start+direction,len(rows) if direction>0 else -1,direction):
            gap = abs(i-last)
            if gap>max(2,round(.8*fps)) or i in blocked or abs(i-start)>fps*12:
                break
            shift = pans[max(i,i-direction)]
            if shift is not None:
                pan += np.array(shift)*direction
            expected = pos + velocity*gap + pan
            if gap>1:
                expected[0] = .5*expected[0]+.5*(pos[0]+screen_velocity[0]*gap)
                expected[1] = pos[1]+velocity[1]+pan[1]
            choices = []
            for k,(candidate,white,dark,reads) in enumerate(rows[i]):
                h = max(height(box), typical) if gap>1 else height(box)
                ratio = height(candidate)/h
                if not .52<ratio<1.8 or white<.105 or dark>.72:
                    continue
                dist = np.linalg.norm(center(candidate)-expected)/h
                if gap==1 and len(paths)>2:
                    screen_error = np.linalg.norm(center(candidate)-pos-screen_velocity)/h
                    dist = .55*dist+.45*screen_error
                cost = dist+.36*abs(math.log(ratio))+.35*max(.4-white,0)
                if cost<.92+.23*(gap-1):
                    choices.append((cost,k))
            choices.sort()
            if not choices:
                continue
            cost,k = choices[0]
            if len(choices)>1 and choices[1][0]-cost<.13:
                break
            if i in seeds and k!=seeds[i]:
                break
            candidate,_,_,reads = rows[i][k]
            if any(len(word)>=len(number) and word!=number and p>=.85 for word,p in reads.items()):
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
        path = {**walk(start,1),**walk(start,-1)}
        if not any(0<abs(i-start)<=fps*1.5 and seeds.get(i)==k for i,k in path.items()):
            continue
        accepted.append(start)
        for i,k in path.items():
            paths.setdefault(i,[]).append(k)
    return {i:v[0] for i,v in sorted(paths.items()) if len(v)>=2 and len(set(v))==1},accepted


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


def scan(video, detector, reader, device='cpu', progress=None):
    cv2.setNumThreads(2)
    detect,read = Detector(detector,device),Numbers(reader)
    cap = cv2.VideoCapture(str(video))
    rows,pans,cuts = [],[],[]
    prev = None
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if not 4<=fps<=120 or not cap.isOpened():
            raise ValueError('Expected constant rate video at 4–120 fps')
        stride = max(1,int(fps/5))
        count = 0
        while cap.grab():
            index = count
            count += 1
            if index%stride:
                continue
            ok,frame = cap.retrieve()
            if not ok:
                raise ValueError('Undecodable frame')
            h,w = frame.shape[:2]
            gray = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
            # Match grayscale decoding across image and video inputs.
            if prev is not None and cv2.absdiff(cv2.resize(prev,(64,36)),cv2.resize(gray,(64,36))).mean()>42:
                cuts.append(len(rows))
            pans.append(camera(prev,gray) if prev is not None else [0,0])
            rows.append(observe(frame,detect,read))
            prev = gray
            if progress and total>0:
                progress(min(74,15+int(59*count/total)))
        if not count or (total>0 and total!=count):
            raise ValueError('Empty or truncated video')
    finally:
        cap.release()
    return dict(rows=rows,pans=pans,cuts=cuts,width=w,height=h,frames=count,fps=fps,stride=stride)


def resolve(video, observations, number):
    from combine import source_key, opportunities
    from dense import refine
    from evidence import group_windows

    rows,pans = observations['rows'],observations['pans']
    fps,stride = observations['fps'],observations['stride']
    w,h = observations['width'],observations['height']
    points,anchors = [],[]
    bounds = [0,*observations['cuts'],len(rows)]
    segment = 0
    for start,end in zip(bounds,bounds[1:]):
        matches,reads = support(rows[start:end],pans[start:end],number,fps/stride)
        anchors.extend((start+i)*stride for i in reads)
        previous = None
        for j,k in matches.items():
            i = start+j
            box,white,dark,numbers = rows[i][k]
            # Suppress truncated detections during player crossings.
            neighbors = [height(rows[start+m][matches[m]][0])
                         for m in range(j-2,j+3) if m!=j and m in matches]
            if len(neighbors)>=2 and height(box)<.65*np.median(neighbors):
                continue
            if previous is None or i!=previous+1:
                segment += 1
            previous = i
            x,y = center(box)
            points.append(dict(frame=i*stride,t=i*stride/fps,x=float(x/w),y=float(y/h),
                               box=(np.array(box)/[w,h,w,h]).tolist(),track_id=segment,
                               reads=numbers,uniform=[white,dark],source='detector'))
    result = dict(method='broadcast_white_v2',coordinate='box_center',size=video.stat().st_size,
                  source_key=source_key(video),video=video.name,number=number,points=points,
                  fps=fps,frames=observations['frames'],stride=stride,width=w,height=h,
                  ocr_frames=anchors,detector_stride=stride,
                  status='candidate_review_required' if points else 'unresolved')
    if stride>1:
        result = refine(video,result)
    result['windows'] = group_windows(result['points'],1)
    result['review_groups'] = opportunities(result['windows'],fps)
    return result


def analyze(video,folder,number,weights,ocr,device='cpu',progress=None):
    """Run locally or inside an isolated job attempt, without manual seeds."""
    import hashlib
    from pathlib import Path
    from game import write_json
    from combine import source_key
    if not number.isascii() or not number.isdigit() or len(number)>2:
        raise ValueError('Expected one or two jersey digits')
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    source = source_key(video)
    code = hashlib.sha256()
    for name in ('broadcast.py','combine.py','dense.py','jersey.py','evidence.py'):
        code.update(Path(__file__).with_name(name).read_bytes())
    observations = scan(video,weights,ocr,device,progress)
    result = resolve(video,observations,number)
    if result['source_key']!=source:
        raise ValueError('Source changed during processing')
    manifest = dict(method=result['method'],video=video.name,number=number,code=code.hexdigest(),
                    stride=observations['stride'],device=device,
                    fingerprints=[source,source_key(weights),source_key(ocr),None])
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
    parser.add_argument('--number',required=True)
    parser.add_argument('--weights',type=Path,required=True)
    parser.add_argument('--ocr',type=Path,required=True)
    parser.add_argument('--device',choices=['cpu','cuda'],default='cpu')
    args=parser.parse_args()
    result=analyze(**vars(args))
    print(result['status'],len(result['points']),'candidate frames')
