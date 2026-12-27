"""Offline Chromium smoke test with fake Supabase and engine responses."""
import argparse
import hashlib
import subprocess
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright


parser = argparse.ArgumentParser()
parser.add_argument('--ottawa', type=Path, nargs=2, metavar=('VIDEO','CANDIDATES'))
parser.add_argument('--maroon', action='store_true')
args = parser.parse_args()
ottawa = args.ottawa
maroon = args.maroon
colour = 'maroon' if maroon else 'white'
number = '9' if maroon else '19'
start = 2440/30 if ottawa else .1
with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    if ottawa:
        path, candidates = ottawa
    else:
        path = Path(temp)/'clip.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=white:s=320x240:r=10:d=1',
                        '-c:v','libx264',str(path)],check=True)
        video = path.read_bytes()
        key = hashlib.sha256(hashlib.sha256(video).digest()).hexdigest()
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium')
    page = browser.new_page()
    errors = []
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(45000 if ottawa else 5000)
    def respond(route):
        url = route.request.url
        if 'supabase-js' in url:
            return route.fulfill(content_type='application/javascript',body="""
            window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{
              session:{user:{id:'test'},access_token:'fake'}}})}})}""")
        if url.startswith('https://test.local/studio'):
            return route.fulfill(path='studio-editor.html',content_type='text/html')
        if url.startswith('https://test.local/engine/jobs'):
            if url.endswith('/jobs'):
                return route.fulfill(json={'enabled':True,'maroon':maroon,'jobs':[]})
            assert not ottawa
            assert route.request.headers['authorization']=='Bearer fake'
            if route.request.method=='POST':
                assert 'colour='+colour in url and 'number='+number in url
                assert route.request.post_data_buffer==video
                return route.fulfill(json={'id':'a'*32})
            if url.endswith('studio.json'):
                return route.fulfill(json=dict(video='source.mp4',size=len(video),width=320,height=240,
                    fps=10,frames=10,stride=1,source_key=key,colour=colour,method='broadcast_maroon_v1' if maroon else 'broadcast_white_v2',coordinate='box_center',
                    number=number,points=[dict(frame=i,x=.3,y=.6,track_id=1) for i in [1,2,5]]))
            return route.fulfill(json=dict(state='done',progress=100,seconds=1,reel=1))
        if url.endswith('/api/studio-analyze'):
            body = route.request.post_data_json
            if body['mode']=='engine_access':
                return route.fulfill(json={'admin':True,'drafts':True})
            if body['mode']=='evidence_report':
                assert body['moments'][0]['start']==start and len(body['moments'])==1
                return route.fulfill(json={'result':{'claims':[dict(kind='summary',text='Cited fixture',refs=[1])]}})
            assert body['context']['evidence']['identity']=='scout confirmed'
            assert len(body['frames'])==len(body['context']['evidence']['time_normalizedXY'])==(6 if ottawa else 2)
            return route.fulfill(json={'result':{'what_he_does':'Fixture only'}})
        route.abort()
    page.route('**/*',respond)
    page.on('dialog',lambda d:d.accept())
    page.goto('https://test.local/studio')
    assert not page.is_visible('#enginePanel')
    page.goto('https://test.local/studio?engine=v2')
    page.fill('#pNum','12' if ottawa else number)
    page.fill('#pCol',colour)
    page.set_input_files('#fileIn',path)
    if ottawa:
        page.wait_for_function('curClip()?.w===1280')
        page.set_input_files('#candidateFile',candidates)
        page.wait_for_function('S.moments.length===6')
        assert page.evaluate('S.moments.map(m=>m.evidence.samples)')==[15,17,12,16,25,9]
    else:
        page.wait_for_function('curClip()?.w===320')
        page.click('#engineStart')
        page.click('#engineReview')
        page.wait_for_function('S.moments.length===2')
    assert page.evaluate('S.moments.every(m=>!m.approved && !!m.evidence)')
    page.evaluate('selectMoment(S.moments[0].id,true)')
    page.click('#mOk')
    assert not page.is_checked('#mOk')
    page.check('#identityChecked')
    page.click('#engineDraft')
    page.wait_for_function('!!S.moments[0].ai')
    assert page.evaluate('!S.moments[1].ai && !reportData().approved.length')
    page.click('#aiUse')
    page.check('#mOk')
    assert page.evaluate("reportData().approved[0].note==='Fixture only'")
    page.evaluate("tab('p3')")
    page.click('#bAiSum')
    page.wait_for_function('!!S.summary?.claims')
    assert page.evaluate("""buildReport(true).includes('href="#obs-1"')""")
    page.click('#bRep')
    page.evaluate('v.currentTime=0')
    page.click('[data-evidence="1"]')
    page.wait_for_selector('#mNote',state='visible')
    page.wait_for_function('t=>selMoment===S.moments[0].id && Math.abs(v.currentTime-t)<.01',arg=start)
    page.fill('#mNote','Changed')
    assert page.evaluate("!buildReport(true).includes('Cited fixture')")
    page.evaluate("S.player.colour = 'blue'")
    assert page.evaluate('!reportData().approved.length')
    page.evaluate('colour=>S.player.colour=colour',colour)
    before = page.evaluate('S.tracks[curClip().id].length')
    page.click('#rejectIdentity')
    assert page.evaluate('S.moments.length===0 || S.moments.every(m=>!m.approved)')
    assert 0 < page.evaluate('S.tracks[curClip().id].length') < before
    assert not errors,errors
    browser.close()
