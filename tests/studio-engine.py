"""Offline Chromium smoke test with fake Supabase and engine responses."""
import hashlib
import subprocess
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright


with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    path = Path(temp)/'clip.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=white:s=320x240:r=10:d=1',
                    '-c:v','libx264',str(path)],check=True)
    video = path.read_bytes()
    key = hashlib.sha256(hashlib.sha256(video).digest()).hexdigest()
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium')
    page = browser.new_page()
    errors = []
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(5000)
    def respond(route):
        url = route.request.url
        if 'supabase-js' in url:
            return route.fulfill(content_type='application/javascript',body="""
            window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{
              session:{user:{id:'test'},access_token:'fake'}}})}})}""")
        if url.startswith('https://test.local/studio'):
            return route.fulfill(path='studio.html',content_type='text/html')
        if url.startswith('https://test.local/engine/jobs'):
            assert route.request.headers['authorization']=='Bearer fake'
            if route.request.method=='POST':
                assert route.request.post_data_buffer==video
                return route.fulfill(json={'id':'a'*32})
            if url.endswith('studio.json'):
                return route.fulfill(json=dict(video='source.mp4',size=len(video),width=320,height=240,
                    fps=10,frames=10,stride=1,source_key=key,method='white_blue_v1',coordinate='box_center',
                    number='19',points=[dict(frame=i,x=.3,y=.6,track_id=1) for i in [1,2,5]]))
            return route.fulfill(json=dict(state='done',progress=100,seconds=1,reel=1))
        if url.endswith('/api/studio-analyze'):
            body = route.request.post_data_json
            assert body['context']['evidence']['identity']=='scout confirmed'
            assert len(body['frames'])==len(body['context']['evidence']['time_normalizedXY'])==2
            return route.fulfill(json={'result':{'what_he_does':'Fixture only'}})
        route.abort()
    page.route('**/*',respond)
    page.on('dialog',lambda d:d.accept())
    page.goto('https://test.local/studio')
    assert not page.is_visible('#enginePanel')
    page.goto('https://test.local/studio?engine=v2')
    page.fill('#pNum','19')
    page.fill('#pCol','white')
    page.set_input_files('#fileIn',path)
    page.wait_for_function('curClip()?.w===320')
    page.click('#engineStart')
    page.click('#engineReview')
    page.wait_for_function('S.moments.length===2')
    assert page.evaluate('S.moments.every(m=>!m.approved && !!m.evidence)')
    page.evaluate('selectMoment(S.moments[0].id,true)')
    page.check('#identityChecked')
    page.click('#engineDraft')
    page.wait_for_function('!!S.moments[0].ai')
    assert page.evaluate('!S.moments[1].ai && !reportData().approved.length')
    page.click('#aiUse')
    page.check('#mOk')
    assert page.evaluate("reportData().approved[0].note==='Fixture only'")
    assert not errors,errors
    browser.close()
