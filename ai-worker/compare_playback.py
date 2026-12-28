"""Make a private, self-contained video comparison. No labels or network required."""
import argparse
import base64
import json
import math
import os
from pathlib import Path

import cv2

from combine import source_key


def export(video, baseline, trial, output):
    key = source_key(video)
    cap = cv2.VideoCapture(str(video))
    try:
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not 0 < frames <= 3600 or not 4 <= fps <= 120:
            raise ValueError('Use a short playable clip')
    finally:
        cap.release()
    if video.suffix.lower()!='.mp4' or video.stat().st_size>64*1024**2:
        raise ValueError('Use a browser-compatible MP4 up to 64 MiB')
    data = dict(fps=fps,frames=frames,number=baseline['number'],tracks=[])
    for run in (baseline,trial):
        if (run.get('source_key')!=key or run['number']!=baseline['number']
                or run.get('colour','white')!=baseline.get('colour','white')
                or not math.isclose(run['fps'],fps) or run['frames']!=frames
                or run['stride']!=1):
            raise ValueError('Mismatched source, player or frame timeline')
        positions = [None]*frames
        for p in run['points']:
            f = p['frame']
            if (type(f) is not int or not 0<=f<frames or positions[f] is not None
                    or not 0<=p['x']<=1 or not 0<=p['y']<=1):
                raise ValueError('Invalid marker')
            positions[f] = [p['x'],p['y']]
        data['tracks'].append(positions)
    template = Path(__file__).with_name('compare_playback.template').read_text()
    encoded = json.dumps(data,allow_nan=False).replace('<',r'\u003c')
    body = template.replace('__DATA__',encoded).replace('__VIDEO__',base64.b64encode(video.read_bytes()).decode())
    with output.open('x',encoding='utf8') as handle:
        handle.write(body)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('video','baseline','trial','output'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    os.umask(0o077)
    export(args.video,json.loads(args.baseline.read_text()),json.loads(args.trial.read_text()),args.output)
