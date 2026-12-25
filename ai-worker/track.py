"""Experimental offline automatic jersey-seeded tracking. No manual seed.
Requires a licensed detector checkpoint and OCR model. Not validated on hockey.
"""
from evidence import review, report, review_cues
import os
import argparse, json, math
from collections import defaultdict
from pathlib import Path

def run(video, number, weights, output, stride=3, colour="white", guarded=False, jersey_weights=None):
    import cv2
    import numpy as np
    if stride < 1:
        raise ValueError("stride must be positive")
    if jersey_weights and (not guarded or not weights):
        raise ValueError("PARSeq requires guarded person detection")
    if weights is None:
        from panel_tracker import PanelTracker
        panel_tracker = PanelTracker(number)
    else:
        from ultralytics import YOLO
        detector = YOLO(weights)
        import torch
        if jersey_weights:
            from jersey_reader import JerseyReader
            reader = JerseyReader(jersey_weights)
        else:
            import easyocr
            reader = easyocr.Reader(["en"], gpu=not guarded and torch.cuda.is_available())
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError(f"Cannot open {video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not math.isfinite(fps) or fps <= 0:
        cap.release()
        raise ValueError("Invalid frame rate")
    width, height = int(cap.get(3)), int(cap.get(4))
    if guarded:
        from identity import Guard
        guard = Guard(number,fps,stride)
    tracks = defaultdict(list)
    votes = defaultdict(list)
    frame_index = -1
    duplicate_frames = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok: break
            frame_index += 1
            if frame_index % stride: continue
            if weights is None:
                matches = panel_tracker.sample(frame)
                if len(matches)>1:
                    duplicate_frames += 1
                    continue
                for tid,(x,y,w,h) in matches.items():
                    tracks[tid].append({"frame":frame_index,"t":frame_index/fps,
                        "x":(x+w/2)/width,"y":(y+h/2)/height})
                    votes[tid].append(frame_index)
                continue
            if guarded:
                boxes = detector.track(frame,persist=True,tracker="botsort.yaml",device=os.getenv("PB_DEVICE","cpu"),
                    classes=[0],conf=.2,imgsz=960,verbose=False)[0].boxes
                pairs = [] if boxes is None or boxes.id is None else zip(
                    boxes.id.int().tolist(),boxes.xyxy.tolist())
                duplicate_frames += guard.sample(frame,frame_index,pairs,reader,tracks,votes)
                continue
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
    if frame_index < 0:
        raise ValueError("No decodable frames")
    # Only emit points near repeated independent OCR anchors. Never bridge long
    # occlusions or claim a tracker ID is an identity for the entire shift.
    points,windows,ambiguous=review(tracks,votes,fps,stride)
    result={"video":Path(video).name,"fps":fps,"number":str(number),
            "frames":frame_index+1,"stride":stride,
            "status":"candidate_review_required" if points else "unresolved",
            "method":"number_panel" if weights is None else "person_detector",
            "coordinate":"panel_center" if weights is None else "box_bottom_center",
            "windows":windows,"ambiguous_frames":ambiguous+duplicate_frames,"points":points,"ocr_anchors":sum(map(len,votes.values())),
            "coverage_of_sampled_frames":len(points)/max(1,frame_index//stride+1),
            "warning":"Experimental OCR evidence, not verified identity or shift boundaries."}
    if guarded:
        result.update(players=guard.detections,reader="parseq_hybrid" if jersey_weights else "easyocr",method="white_blue_v1",coordinate="box_center",
                      size=Path(video).stat().st_size, width=width,height=height)
    Path(output).write_text(json.dumps(result,indent=2))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("videos",nargs="+")
    p.add_argument("--number",required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--weights",help="Path to compatible person detector weights")
    mode.add_argument("--jersey19",type=Path,help="PP-OCRv4 recognition ONNX for blue/white #19 pilot")
    mode.add_argument("--panels",action="store_true",help="CPU OCR for close-ups with isolated white number panels")
    p.add_argument("--output-dir",required=True)
    p.add_argument("--stride",type=int,default=3)
    p.add_argument("--magnify",action="store_true",help="Also inspect enlarged blue regions in --jersey19 mode")
    p.add_argument("--jersey-weights",help="Optional PARSeq state dictionary for --white-blue")
    p.add_argument("--white-blue",action="store_true",help="Experimental CPU identity guard for white/blue uniforms")
    p.add_argument("--report",action="store_true",help="Require verified PB_BIRTHDATE and write private review notes")
    a=p.parse_args()
    if a.magnify and not a.jersey19: p.error("--magnify requires --jersey19")
    if a.white_blue and not a.weights: p.error("--white-blue requires weights")
    if a.jersey_weights and not a.white_blue: p.error("--jersey-weights requires --white-blue")
    import os
    os.umask(0o077)
    if a.report:
        from evidence import eligible_date
        dob=os.environ.pop("PB_BIRTHDATE","")
        if not eligible_date(dob):
            p.error("Eligible PB_BIRTHDATE required")
    if not a.number.isascii() or not a.number.isdigit() or len(a.number)>2: p.error("Invalid jersey number")
    if a.stride<1: p.error("stride must be positive")
    out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)
    if a.jersey19:
        if a.number!="19": p.error("Pilot reader requires number 19")
        import cv2
        from jersey import scan, JerseyReader
        cv2.setNumThreads(1)
        reader=JerseyReader(a.jersey19)
    for i,video in enumerate(a.videos):
        dest=out/f"{i+1:03d}.json"
        if a.jersey19:
            result=scan(Path(video),reader,a.stride,magnify=a.magnify)
            dest.write_text(json.dumps(result,indent=2))
        else:
            result=run(video,a.number,a.weights,dest,a.stride,guarded=a.white_blue,jersey_weights=a.jersey_weights)
        if a.report:
            (out/f"{i+1:03d}.txt").write_text(report(result,dob))
            (out/f"{i+1:03d}.vtt").write_text(review_cues(result,dob))
