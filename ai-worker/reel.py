"""Produce a private silent, frame-exact candidate reel and source frame map."""
import argparse
import json
import math
import os
from pathlib import Path

import cv2


def render(video, result, output):
    if (result['stride'] != 1 or result['method'] not in ('white_blue_v1','broadcast_white_v2') or video.name != result['video']
            or video.stat().st_size != result['size'] or not result['points']):
        raise ValueError('Require matching source and nonempty guarded results')
    points = {p['frame']:p for p in result['points']}
    width, height, fps = result['width'], result['height'], result['fps']
    if len(points)!=len(result['points']) or not set(points).issubset(range(0,result['frames'],result['stride'])):
        raise ValueError('Invalid candidate timeline')
    output.mkdir(parents=True,exist_ok=False)
    source = cv2.VideoCapture(str(video))
    writer = cv2.VideoWriter(str(output/'review.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(width,height))
    mapping = []
    try:
        if not writer.isOpened() or not math.isclose(source.get(cv2.CAP_PROP_FPS),fps):
            raise ValueError('Check source fps and MP4 encoder')
        for i in range(result['frames']):
            ok, frame = source.read()
            if not ok or frame.shape[:2] != (height,width):
                raise ValueError('Video ended early or changed resolution')
            if i not in points:
                continue
            p = points[i]
            x,y,u,v = p['box']
            if not (0<=x<u<=1 and 0<=y<v<=1):
                raise ValueError('Invalid candidate box')
            cv2.rectangle(frame,(int(x*width),int(y*height)),(int(u*width),int(v*height)),(0,210,255),3)
            mapping.append(dict(reel_frame=len(mapping),source_frame=i))
            cv2.putText(frame,f"REVIEW #{result['number']}  {i/fps:.3f}s",(10,height-15),
                        cv2.FONT_HERSHEY_SIMPLEX,.7,(0,140,240),2)
            writer.write(frame)
    finally:
        writer.release()
        source.release()
    (output/'sources.json').write_text(json.dumps(dict(video=video.name,fps=fps,frames=mapping)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('video','result','output'):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    render(args.video,json.loads(args.result.read_text()),args.output)
