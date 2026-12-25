"""Experimental #19 proposal generator for blue/white uniforms.
Use shape to deskew the jersey, then require a separate OCR check.
"""
import cv2
import numpy as np
import math


def proposals(frame):
    gray = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
    height,width = gray.shape
    seen=[]
    for threshold in (80,115,145):
        contours,hier=cv2.findContours(cv2.threshold(gray,threshold,255,cv2.THRESH_BINARY_INV)[1],
                                        cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
        ones=[]
        nines=[]
        if hier is None:
            continue
        for index,contour in enumerate(contours):
            if hier[0,index,3]>=0: continue
            x,y,w,h=cv2.boundingRect(contour)
            if max(w,h)<16 or min(w,h)<3 or y<height*.14 or max(w,h)>height*.28: continue
            center,(a,b),angle=cv2.minAreaRect(contour)
            length,short=max(a,b),min(a,b)
            if short<2 or short>length*.88: continue
            ratio=cv2.contourArea(contour)/(short*length)
            direction=math.radians(angle+(90 if b>a else 0))
            axis=np.array([math.cos(direction),math.sin(direction)])
            digit=(np.array(center),length,short,axis)
            hole=hier[0,index,2]
            if hole<0 and short<length*.42 and ratio>.38:
                ones.append(digit)
            elif hole>=0 and short>length*.17 and ratio>.30:
                if cv2.contourArea(contours[hole])<length*short*.035: continue
                nines.append((*digit,np.array(cv2.minAreaRect(contours[hole])[0])))
        for right,size,breadth,axis,hole in nines:
            # A nine's enclosed loop is above its center.
            if (hole-right)@axis>0: axis=-axis
            if (right-hole)@axis<.055*size: continue
            across=np.array([axis[1],-axis[0]])
            for left,length,thin,other in ones:
                if not .66*size<length<1.45*size or thin>breadth*1.1: continue
                diff=right-left
                if not .18*size<diff@across<.95*size or abs(diff@axis)>.31*size: continue
                if abs(axis@other)<.82: continue
                origin=(left+right)/2
                if any(np.linalg.norm(origin-prev)<size*.35 for prev in seen): continue
                x,y=map(int,origin)
                r=int(1.7*size)
                context=frame[max(0,y-r):y+r,max(0,x-r):x+r]
                hsv=cv2.cvtColor(context,cv2.COLOR_BGR2HSV)
                if np.mean(cv2.inRange(hsv,(95,75,40),(132,255,255)))<5: continue
                # Map both digit centers into a horizontal line, preserving lean.
                top=left-axis*size*.57
                src=np.float32([top,top+diff,top+axis*size*1.14])
                matrix=cv2.getAffineTransform(src,np.float32([[36,0],[86,0],[36,112]]))
                patch=cv2.warpAffine(gray,matrix,(144,112),borderValue=255)
                if np.median(patch)<135: continue
                seen.append(origin)
                yield (x,y,size),patch


class JerseyReader:
    """Local PP-OCRv4 recognition. The model file is supplied by the operator."""
    def __init__(self, path, device='cpu'):
        import onnxruntime as rt
        rt.disable_telemetry_events()
        options=rt.SessionOptions()
        options.intra_op_num_threads=1
        provider = {'cuda':'CUDAExecutionProvider','cpu':'CPUExecutionProvider'}.get(device)
        if provider not in rt.get_available_providers():
            raise ValueError('Requested OCR provider unavailable')
        self.net = rt.InferenceSession(str(path),options,providers=[provider])
        if self.net.get_providers()[0] != provider:
            raise RuntimeError('Unexpected OCR provider fallback')
        self.chars=['']+self.net.get_modelmeta().custom_metadata_map['character'].splitlines()+[' ']
        self.input=self.net.get_inputs()[0].name

    def reads_19(self,patch):
        # Test narrow margins when folds or another jersey touch the panel.
        for lo,hi in ((0,144),(8,125),(12,118)):
            image=cv2.resize(patch[:,lo:hi],(60,48),interpolation=cv2.INTER_AREA)
            tensor=np.repeat(image[None,None],3,axis=1).astype('float32')/127.5-1
            rows=self.net.run(None,{self.input:tensor})[0][0]
            prev=0
            chars=[]
            for row in rows:
                index=row.argmax()
                if index and index!=prev:
                    if row[index]<.90: break
                    chars.append(self.chars[index])
                prev=index
            else:
                if chars==['1','9']: return True
        return False


def follow(frames, start, end):
    """Require continuous optical flow and re-acquisition at the next OCR anchor."""
    x,y,size=start
    u,v,target_size=end
    if not .58 < target_size/size < 1.72: return None
    radius=max(8,int(.65*size))
    mask=np.zeros_like(frames[0])
    cv2.circle(mask,(int(x),int(y)),radius,255,-1)
    points=cv2.goodFeaturesToTrack(frames[0],32,.025,max(2,size*.08),mask=mask)
    if points is None or len(points)<5: return None
    center=np.float32([x,y])
    path=[center]
    for before,after in zip(frames,frames[1:]):
        nxt,ok,err=cv2.calcOpticalFlowPyrLK(before,after,points,None,winSize=(21,21),maxLevel=3)
        if nxt is None: return None
        back,reverse,_=cv2.calcOpticalFlowPyrLK(after,before,nxt,None,winSize=(21,21),maxLevel=3)
        if back is None: return None
        keep=((ok & reverse).ravel()>0) & (np.linalg.norm(back-points,axis=2).ravel()<1.5) & (err.ravel()<32)
        if keep.sum()<5: return None
        shift=(nxt-points)[keep,0,:]
        step=np.median(shift,axis=0)
        if np.linalg.norm(step)>size or np.median(np.linalg.norm(shift-step,axis=1))>max(3,.15*size):
            return None
        center=center+step
        if not (0<=center[0]<before.shape[1] and 0<=center[1]<before.shape[0]): return None
        path.append(center)
        points=nxt[keep]
    if np.linalg.norm(center-[u,v])>max(4,target_size*.45): return None
    path[-1]=np.float32([u,v])
    return path


def source_metadata(video,width,height):
    from hashlib import sha256
    digest=sha256()
    with video.open("rb") as source:
        for chunk in iter(lambda:source.read(1024*1024), b""):
            digest.update(chunk)
    return dict(width=width,height=height,size=video.stat().st_size,sha256=digest.hexdigest())


def small_proposals(frame):
    """Magnify likely blue uniform regions, converting detections to source pixels."""
    height = frame.shape[0]
    hsv = cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv,(99,70,48),(128,255,240))
    mask[:int(.14*height)] = 0
    mask = cv2.morphologyEx(mask,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(3,3)))
    mask = cv2.dilate(mask,cv2.getStructuringElement(cv2.MORPH_RECT,(48,72)))
    contours,_ = cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x,y,w,h = cv2.boundingRect(contour)
        if h<90 or w<53 or h>height*.8:
            continue
        crop = cv2.resize(frame[y:y+h,x:x+w],None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
        for (u,v,size),patch in proposals(crop):
            yield (x+u/2,y+v/2,size/2),patch


def scan(video, reader, stride, magnify=False):
    """Locate candidates sparsely, then verify each nearby frame at native fps."""
    cap=cv2.VideoCapture(str(video))
    fps=cap.get(cv2.CAP_PROP_FPS)
    if not cap.isOpened() or not math.isfinite(fps) or fps<=0 or stride<1:
        cap.release()
        raise ValueError('Invalid clip or stride')
    def detect(frame):
        hits = []
        for search in ((proposals,small_proposals) if magnify else (proposals,)):
            for loc,patch in search(frame):
                if any(math.dist(loc[:2],seen[:2])<.35*min(loc[2],seen[2]) for seen in hits):
                    continue
                if reader.reads_19(patch):
                    hits.append(loc)
        return hits
    seeds=[]
    count=0
    try:
        while cap.grab():
            index=count
            count+=1
            if index%stride: continue
            ok,frame=cap.retrieve()
            if not ok: raise ValueError('Decode failed')
            height,width=frame.shape[:2]
            if detect(frame): seeds.append(index)
        if not count: raise ValueError('Empty clip')
        # Group overlapping refinement intervals to avoid decoding a frame twice.
        regions=[]
        margin=math.ceil(fps*.6)
        for seed in seeds:
            start=max(0,seed-margin)
            stop=min(count,seed+margin+1)
            if regions and start<=regions[-1][1]:
                regions[-1][1]=stop
            else:
                regions.append([start,stop])
        points=[]
        windows=[]
        ambiguous=anchors=0
        for start,stop in regions:
            if not cap.set(cv2.CAP_PROP_POS_FRAMES,start):
                raise ValueError("Cannot seek clip")
            frames=[]
            previous=None
            for index in range(start,stop):
                ok,frame=cap.read()
                if not ok: raise ValueError("Decode failed during refinement")
                height,width=frame.shape[:2]
                hits=detect(frame)
                if len(hits)>1:
                    previous=None
                    ambiguous+=1
                    frames.clear()
                    continue
                if previous is not None and index-previous[0]>fps*.8:
                    previous=None
                    frames.clear()
                if previous is None and not hits: continue
                frames.append(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY))
                if not hits: continue
                anchors+=1
                if previous is not None:
                    first,loc=previous
                    path=follow(frames,loc,hits[0])
                    if path:
                        overlap=bool(windows and windows[-1]['end_frame']==first)
                        if not overlap:
                            windows.append(dict(track_id=len(windows)+1,start_frame=first,samples=0))
                        window=windows[-1]
                        window['end_frame']=index
                        for j,(x,y) in enumerate(path):
                            if overlap and j==0: continue
                            t=first+j
                            points.append(dict(frame=t,t=t/fps,x=float(x)/width,y=float(y)/height,
                                               track_id=window['track_id'],evidence='ocr' if t in (first,index) else 'flow'))
                            window['samples']+=1
                previous=index,hits[0]
                frames=frames[-1:]
    finally:
        cap.release()
    return dict(**source_metadata(video,width,height),video=video.name,fps=fps,number='19',frames=count,stride=1,search_stride=stride,
                status='candidate_review_required' if points else 'unresolved',
                method='blue_white_19',magnify=magnify,coordinate='digit_center',windows=windows,ambiguous_frames=ambiguous,
                points=points,ocr_anchors=anchors,coverage_of_sampled_frames=len(points)/count,
                warning='Number candidates only. Verify the team and player. No inferred shifts or grades.')
