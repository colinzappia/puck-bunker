"""Local CPU integration check with a private MP4. No external requests."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from fastapi.testclient import TestClient

from combine import source_key
from service import app, owner
from worker import claim, process


def check(video, number, detector, ocr, *, cache=None, expected=None):
    if not 0 < video.stat().st_size <= 64000000:
        raise ValueError('Use a short private MP4')
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
            PB_ACCEPT_JOBS='1',PB_DEVICE='cpu',PB_ALLOW_GPU='0',PB_PRIVATE=tmp,
            PB_REQUIRE_HEARTBEAT='0',PB_CONTINUITY='1',PB_YOLOX=str(detector.resolve()),
            PB_OCR=str(ocr.resolve()),PB_USD_HOUR='0'), TestClient(app) as client, \
            patch.dict(app.dependency_overrides, {owner: lambda:'local-owner'}):
        r=client.post('/jobs',params=dict(number=number,colour='white',reel='true'),content=video.read_bytes())
        r.raise_for_status()
        key=r.json()['id']
        url='/jobs/'+key
        folder=Path(tmp)/key
        if cache:
            shutil.copytree(cache,folder/'scan-cache')
        row=claim()
        assert row['id']==key and claim() is None
        process(row)
        status=client.get(url).json()
        if status['state']!='done':
            raise RuntimeError((folder/str(row['attempt'])/'worker.log').read_text()[-1200:])
        assert status['reel_available'] and status['progress']==100
        with patch.dict(app.dependency_overrides,{owner:lambda:'unrelated-owner'}):
            for name in ('studio.json','review.mp4','sources.json'):
                assert client.get(url+'/'+name).status_code==404
        result=client.get(url+'/studio.json').json()
        assert result['source_key']==source_key(video) and result['number']==number
        manifest=json.loads((folder/str(row['attempt'])/'analysis/manifest.json').read_text())
        assert manifest['continuity'] is True
        if expected:
            reference=json.loads(expected.read_text())
            assert reference['source_key']==result['source_key'] and reference['points']==result['points']
        if os.getenv('PB_RECHECK')=='1':
            print('Unconfirmed windows',result.get('unconfirmed_windows'))
        if os.getenv('PB_BLUE_LINE')=='1':
            print('Review cues',result['review_cues'])
        mapping=client.get(url+'/sources.json').json()['frames']
        assert [m['source_frame'] for m in mapping if m['marked']]==[p['frame'] for p in result['points']]
        reel=client.get(url+'/review.mp4')
        assert 'no-store' in reel.headers['cache-control']
        count=subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0',
            '-show_entries','stream=nb_read_frames','-of','csv=p=0','pipe:0'],input=reel.content)
        assert int(count)==len(mapping)
        print('Private queue passed',len(result['points']),'markers',len(mapping),'reel frames')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--number',required=True)
    for name in ('detector','ocr','cache','expected'):
        parser.add_argument('--'+name,type=Path,required=name in ('detector','ocr'))
    check(**vars(parser.parse_args()))
