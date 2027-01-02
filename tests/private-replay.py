"""Offline browser regression on the paired 10 Hz white #19 and #22 fixtures.

From repository root run python tests/private-replay.py DIRECTORY with Playwright
and Chromium installed. Keep paired19.mp4, paired22.mp4 and their matching
boardtrial19.json and boardtrial22.json worker results outside the repo.
Auth, worker availability and Claude responses are simulated. All HTTP requests
are intercepted locally. This checks selection, playback and report citations,
not model accuracy or whether the player scored.
"""
import argparse
import subprocess
import shutil
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("directory", type=Path)
parser.add_argument('--compressed19',type=Path,metavar='RUNPOD_JSON',
                    help='Also replay pb19gpu.mp4 and verify both supported sequences')
parser.add_argument('--line-result',type=Path,help='Matching full worker output to compute optional blue-line cues locally')
parser.add_argument('--save-22',type=Path,help='Save the private white 22 tracking export')
parser.add_argument('--save-tracking',type=Path,help='Save the private, model-free white 19 HTML after checking its links')
args = parser.parse_args()
if args.save_tracking and not args.line_result:
    parser.error('--save-tracking requires --line-result')
if args.line_result and not args.compressed19:
    parser.error('--line-result requires --compressed19')
root = args.directory


def studio_api(route,body,outage=False):
    # Exercise the actual Studio API code with offline provider responses.
    proc=subprocess.run(['node','tests/offline-provider-fixture.cjs'],
                        input=json.dumps(dict(body=body,outage=outage)),text=True,
                        capture_output=True,timeout=20)
    if proc.returncode:
        route.abort()
        raise AssertionError(proc.stderr[:250])
    return route.fulfill(**json.loads(proc.stdout))


