"""Create a private offline two-pass review folder using decoded source frames."""
import argparse
import json
import math
import os
from pathlib import Path

import cv2

from combine import source_key
from verify import prediction_digest


def prepare(video, result, output):
    source = source_key(video)
    if result.get('source_key') and source!=result['source_key']:
        raise ValueError('Source content mismatch')
    if (video.name!=result['video'] or video.stat().st_size!=result['size']
            or result['method'] not in ('white_blue_v1','broadcast_white_v2')):
        raise ValueError('Mismatched source or unsupported result')
    cap = cv2.VideoCapture(str(video))
    try:
        if (not math.isclose(cap.get(5),result['fps']) or cap.get(3)!=result['width']
                or cap.get(4)!=result['height']):
            raise ValueError('Source metadata mismatch')
        output.mkdir(parents=True,exist_ok=False)
        for i in range(result['frames']):
            if not cap.grab():
                raise ValueError('Truncated source')
            if i%result['stride']:
                continue
            ok, frame = cap.retrieve()
            if not ok or not cv2.imwrite(str(output/f'{i}.jpg'),frame):
                raise ValueError('Failed to export source frame')
        if cap.grab():
            raise ValueError('Extra source frames')
    finally:
        cap.release()
    meta = {k:result[k] for k in ('video','number','fps','frames','stride')}
    meta['source_key'] = source
    meta['prediction_sha256'] = prediction_digest(result)
    meta['predictions'] = {p['frame']:[p['x'],p['y']] for p in result['points']}
    encoded = json.dumps(meta,allow_nan=False).replace('<',r'\u003c')
    template = Path(__file__).with_name('label.template').read_text()
    (output/'review.html').write_text(template.replace('__DATA__',encoded))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    for arg in ('video','result','output'):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    prepare(args.video,json.loads(args.result.read_text()),args.output)
