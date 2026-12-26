"""Isolated benchmark worker for a user-shared Drive MP4. No arbitrary URLs."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time


def download(data, path):
    file_id = data['drive_id']
    size = data['size']
    if not isinstance(file_id,str) or not re.fullmatch('[A-Za-z0-9_-]{10,100}',file_id):
        raise ValueError('Invalid file identifier')
    if type(size) is not int or not 12 <= size <= 2**31:
        raise ValueError('Invalid length')
    url = 'https://drive.usercontent.google.com/download?export=download&confirm=t&id='+file_id
    with path.open('xb') as out:
        status = subprocess.run(['curl','-q','-fs','--proto','=https','--max-time','180',
                                 '--max-filesize',str(size),url], stdout=out).returncode
    if status or path.stat().st_size != size:
        raise ValueError('Download unsuccessful or incomplete')
    with path.open('rb') as src:
        if hashlib.file_digest(src,'sha256').hexdigest()!=data['sha256']:
            raise ValueError('Source mismatch')


def pack(result):
    meta = {key: result[key] for key in ('source_key','number','fps','frames','width','height','size')}
    meta['marks'] = [[p['frame'],p['track_id'],p['box']] for p in result['points']]
    raw = json.dumps(meta,allow_nan=False,separators=(',',':')).encode()
    return base64.b64encode(gzip.compress(raw)).decode()


def handle(job):
    from broadcast import analyze
    started = time.monotonic()
    data = job['input']
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        video = folder/'source.mp4'
        download(data,video)
        print('Verified source',flush=True)
        def progress(n):
            if n%2==0:
                print('Scan progress',n,'elapsed',round(time.monotonic()-started),flush=True)
        result = analyze(video,folder/'analysis',data['number'],Path(os.environ['PB_YOLOX']),
                         Path(os.environ['PB_OCR']),'cuda',progress)
        return dict(payload=pack(result),seconds=round(time.monotonic()-started,2),
                    samples=len(result['points']),frames=result['frames'])


if __name__ == '__main__':
    import runpod
    os.umask(0o077)
    runpod.serverless.start({'handler':handle})
