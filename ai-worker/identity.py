"""CPU research path for white/blue vs black/gold footage."""
import math
import cv2
import numpy as np


def uniform(image):
    h, w = image.shape[:2]
    torso = image[h//6:3*h//5, w//5:4*w//5]
    hue, sat, val = cv2.split(cv2.cvtColor(torso, cv2.COLOR_BGR2HSV))
    white = (sat < 68) & (val > 135)
    blue = (hue >= 98) & (hue <= 130) & (sat > 90) & (val > 65)
    return tuple(float(np.mean(mask)) for mask in (white, blue, val < 80))


def classify(features):
    white, blue, dark = features
    if white >= .18 and blue >= .045 and dark < .48:
        return 'white_blue'
    if dark >= .55 and white < .15 and blue < .045:
        return 'dark'
    return 'unknown'


def home(features):
    return classify(features)=='white_blue'


def continuous(a, b):
    x, y, w, h, features = a
    u, v, width, height, other = b
    return (math.hypot(x-u, y-v) < .55*min(h,height)
            and .65 < h/height < 1.55 and .5 < w/width < 2
            and sum(abs(i-j) for i,j in zip(features,other)) < .55)


def recognize(reader, image):
    h, w = image.shape[:2]
    if h < 60:
        return {}
    reads = {}
    for angle in (0, -20, 20):
        transform = cv2.getRotationMatrix2D((w/2,h/2),angle,1)
        crop = cv2.warpAffine(image, transform, (w,h)) if angle else image
        for polygon, text, confidence in reader.readtext(
                crop, allowlist='0123456789', canvas_size=640, mag_ratio=min(3,450/h)):
            if not text or len(text)>2:
                continue
            center = cv2.invertAffineTransform(transform) @ [*np.mean(polygon,axis=0),1]
            if .08*w < center[0] < .92*w and .09*h < center[1] < .68*h:
                reads[text] = max(reads.get(text,0),float(confidence))
    return reads


class Guard:
    def __init__(self, number, fps, stride):
        self.number = str(number)
        self.fps = fps
        self.stride = stride
        self.last = {}
        self.serial = 0
        self.detections = []
        self.previous = None

    def sample(self, frame, index, boxes, reader, tracks, votes):
        thumb = cv2.resize(frame,(64,36),interpolation=cv2.INTER_AREA)
        if self.previous is not None and cv2.absdiff(thumb,self.previous).mean() > 36:
            self.last.clear()
        self.previous = thumb
        height,width = frame.shape[:2]
        current = {}
        for tid, rect in boxes:
            x,y,u,v = map(int,rect)
            x,y,u,v = max(x,0),max(y,0),min(u,width),min(v,height)
            w,h = u-x,v-y
            if w<12 or h<40:
                continue
            image = frame[y:v,x:u]
            features = uniform(image)
            team = classify(features)
            self.detections.append(dict(frame=index,tracker=int(tid),team=team,
                                        box=[x/width,y/height,u/width,v/height]))
            if team!='white_blue':
                continue
            state = ((x+u)/2,(y+v)/2,w,h,features)
            current[tid] = (state, image, [x/width,y/height,u/width,v/height])
        # Associate adjacent fragments only when both assignments are unique.
        # Never reuse an ID across missing team evidence or a camera cut.
        links = {tid:[old for old,(past,_,_) in self.last.items()
                      if continuous(past,state)]
                 for tid,(state,_,_) in current.items()}
        updated = {}
        pending = []
        for tid,(state,image,box) in current.items():
            if any(k!=tid and continuous(state,s) for k,(s,_,_) in current.items()):
                continue
            matches = links[tid]
            if len(matches)>1 or (matches and sum(matches[0] in ids for ids in links.values())>1):
                continue
            prior = self.last[matches[0]] if matches else None
            if prior and matches[0]!=tid and (tid in self.last or matches[0] in current):
                continue
            if prior:
                _, segment, last_read = prior
            else:
                self.serial += 1
                segment, last_read = self.serial, -math.inf
            reads = {}
            if index-last_read >= .15*self.fps:
                reads = reader.jersey(image) if hasattr(reader,"jersey") else recognize(reader,image)
                # If the second view is unreadable, try once on the next
                # sample. Keep the minimum spacing between successful votes.
                anchors = votes.get(segment, [])
                retry = (not reads and anchors and last_read == anchors[-1]
                         and index-anchors[-1] <= 1.5*self.fps)
                last_read = index-.15*self.fps+self.stride/2 if retry else index
            if any(k!=self.number and len(k)>=len(self.number) and c>=.8 for k,c in reads.items()):
                continue
            updated[tid] = (state,segment,last_read)
            pending.append((segment,dict(frame=index,t=index/self.fps,x=state[0]/width,
                y=state[1]/height,box=box,tracker=int(tid),uniform=state[-1],reads=reads)))
        self.last = updated
        hits = [seg for seg,p in pending if p['reads'].get(self.number,0)>=.75]
        if len(hits)>1:
            self.last.clear()
            return 1
        for seg,p in pending:
            tracks[seg].append(p)
            if seg in hits:
                votes[seg].append(index)
        return 0
