"""Offline browser regression for reusing visibility without copying identity decisions."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ai-worker'))
from combine import source_key
from label import prepare
from verify import audit, prediction_digest

with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    root = Path(temp)
    video = root/'example.mp4'
    writer = cv2.VideoWriter(str(video),cv2.VideoWriter_fourcc(*'mp4v'),10,(96,64))
    for i in range(3):
        writer.write(np.full((64,96,3),i*30,np.uint8))
    writer.release()
    meta = dict(video=video.name,frames=3,fps=10,number='19',stride=1,source_key=source_key(video))
    result = dict(meta,method='broadcast_white_v2',width=96,height=64,size=video.stat().st_size,
                  points=[dict(frame=1,x=.5,y=.5)])
    prepare(video,result,root/'bundle')
    source = dict(meta,locked=True,manual=True,identities={'1':'opponent'},
                  targets={'0':None,'1':[.2,.1,.7,.8],'2':None},prediction_sha256='older')
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    page = browser.new_page()
    alerts = []
    def dialog(d):
        alerts.append(d.message)
        d.accept()
    page.on('dialog',dialog)
    page.route('**/*',lambda r:r.fulfill(path=root/'bundle'/r.request.url.split('/')[-1]))
    page.goto('https://test.local/review.html')
    # These labels belong only to synthetic frames. The first pass stays blind.
    page.wait_for_function('ready')
    page.fill('#name','')
    page.keyboard.type('a1234')
    assert page.evaluate('Object.keys(targets).length===0 && !locked')
    page.locator('canvas').click(modifiers=['Shift'])
    assert page.evaluate('Object.keys(targets).length===0')
    bounds=page.locator('canvas').bounding_box()
    x,y=bounds['x'],bounds['y']
    page.mouse.move(x+20,y+10)
    page.mouse.down()
    page.mouse.move(x+56,y+40)
    page.mouse.up()
    page.wait_for_function('ready && index===1')
    page.keyboard.press('1')
    assert page.evaluate('!Object.keys(identities).length && !Object.hasOwn(targets,1)')
    page.locator('canvas').click(position={'x':1,'y':1},modifiers=['Shift'])
    assert page.evaluate('!Object.hasOwn(targets,1)')
    page.locator('canvas').click(position={'x':48,'y':32},modifiers=['Shift'])
    page.wait_for_function('ready && index===2')
    assert page.evaluate('Math.abs(targets[1][2]-targets[1][0]-36/96)<.001')
    page.keyboard.press('ArrowLeft')
    page.wait_for_function('ready && index===1')
    page.keyboard.press('n')
    page.wait_for_function('ready && index===2')
    page.keyboard.press('a')
    page.wait_for_function('ready && targets[2]===null')
    page.click('#finish')
    page.wait_for_function('ready && locked')
    page.keyboard.press('5')
    assert page.evaluate("identities[1]==='uncertain'")
    assert page.is_hidden('#score')
    page.reload()
    page.wait_for_function('ready && !locked')
    alerts.clear()
    def attach(**changes):
        page.set_input_files('#visibility',dict(name='first.json',mimeType='application/json',
                              buffer=json.dumps(dict(source,**changes)).encode()))
    for change in [dict(colour='black'),dict(source_key='wrong'),dict(number='22'),dict(targets={'1':None}),
                   dict(locked=False),dict(targets={'0':None,'1':[1,1,0,0],'2':None})]:
        attach(**change)
        page.wait_for_function("document.querySelector('#visibility').value===''")
        assert not page.evaluate('locked')
    assert len(alerts)==6
    attach()
    page.wait_for_function('locked && ready')
    assert page.evaluate('identities')=={}
    assert page.is_hidden("#score")
    assert page.is_disabled('#finish')
    page.get_by_role('button',name='target',exact=True).click()
    page.fill('#name','Synthetic test only')
    with page.expect_download() as download:
        page.click('#finish')
    review=json.loads(download.value.path().read_text())
    assert 'Both thresholds met' in page.inner_text('#score')
    assert 'Identity precision 100.00% (1/1)' in page.inner_text('#score')
    assert review['source_key']==meta['source_key']
    assert review['prediction_sha256']==prediction_digest(result)
    for invalid in [dict(colour='maroon'),dict(identities={'1':'invalid'}),dict(targets={'0':None,'1':None,'2':None}),
                    dict(identities={'0':'other'}),dict(number='88')]:
        page.set_input_files('#load',dict(name='invalid.json',mimeType='application/json',
                             buffer=json.dumps(dict(review,**invalid)).encode()))
        page.wait_for_function('document.querySelector("#load").value===""')
        assert page.evaluate("identities[1]==='target' && targets[1]!==null")
    assert alerts.count('Invalid progress file or different review run.')==5
    assert review['colour']=='white'
    for change in (dict(colour='black'),dict(source_key='wrong')):
        try:
            audit(result,dict(review,**change))
        except ValueError:
            continue
        raise AssertionError('Mismatched review accepted')
    assert audit(result,review)['correct']==1
    from resume_review import resume
    revised=dict(result,points=[dict(frame=i,x=.5,y=.5) for i in range(3)])
    progress=resume(result,review,revised)
    prepare(video,revised,root/'changed.html',standalone=True)
    page.route('https://test.local/changed.html',lambda r:r.fulfill(path=root/'changed.html'))
    page.goto('https://test.local/changed.html')
    page.set_input_files('#load',dict(name='resume.json',mimeType='application/json',
                         buffer=json.dumps(progress).encode()))
    page.wait_for_function("ready && locked && current()===0 && identities[1]==='target'",timeout=3000)
    page.get_by_role('button',name='other',exact=True).click()
    page.wait_for_function('ready && current()===2',timeout=3000)
    assert page.is_hidden("#score")
    assert page.is_disabled('#finish')
    page.get_by_role('button',name='other',exact=True).click()
    with page.expect_download() as updated:
        page.click('#finish')
    final=json.loads(updated.value.path().read_text())
    assert final['previous_prediction_sha256']==prediction_digest(result)
    assert audit(revised,final)['correct']==1
    assert 'Below threshold' in page.inner_text('#score')
    assert 'Identity precision 33.33% (1/3)' in page.inner_text('#score')
    assert 'coverage 100.00% (1/1)' in page.inner_text('#score')
    page.click('#score summary')
    page.locator('#score button').first.click()
    page.wait_for_function('ready && current()===0')
    page.get_by_role('button',name='uncertain',exact=True).click()
    assert page.is_hidden('#score')
    with page.expect_download() as changed:
        page.click('#finish')
    assert 'uncertain · 1' in page.inner_text('#score')
    assert audit(revised,json.loads(changed.value.path().read_text()))['precision']==1/3
    standalone=root/'private.html'
    prepare(video,result,standalone,standalone=True)
    offline=browser.new_page()
    offline.context.set_offline(True)
    offline.set_content(standalone.read_text())
    offline.wait_for_function('ready')
    assert offline.evaluate('!locked && !Object.keys(targets).length && canvas.width===96')
    assert not offline.get_by_role('button',name='target',exact=True).count()
    offline.click('#next')
    offline.wait_for_function('ready && current()===1')
    offline.click('#play')
    offline.wait_for_function('ready && current()===1 && playback>=4')
    assert offline.evaluate('!locked && !Object.keys(targets).length')
    offline.click('#play')
    offline.click('#back')
    offline.wait_for_function('ready && current()===0')
    assert offline.is_disabled('#finish')
    with offline.expect_download() as snapshot:
        offline.click('#save')
    saved=json.loads(snapshot.value.path().read_text())
    assert saved['targets']==saved['identities']=={}
    assert 'images' not in saved and 'predictions' not in saved
    browser.close()
    print('Visibility reuse, source checks and fresh identity review passed')
