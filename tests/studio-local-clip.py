"""Run a private MP4 through Studio, the CPU short-clip worker and draft selection.

Run from repository root. Browser requests are intercepted before leaving the
page. Authentication and Claude replies are fixtures. No worker credentials.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import os
import json
import hashlib
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ai-worker'))
from serverless import handle


def check(args):
    pending, errors, drafts = [], [], []
    with sync_playwright() as pw, patch.dict(os.environ, PB_YOLOX=str(args.weights),
            PB_OCR=str(args.ocr), PB_CONTINUITY='1', PB_BLUE_LINE='1'):
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium')
        page = browser.new_page(service_workers='block')
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_default_timeout(90000)

        def respond(route):
            req = route.request
            name = req.url.split('?')[0].split('/')[-1]
            if 'supabase-js' in req.url:
                return route.fulfill(content_type='application/javascript',body=
                    "window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'local',user:{id:'fixture'}}}})}})}")
            if name in ('studio.html','ai-scouting.js','ai-scouting.css','puck-bunker-logo.png','studio-clip.js'):
                return route.fulfill(path=name)
            if name=='index.js':
                return route.fulfill(path='vendor/mp4-muxer/index.js')
            if name!='studio-analyze':
                return route.abort()
            body = req.post_data_json
            mode = body['mode']
            if mode=='engine_access':
                return route.fulfill(json=dict(admin=True,serverless=True,drafts=True,whiteSampleRate=10))
            if mode=='queue_start':
                assert not pending
                pending.append(body)
                return route.fulfill(json={'job':'offline'})
            if mode=='queue_status':
                assert body['job']=='offline'
                if not output:
                    return route.fulfill(json={'status':'IN_PROGRESS'})
                return route.fulfill(json=dict(status='COMPLETED',**output))
            if mode=='moment':
                frames = body['frames']
                refs = [f['frame'] for f in frames]
                assert refs==sorted(set(refs)) and len(refs)>=2
                assert len(set(refs)&set(output['analysis']['ocr_frames']))>=2
                drafts.append(refs)
                return route.fulfill(json=dict(ok=True,result=dict(identity_supported=False,
                    confidence='low',frame_refs=[])))
            raise AssertionError(mode)

        output = {}
        page.route('**/*',respond)
        page.goto('https://test.local/studio.html')
        page.wait_for_function("notice.textContent!=='Checking admin access…'")
        page.fill('#number',args.number)
        page.set_input_files('#file',args.video)
        if args.video.stat().st_size>3000000:
            page.locator('#sampleWhite').evaluate('el=>{el.closest("details").open=true}')
            page.check('#sampleWhite')
        page.click('#start')
        page.check('#autoWrite')
        page.click('#confirmAnalysis button[value="send"]')
        for _ in range(100):
            if pending:
                break
            page.wait_for_timeout(100)
        assert pending, page.inner_text('#status')
        raw = base64.b64decode(pending[0]['video'],validate=True)
        expected = hashlib.sha256(hashlib.sha256(raw).digest()).hexdigest()
        if args.keep:
            args.keep.mkdir(mode=0o700,exist_ok=False)
            (args.keep/'submitted.mp4').write_bytes(raw)
        print('Running local CPU inference',len(raw),'bytes',expected[:12],flush=True)
        # Keep the browser route handlers responsive while CPU inference runs.
        with ThreadPoolExecutor(max_workers=1) as pool:
            job = pool.submit(handle,{'input':pending[0]},device='cpu')
            while not job.done():
                page.wait_for_timeout(200)
            output.update(job.result())
        result = output['analysis']
        assert result['source_key']==expected and result['size']==len(raw)
        if args.keep:
            (args.keep/'analysis.json').write_text(json.dumps(result))
        print('Seconds',output['seconds'],'points',len(result['points']),'reads',result['ocr_frames'],
              'crossing cues',len(result['review_cues']),flush=True)
        if args.video.stat().st_size>3000000:
            assert result['size']<=3000000 and result['fps']==10
        if 'reel' in output:
            if args.keep:
                (args.keep/'review.mp4').write_bytes(base64.b64decode(output['reel'],validate=True))
            subprocess.run(['ffmpeg','-v','error','-xerror','-i','pipe:0','-f','null','-'],
                input=base64.b64decode(output['reel'],validate=True),check=True)
        if result['points']:
            page.wait_for_selector('#results',timeout=30000)
            page.wait_for_function("""/^(First pass complete|No sequence had enough)/.test(
                document.querySelector('#autoStatus').textContent)""",timeout=30000)
            if drafts:
                assert 'withheld for uncertain identity' in page.inner_text('#autoStatus')
        else:
            page.wait_for_function("document.querySelector('#status').textContent.includes('No confirmed')",
                                   timeout=30000)
        if args.require_draft:
            assert drafts, page.locator('#autoStatus').text_content()
        print('Draft frames',drafts)
        assert not errors, errors
        assert page.is_hidden('#print') or page.is_disabled('#print')
        browser.close()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('video','weights','ocr'):
        parser.add_argument(key,type=Path)
    parser.add_argument('number')
    parser.add_argument('--keep',type=Path,help='New private output directory outside the repository')
    parser.add_argument('--require-draft',action='store_true')
    check(parser.parse_args())
