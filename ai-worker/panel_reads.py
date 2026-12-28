"""Supplement broad jersey OCR with tight patches isolated from dark pants."""
import cv2
import numpy as np


def panel_reads(reader, crop):
    h, w = crop.shape[:2]
    if h < 40 or w < 16:
        return {}
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    patches = []
    for angle in (0, -20, 20, 35, -35):
        mat = cv2.getRotationMatrix2D((w/2, h*.3), angle, 1)
        image = cv2.warpAffine(gray, mat, (w,h), borderMode=cv2.BORDER_REPLICATE)
        # Size by height. A wide stance or extended stick can double box width.
        for cx, cy, size in ((.4,.30,.22), (.6,.30,.22), (.48,.26,.19),
                             (.48,.30,.25), (.5,.23,.24)):
            x, y = int(cx*w), int(cy*h)
            a, b = int(size*h*.6), int(size*h*.5)
            patch = image[max(0,y-b):y+b, max(0,x-a):x+a]
            bg = int(np.percentile(patch,90))
            small = cv2.resize(patch,(42,38),interpolation=cv2.INTER_CUBIC)
            patches.append(cv2.copyMakeBorder(small,5,5,7,7,0,value=bg))
    tensor = np.repeat(np.array(patches)[:,None],3,axis=1).astype('float32')/127.5-1
    scores = {}
    for rows in reader.net.run(None,{reader.input:tensor})[0]:
        word, prev, confidence = '', 0, 1.
        for row in rows:
            k = int(row.argmax())
            if k and k != prev:
                word += reader.chars[k]
                confidence = min(confidence,float(row[k]))
            prev = k
        if word.isascii() and word.isdigit() and len(word)==2 and confidence>=.65:
            scores[word] = max(round(confidence,4), scores.get(word,0))
    return scores


def enhance(frame, row, reader, *, shadows=False):
    scores = []
    for (x,y,u,v), white, dark, _ in row:
        scores.append(panel_reads(reader, frame[y:v,x:u])
                      if white>=(-.06 if shadows else .03) and dark<=.8 else {})
    return scores
