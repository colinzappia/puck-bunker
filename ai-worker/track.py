"""Experimental offline automatic jersey-seeded tracking. No manual seed.
Requires a licensed detector checkpoint and OCR model. Not validated on hockey.
"""
from evidence import review, report
import argparse, json, math
from collections import defaultdict
from pathlib import Path

def run(video, number, weights, output, stride=3, colour="white"):
    import cv2
    import numpy as np
    import easyocr
    from ultralytics import YOLO
    detector = YOLO(weights)
    import torch
    reader = easyocr.Reader(["en"], gpu=torch.cuda.is_available())
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError(f"Cannot open {video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not math.isfinite(fps) or fps <= 0:
        cap.release()
        raise ValueError("Invalid frame rate")
    width, height = int(cap.get(3)), int(cap.get(4))
    tracks = defaultdict(list)
    votes = defaultdict(list)
    frame_index = -1
    try:
        while True:
            ok, frame = cap.read()
            if not ok: break
            frame_index += 1
            if frame_index % stride: continue
            result = detector.track(frame, persist=True, tracker="botsort.yaml",
                                    classes=[0], conf=.35, verbose=False)[0]
            if result.boxes is None or result.boxes.id is None: continue
            for box, tid in zip(result.boxes.xyxy.cpu().numpy(), result.boxes.id.int().cpu().tolist()):
                x1,y1,x2,y2 = map(int, box)
                x1,y1=max(0,x1),max(0,y1)
                x2,y2=min(width,x2),min(height,y2)
                if x2<=x1 or y2<=y1: continue
                tracks[tid].append({"frame":frame_index,"t":frame_index/fps,
                    "x":(x1+x2)/2/width,"y":y2/height})
                if len(tracks[tid]) % 5 != 1 or y2-y1 < 45: continue
                crop=frame[y1:y1+int((y2-y1)*.65),x1:x2]
                if crop.size==0: continue
                hsv=cv2.cvtColor(crop,cv2.COLOR_BGR2HSV)
                white=float(np.mean((hsv[:,:,1]<65)&(hsv[:,:,2]>150)))
                if colour=="white" and white<.20: continue
                crop=cv2.resize(crop,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
                for _, value, confidence in reader.readtext(crop,allowlist="0123456789"):
                    if confidence>=.75 and value==str(number):
                        votes[tid].append(frame_index)
                        break
    finally:
        cap.release()
    # Only emit points near repeated independent OCR anchors. Never bridge long
    # occlusions or claim a tracker ID is an identity for the entire shift.
    points,windows,ambiguous=review(tracks,votes,fps,stride)
    result={"video":Path(video).name,"fps":fps,"number":str(number),
            "status":"candidate_review_required" if points else "unresolved",
            "windows":windows,"ambiguous_frames":ambiguous,"points":points,"ocr_anchors":sum(map(len,votes.values())),
            "coverage_of_sampled_frames":len(points)/max(1,frame_index//stride+1),
            "warning":"Experimental OCR evidence, not verified identity or shift boundaries."}
    Path(output).write_text(json.dumps(result,indent=2))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("videos",nargs="+")
    p.add_argument("--number",required=True)
    p.add_argument("--weights",required=True)
    p.add_argument("--output-dir",required=True)
    p.add_argument("--stride",type=int,default=3)
    p.add_argument("--report",action="store_true",help="Require verified PB_BIRTHDATE and write private review notes")
    a=p.parse_args()
    import os
    if a.report:
        from datetime import date
        dob=os.environ.get("PB_BIRTHDATE","")
        if not (len(dob)==10 and "2008-09-16"<=dob<="2009-09-15" and date.fromisoformat(dob).isoformat()==dob):
            p.error("Eligible PB_BIRTHDATE required")
    if not a.number.isdigit() or len(a.number)>2: p.error("Invalid jersey number")
    if a.stride<1: p.error("stride must be positive")
    out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)
    for i,video in enumerate(a.videos):
        result=run(video,a.number,a.weights,out/f"{i+1:03d}.json",a.stride)
        if a.report:
            (out/f"{i+1:03d}.txt").write_text(report(result,dob))
