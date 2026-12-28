"""Offline browser regression for simultaneous baseline and trial playback."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ai-worker'))
from compare_playback import export
from combine import source_key


def browser_check(path, fixture):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        page=browser.new_page()
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.route('**/*',lambda route:route.fulfill(path=path))
        page.goto('https://test.local/compare.html')
        page.wait_for_function('video.readyState>=2')
        page.click('#next')
        assert page.input_value('#seek')=='1'
        page.click('#prev')
        assert page.input_value('#seek')=='0'
        page.click('#change')
        if fixture:
            assert page.input_value('#seek')=='2'
            assert page.is_visible('#trial') and page.is_hidden('#old')
            page.uncheck('#b')
            assert page.is_hidden('#trial')
            page.check('#b')
        page.click('#play')
        page.wait_for_function('!video.paused && video.currentTime>.4')
        page.click('#play')
        assert page.evaluate('video.paused')
        assert not errors,errors
        print('Browser playback passed:',page.inner_text('aside'))
        browser.close()


if len(sys.argv)>1:
    browser_check(Path(sys.argv[1]),False)
else:
    with tempfile.TemporaryDirectory() as tmp:
        video=Path(tmp)/'test.mp4'
        output=Path(tmp)/'comparison.html'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=white:s=320x240:r=10:d=3',
                        '-c:v','libx264',str(video)],check=True)
        base=dict(source_key=source_key(video),frames=30,fps=10,stride=1,number='19',points=[])
        trial=dict(base,points=[dict(frame=2,x=.5,y=.5)])
        for change in [dict(number='22'),dict(source_key='wrong'),dict(points=trial['points']*2)]:
            try:
                export(video,base,dict(trial,**change),output)
            except ValueError:
                continue
            raise AssertionError(change)
        export(video,base,trial,output)
        browser_check(output,True)