def serve(route):
    name=route.request.url.split('/')[-1].split('?')[0]
    if 'supabase-js' in route.request.url:
        return route.fulfill(content_type='application/javascript',body="window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'local',user:{id:'a'}}}})}})}")
    if name=='studio-analyze':
        body=route.request.post_data_json
        if body['mode']=='engine_access':
            return route.fulfill(json=dict(admin=True,serverless=False,dedicatedWorker=True,drafts=True))
        if body['mode']=='moment':
            ids=[f['frame'] for f in body['frames']]
            assert len(set(ids)&set(r['ocr_frames']))>=2
            assert ids == sorted(set(ids)) and len(ids) == 6
            track = {p['frame']:p['track_id'] for p in r['points']}
            assert all(track.get(i)==track[ids[0]] for i in range(ids[0],ids[-1]+1))
            assert not any(ids[0] < cut <= ids[-1] for cut in r.get('cut_frames', []))
            print(n,'evidence',ids,flush=True)
            attempts.append(ids)
            if n=='22' and len(attempts)==2:
                return studio_api(route,body,outage=True)
            calls.append(ids)
            return studio_api(route,body)
        if body['mode']=='evidence_report':
            assert len(body['moments'])==len(calls)
            expected=sorted((ids[0]/r['fps'],ids[-1]/r['fps']) for ids in calls)
            assert sorted(tuple(m['citedSeconds']) for m in body['moments'])==expected
            assert all(m['clip']==('pb19gpu.mp4' if compressed else f'paired{n}.mp4')
                       for m in body['moments'])
            return studio_api(route,body)
    if name in ('studio.html','ai-scouting.js','ai-scouting.css','puck-bunker-logo.png','studio-clip.js'):
        return route.fulfill(path=name)
    if name=='jobs':return route.fulfill(json=dict(enabled=True,jobs=[]))
    return route.abort()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    cases = [('22',False,False),('22',True,False),('19',False,False)]
    if args.compressed19:
        cases.append(('19',False,True))
    if args.line_result:
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ai-worker'))
        from blue_line import review_cues
    for n, stale, compressed in cases:
        calls=[]
        attempts=[]
        if compressed:
            r=json.loads(args.compressed19.read_text())['output']['analysis']
            assert r['colour']=='white'
            if args.line_result:
                result=json.loads(args.line_result.read_text())
                assert all(result[k]==r[k] for k in ('source_key','number','frames','fps','size'))
                assert r['points']==[{k:p[k] for k in ('frame','x','y','source','track_id')} for p in result['points']]
                r['review_cues']=review_cues(root/'pb19gpu.mp4',result)
        else:
            r=json.loads((root / f'boardtrial{n}.json').read_text())
        if n=='22' and args.line_result and not stale:
            r['review_cues']=review_cues(root/'paired22.mp4',r)
            # Simulate the optional diagnostic from the newer worker.
            r['ending_conflict_frame']=212
        p=browser.new_page()
        p.route('**/*',serve)
        p.on('dialog',lambda d:d.accept())
        p.goto('https://test.local/studio.html')
        p.wait_for_function("notice.textContent!=='Checking admin access…'")
        p.fill('#number',n)
        p.set_input_files('#file',root / ('pb19gpu.mp4' if compressed else f'paired{n}.mp4'))
        p.wait_for_function('digest!==null && video.readyState>=1')
        assert p.evaluate('digest') == r['source_key']
        assert r['number'] == n and r['fps'] == 10 and r['frames'] == 220
        if compressed:
            p.evaluate('r=>{access.drafts=false;review(r)}',r)
            # Exercise Studio's real overlay at every sample, including backward seeks.
            displayed=p.evaluate('''r=>{
              video.pause();
              continuous=true;
              const marker=document.getElementById('marker');
              function paint(frame){
                overlay(frame/r.fps);
                return marker.hidden?null:[parseFloat(marker.style.left)/100,
                  parseFloat(marker.style.top)/100,marker.style.borderStyle==='dashed'];
              }
              const frames=Array.from({length:r.frames},(_,i)=>i);
              return [frames.map(paint),frames.reverse().map(paint).reverse()];
            }''',r)
            assert displayed[0]==displayed[1]
            points={pt['frame']:pt for pt in r['points']}
            for i,marker in enumerate(displayed[0]):
                if i not in points:
                    assert marker is None,(i,marker)
                    continue
                pt=points[i]
                assert marker and all(abs(marker[j]-pt[k])<1e-5 for j,k in enumerate(('x','y'))),(i,marker)
                assert marker[2]==(pt['source'] in ('bidirectional_gap','bidirectional_flow'))
            print('Overlay matched',len(points),'positions across',len(displayed[0]),'frames in both directions')
            if args.line_result:
                p.get_by_role('button',name='Replay red light at 19.6s').click()
                p.wait_for_function('!video.paused && video.currentTime>=16.6 && video.currentTime<18')
                p.evaluate('video.pause()')
                p.get_by_role('button',name='Replay possible transition · 2.00 s between crossings').click()
                p.wait_for_function('!video.paused && video.currentTime>=6.1 && video.currentTime<8.6')
                p.evaluate('video.pause()')
            evidence=p.locator('.jerseyEvidence')
            assert evidence.locator('p').count()==2
            assert '4 jersey reads' in evidence.inner_text()
            for row,frame in [(0,102),(1,112)]:
                evidence.locator('p').nth(row).locator('button').nth(1).click()
                p.wait_for_function('video.paused && !video.seeking')
                assert abs(p.evaluate('video.currentTime')-(frame+.5)/10)<.05
            assert not attempts and not p.evaluate('approvedAll().length')
            if args.line_result:
                from playwright.sync_api import expect
                save=p.get_by_role('button',name='Save tracking evidence with video')
                p.evaluate("document.querySelector('#number').value='22'")
                save.click()
                assert 'Check the player' in p.inner_text('#overview')
                p.evaluate("document.querySelector('#number').value='19'")
                with p.expect_download(timeout=10000) as tracking:
                    save.click()
                page=browser.new_page(offline=True)
                page.set_content(tracking.value.path().read_text())
                assert 'Unverified tracking only' in page.inner_text('body')
                assert '2.00 s apart' in page.inner_text('article:first-child')
                assert page.locator('article').count()==3
                full=page.evaluate("JSON.parse(document.getElementById('data').textContent).full")
                assert {int(i) for i in full['points']}==set(points)
                assert {i for a,b in full['gaps'] for i in range(a,b)}==set(range(r['frames']))-set(points)
                page.get_by_role('button',name='Play full clip').click()
                player=page.locator('video')
                expect(player).to_have_js_property('paused',False)
                for a,b in full['gaps']:
                    page.get_by_role('button',name='Next marker gap').click()
                    expect(player).to_have_js_property('paused',True)
                    expect(player).to_have_js_property('seeking',False)
                    assert abs(player.evaluate('v=>v.currentTime')-(a+.5)/10)<.01
                    assert page.locator('i').is_hidden()
                for index,frame in [(0,65),(1,112),(2,196)]:
                    page.locator('article').nth(index).locator('button').nth(1).click()
                    expect(page.locator('video')).to_have_js_property('seeking',False)
                    assert abs(page.evaluate("document.querySelector('video').currentTime")-(frame+.5)/10)<.05
                    assert page.locator('i').is_visible()==(index!=2)
                page.close()
                assert not attempts and not p.evaluate('approvedAll().length')
                if args.save_tracking:
                    with args.save_tracking.open('xb') as out:
                        out.write(tracking.value.path().read_bytes())
                print('Measured video export verified without Claude')
            p.evaluate('access.drafts=true')
        if n=='22' and not stale:
            from playwright.sync_api import expect
            p.evaluate('r=>{access.drafts=false;review(r)}',r)
            with p.expect_download(timeout=15000) as saved:
                p.get_by_role('button',name='Save tracking evidence with video').click()
            page=browser.new_page(offline=True)
            html=saved.value.path().read_bytes()
            page.set_content(html.decode())
            player=page.locator('video')
            skip=page.get_by_role('checkbox',name='Skip marker gaps',exact=False)
            assert not skip.is_checked()
            skip.check()
            page.get_by_role('button',name='Play full clip').click()
            expect(player).to_have_js_property('paused',False)
            player.evaluate('v=>v.currentTime=8')
            expect(player).to_have_js_property('seeking',False)
            expect(page.locator('i')).to_be_visible(timeout=3000)
            assert 13.49<=player.evaluate('v=>v.currentTime')<15
            page.get_by_role('button',name='Next marker gap').click()
            assert not skip.is_checked()
            page.close()
            assert not attempts
            if args.save_22:
                with args.save_22.open('xb') as out:
                    out.write(html)
            p.evaluate('access.drafts=true')
        p.evaluate('async r=>{review(r);autoConsent=true;await writeFirstPass()}',r)
        if compressed:
            assert not p.locator('.jerseyEvidence').count()
            if args.line_result:
                assert [65,66,84,86,102,108] in calls
        if n=='22':
            assert 'Claude is temporarily unavailable' in p.inner_text('#autoStatus')
            assert p.locator('.jerseyEvidence p').count()==1
            assert p.locator('#firstPass button').count()==1 and len(attempts)==2
            if stale:
                p.evaluate("document.getElementById('number').value='19'")
            p.get_by_role('button',name='Retry unfinished drafts').click()
            if stale:
                assert 'not resent' in p.inner_text('#autoStatus') and len(attempts)==2
                p.close()
                continue
            p.wait_for_function('!drafting')
            assert len(attempts)==3 and attempts[1]==attempts[2]!=attempts[0]
        assert len(calls)==(2 if n=='22' or compressed else 1),p.inner_text('#autoStatus')
        if n=='22':
            if args.line_result:
                assert 'next two jersey reads disagree with #22' in p.inner_text('#overview')
                p.get_by_role('button',name='Replay red light at 19.2s').click()
                p.wait_for_function('!video.paused && video.currentTime>=16.2 && video.currentTime<18')
                p.evaluate('video.pause()')
            print(p.inner_text('#overview')[:220])
            start=min(pt['frame'] for pt in r['points'] if pt['frame']>100)/r['fps']
            skip=p.get_by_role('checkbox',name='Skip marker gaps of 1 second or more')
            assert not skip.is_checked()
            skip.check()
            p.evaluate('video.pause();continuous=true;video.currentTime=8')
            p.wait_for_function('!video.seeking')
            assert abs(p.evaluate('video.currentTime')-8)<.05
            p.evaluate('video.play()')
            p.wait_for_function('start=>video.currentTime>=start&&video.currentTime<start+1',arg=start,timeout=3000)
            p.evaluate('video.pause()')
            p.get_by_role('button',name=f'Replay return at {start:.1f}s').click(timeout=12000)
            assert not skip.is_checked()
            p.wait_for_function('video.currentTime>=13.72 && continuous && !marking && !document.querySelector("#marker").hidden',timeout=12000)
            p.evaluate('video.pause()')
        p.get_by_role('button',name='Replay ending').click(timeout=12000)
        # Include the play before tracking stops, even for a short missing tail.
        p.wait_for_function('video.currentTime<18 && continuous && !video.paused',timeout=3000)
        p.wait_for_function('video.currentTime>=21.8 && continuous && !marking && document.querySelector("#marker").hidden',timeout=12000)
        p.evaluate('video.pause()')
        for _ in range(len(calls)):
            p.locator('#firstPass button').first.click()
            read=p.evaluate('selected.identityFrame')
            assert read in r['ocr_frames']
            p.locator('#frameLinks').get_by_role('button',name='Check jersey',exact=False).click(timeout=5000)
            p.wait_for_function('video.paused && !video.seeking')
            assert abs(p.evaluate('video.currentTime')-(read+.5)/r['fps'])<.05
            p.click('#lookRight')
        p.click('#compose')
        p.wait_for_selector('#claims button')
        assert p.locator('#claims button').count()==3*len(calls)
        for index, ids in enumerate(calls):
            for button, frame in enumerate((ids[0], ids[-1]), start=1):
                p.locator('#claims button').nth(3 * index + button).click()
                p.wait_for_function('video.paused && !video.seeking')
                expected = (frame + .5) / r['fps']
                assert abs(p.evaluate('video.currentTime') - expected) < .05
        if compressed:
            from playwright.sync_api import expect
            with p.expect_download() as exported:
                p.click('#offlineReport')
            view=browser.new_page()
            view.context.set_offline(True)
            view.set_content(exported.value.path().read_text())
            assert view.locator('article').count()==2
            media=view.locator('video')
            expect(media).to_have_js_property('duration',22)
            for i,ids in enumerate(calls):
                card=view.locator('article').nth(i)
                for j,frame in enumerate((ids[0],ids[-1]),start=1):
                    card.locator('button').nth(j).click()
                    expect(media).to_have_js_property('seeking',False)
                    assert abs(media.evaluate('v=>v.currentTime')-(frame+.5)/10)<.05
                    expect(view.locator('i')).to_be_visible()
            view.close()
            print('Offline video export verified')
            before=p.evaluate("approvedAll().map(e=>reportObservation(e))")
            sent=len(attempts)
            p.click('#keepReview')
            p.wait_for_function("document.querySelector('#reviewStatus').textContent.startsWith('Progress saved')")
            p.reload()
            p.wait_for_function("notice.textContent!=='Checking admin access…'")
            p.fill('#number',n)
            p.set_input_files('#file',root/'pb19gpu.mp4')
            p.click('#resumeReview')
            p.wait_for_selector('#results')
            assert p.evaluate("approvedAll().map(e=>reportObservation(e))")==before
            assert p.is_hidden('#claims') and len(attempts)==sent
            assert p.evaluate("lastR.points.length")==len(r['points'])
            print('Restored compressed review with original citations')
        print(n, 'verified citation seeks', 2 * len(calls))
        p.close()
    browser.close()
