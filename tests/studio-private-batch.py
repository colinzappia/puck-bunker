"""Offline Studio to private CPU queue check. Run at repository root with PYTHONPATH=ai-worker."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from service import app, owner
from worker import claim, process


def check(source, number, weights, ocr):
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
            PB_ACCEPT_JOBS='1',PB_DEVICE='cpu',PB_ALLOW_GPU='0',PB_PRIVATE=tmp,
            PB_REQUIRE_HEARTBEAT='0',PB_CONTINUITY='1',PB_YOLOX=str(weights.resolve()),
            PB_OCR=str(ocr.resolve()),PB_USD_HOUR='0'), TestClient(app) as client, \
            patch.dict(app.dependency_overrides,{owner:lambda:'local-owner'}),sync_playwright() as pw:
        blank=Path(tmp)/'blank.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=white:s=480x270:r=10:d=0.4',
                        '-c:v','libx264',str(blank)],check=True)
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium')
        page=browser.new_page()
        page.set_default_timeout(1800000)
        errors,completed=[],[]
        page.on('pageerror',lambda e:errors.append(str(e)))

        def route_local(route):
            req=route.request
            name=req.url.split('/')[-1]
            if 'supabase-js' in req.url:
                return route.fulfill(content_type='application/javascript',
                    body="window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'test',user:{id:'fixture'}}}})}})}")
            if name in ('studio.html','ai-scouting.js','ai-scouting.css','puck-bunker-logo.png'):
                return route.fulfill(path=name)
            if name=='studio-analyze':
                assert req.post_data_json['mode']=='engine_access'
                return route.fulfill(json={'admin':True,'serverless':False,'drafts':False})
            if req.url.startswith('https://test.local/engine/jobs'):
                path=req.url.removeprefix('https://test.local/engine')
                response=client.request(req.method,path,content=req.post_data_buffer)
                response.raise_for_status()
                if path.startswith('/jobs/upload?') and response.json().get('id'):
                    job=claim()
                    assert job['id']==response.json()['id']
                    assert (Path(tmp)/job['id']/'source.mp4').read_bytes()==[blank,source][len(completed)].read_bytes()
                    process(job)
                    completed.append(job['id'])
                return route.fulfill(status=response.status_code,body=response.content,
                                     content_type=response.headers['content-type'])
            route.abort()

        page.route('**/*',route_local)
        page.goto('https://test.local/studio.html')
        page.wait_for_selector('#workspace')
        page.fill('#number',number)
        page.set_input_files('#file',[blank,blank,source])
        page.click('#start')
        assert not completed
        assert 'original MP4' in page.inner_text('#uploadTerms')
        page.click('#confirmAnalysis button[value="send"]')
        page.wait_for_function('batch.length===3&&!running&&batch.every(i=>i.status!=="Waiting")')
        print(page.inner_text('#queueList'),flush=True)
        assert len(completed)==2 and not errors,errors
        assert 'Duplicate skipped' in page.inner_text('#queueList')
        assert 'No confirmed matches' in page.inner_text('#queueList')
        assert page.is_visible('#results')
        assert page.evaluate('job===viewing.privateJob&&file===viewing.original')
        with page.expect_download(timeout=20000) as download:
            page.click('#save')
        reel=download.value.path()
        response=client.get('/jobs/'+completed[-1]+'/review.mp4')
        response.raise_for_status()
        assert reel.read_bytes()==response.content
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(reel),'-f','null','-'],check=True)
        print('Verified original files, job selection and reel download',flush=True)
        browser.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--number',required=True)
    parser.add_argument('--weights',type=Path,required=True)
    parser.add_argument('--ocr',type=Path,required=True)
    check(**vars(parser.parse_args()))
