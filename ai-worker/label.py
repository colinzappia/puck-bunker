"""Create a private offline two-pass review folder using decoded source frames."""
import argparse
import base64
import json
import math
import os
from pathlib import Path

import cv2

from combine import source_key
from verify import prediction_digest


def prepare(video, result, output, *, standalone=False):
    images = {}
    source = source_key(video)
    if result.get('source_key') and source!=result['source_key']:
        raise ValueError('Source content mismatch')
    if (result.get('colour','white')!='white' or video.name!=result['video'] or video.stat().st_size!=result['size']
            or result['method'] not in ('white_blue_v1','broadcast_white_v2')):
        raise ValueError('Mismatched source or unsupported result')
    cap = cv2.VideoCapture(str(video))
    try:
        if (not math.isclose(cap.get(5),result['fps']) or cap.get(3)!=result['width']
                or cap.get(4)!=result['height']):
            raise ValueError('Source metadata mismatch')
        if standalone:
            output.parent.mkdir(parents=True,exist_ok=True)
        else:
            output.mkdir(parents=True,exist_ok=False)
        for i in range(result['frames']):
            if not cap.grab():
                raise ValueError('Truncated source')
            if i%result['stride']:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError('Failed to decode source frame')
            if standalone:
                ok, webp = cv2.imencode('.webp',frame,[cv2.IMWRITE_WEBP_QUALITY,65])
                if not ok:
                    raise ValueError('Failed to encode review frame')
                images[i] = 'data:image/webp;base64,'+base64.b64encode(webp).decode('ascii')
            elif not cv2.imwrite(str(output/f'{i}.jpg'),frame):
                raise ValueError('Failed to export source frame')
        if cap.grab():
            raise ValueError('Extra source frames')
    finally:
        cap.release()
    meta = {k:result[k] for k in ('video','number','fps','frames','stride')}
    meta['colour'] = 'white'
    meta['source_key'] = source
    meta['prediction_sha256'] = prediction_digest(result)
    meta['predictions'] = {p['frame']:[p['x'],p['y']] for p in result['points']}
    encoded = json.dumps(meta,allow_nan=False).replace('<',r'\u003c')
    template = Path(__file__).with_name('label.template').read_text()
    html = template.replace('__IMAGES__',json.dumps(images)).replace('__DATA__',encoded)
    destination = output if standalone else output/'review.html'
    with destination.open('x',encoding='utf-8') as file:
        file.write(html)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    for arg in ('video','result','output'):
        parser.add_argument(arg,type=Path)
    parser.add_argument('--standalone',action='store_true',help='Embed WebP frames in a single private HTML file for short clips')
    args = parser.parse_args()
    os.umask(0o077)
    prepare(args.video,json.loads(args.result.read_text()),args.output,standalone=args.standalone)
