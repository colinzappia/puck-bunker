"""Local browser -> ASGI -> SQLite -> worker -> FFmpeg -> Studio integration.

The test supplies synthetic jersey panels and replaces the person detector
and EasyOCR with a panel detector and Tesseract. No network or paid inference.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

import cv2
import numpy as np
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

WORKER = Path(__file__).resolve().parents[1]/'ai-worker'
sys.path.insert(0,str(WORKER))
from service import app, owner


def fixture(root):
    # Keep test adapters outside the repository and out of the API process.
    (root/'torch.py').write_text('')
    (root/'ultralytics.py').write_text("""
import numpy as np
from types import SimpleNamespace
from panel_tracker import panels

class YOLO:
    def __init__(self, weights):
        pass

    def track(self, frame, **kwargs):
        rects = [[x,y,x+w,y+h+90] for (x,y,w,h),_ in panels(frame)]
        ids = SimpleNamespace(int=lambda:np.arange(len(rects)))
        return [SimpleNamespace(boxes=SimpleNamespace(id=ids,xyxy=np.asarray(rects)))]
""")
    (root/'easyocr.py').write_text("""
from panel_tracker import read_number
class Reader:
    def __init__(self,*args,**kwargs):
        pass
    def readtext(self, image, **kwargs):
        text = read_number(image[7:114,7:154])
        return [([[7,7],[154,114]],text,1.)] if text else []
""")
    raw = root/'fixture.avi'
    writer = cv2.VideoWriter(str(raw),cv2.VideoWriter_fourcc(*'MJPG'),10,(640,360))
    assert writer.isOpened()
    for i in range(10):
        frame = np.full((360,640,3),40,dtype=np.uint8)
        if i not in (4,5):
            x = 80 + i*4
            cv2.rectangle(frame,(x,80),(x+160,200),(240,240,240),-1)
            cv2.rectangle(frame,(x,201),(x+160,290),(180,60,20),-1)
            cv2.putText(frame,'19',(x+24,172),cv2.FONT_HERSHEY_SIMPLEX,
                        2.8,(10,10,10),6,cv2.LINE_AA)
        writer.write(frame)
    writer.release()
    clip = root/'fixture.mp4'
    subprocess.run(['ffmpeg','-v','error','-i',str(raw),'-c:v','libx264',
                    '-pix_fmt','yuv420p',str(clip)],check=True)
    return clip


def run(root, client, browser):
    clip = fixture(root)
    errors = []
    page = browser.new_page()
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda dialog:dialog.accept())
    def respond(route):
        request = route.request
        url = urlsplit(request.url)
        if 'supabase-js' in url.path:
            return route.fulfill(content_type='application/javascript',body="""
            window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{
              session:{user:{id:'fixture'},access_token:'fixture'}}})}})}""")
        if url.hostname=='test.local' and url.path=='/studio':
            return route.fulfill(path=str(WORKER.parent/'studio-editor.html'),content_type='text/html')
        if url.path=='/api/studio-analyze':
            assert request.post_data_json['mode']=='engine_access'
            return route.fulfill(json={'admin':True,'drafts':False})
        if url.hostname=='test.local' and url.path.startswith('/engine/'):
            assert request.headers['authorization']=='Bearer fixture'
            response = client.request(request.method,request.url.split('/engine')[1],
                                      content=request.post_data_buffer)
            assert response.is_success,response.text
            return route.fulfill(status=response.status_code,body=response.content,
                                 content_type=response.headers['content-type'])
        route.abort()
    page.route('**/*',respond)
    page.goto('https://test.local/studio?engine=v2')
    page.fill('#pNum','19')
    page.fill('#pCol','white')
    page.set_input_files('#fileIn',clip)
    page.wait_for_function('curClip()?.w===640')
    assert not page.is_visible('#engineDraft')
    page.click('#engineStart')
    page.wait_for_function("document.querySelector('#engineState').textContent.startsWith('done')")
    key = page.evaluate("sessionStorage.getItem('pbEngineJob')")
    assert page.locator('#engineHistory option').count()==2
    mapping = client.get('/jobs/'+key+'/sources.json').json()['frames']
    assert [p['source_frame'] for p in mapping]==[0,1,2,3,6,7,8,9],mapping
    with page.expect_download() as d:
        page.click('#engineSave')
    assert d.value.path().read_bytes()[4:8]==b'ftyp'
    page.click('#engineReview')
    page.wait_for_function('S.moments.length===2')
    assert page.evaluate('!interp(S.tracks[curClip().id],.45) && !reportData().approved.length')
    assert not errors,errors


with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    root = Path(temp)
    os.environ.update(PB_ACCEPT_JOBS='1',PB_PRIVATE=str(root/'jobs'),PB_STRIDE='1',PB_YOLO=str(root/'ultralytics.py'))
    # Exercise real resumable uploads with a small synthetic video.
    import service
    service.BLOCK = 4096
    app.dependency_overrides[owner] = lambda:'fixture'
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium')
    env = dict(os.environ,PYTHONPATH=temp+os.pathsep+os.getenv('PYTHONPATH',''))
    with TestClient(app) as client, subprocess.Popen([sys.executable,str(WORKER/'worker.py')],env=env) as worker:
        try:
            run(root,client,browser)
        except Exception:
            for log in root.rglob('worker.log'):
                print(log.read_text())
            raise
        finally:
            worker.terminate()
            browser.close()
