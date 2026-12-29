"""Chromium retry regression with local video and no external requests."""
from pathlib import Path
import subprocess
import tempfile

from playwright.sync_api import sync_playwright


def serve(route):
    name=route.request.url.split('/')[-1].split('?')[0]
    if 'supabase-js' in route.request.url:
        return route.fulfill(content_type='application/javascript',body=
            "window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'local',user:{id:'a'}}}})}})}")
    if name=='studio-analyze':
        assert route.request.post_data_json['mode']=='engine_access'
        return route.fulfill(json=dict(admin=True,serverless=True,whiteSampleRate=10))
    if name in ('studio.html','ai-scouting.js','ai-scouting.css','puck-bunker-logo.png','studio-clip.js'):
        return route.fulfill(path=name)
    if name=='index.js':
        return route.fulfill(path='vendor/mp4-muxer/index.js')
    return route.abort()


with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    video=Path(folder)/'clip.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=10:d=2',
                    '-c:v','libx264',str(video)],check=True)
    with video.open('ab') as stream:
        stream.write(bytes(3000000))
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium')
    page=browser.new_page(service_workers='block')
    page.route('**/*',serve)
    page.goto('https://test.local/studio.html')
    page.wait_for_function("notice.textContent!=='Checking admin access…'")
    page.fill('#number','22')
    for attempt in range(2):
        page.set_input_files('#file',video)
        page.locator('#options').evaluate('el=>el.open=true')
        page.check('#sampleWhite')
        page.click('#start')
        page.wait_for_selector('#confirmAnalysis[open]')
        if not attempt:
            page.evaluate("window.firstCopy=file;window.firstDigest=digest")
        else:
            assert page.evaluate('file===firstCopy && digest===firstDigest')
        page.click('#confirmAnalysis button[value="cancel"]')
    page.set_input_files('#file',video)
    page.wait_for_selector('#prepare')
    page.evaluate("""async()=>{
        video.currentTime=1;
        await new Promise(resolve=>video.addEventListener('seeked',resolve,{once:true}));
    }""")
    page.click('#start')
    page.wait_for_selector('#confirmAnalysis[open]')
    page.click('#confirmAnalysis button[value="cancel"]')
    assert page.evaluate("""()=>{
        const el=document.createElement('p');
        appendEvidence(el,{clip:{fps:10,start:0,end:1,citations:[0,5]}},false);
        return [...el.querySelectorAll('button')].map(b=>b.textContent);
    }""")==['clip.mp4 · original video · 0:01 – 0:02','0:01','0:01.500']
    page.set_input_files('#file',video)
    page.wait_for_selector('#prepare')
    page.evaluate("""async()=>{
        const original=file;
        const signal=new AbortController().signal;
        const get=(start=0,duration=2,rate=10)=>prepareOnce(original,start,duration,()=>{},signal,true,rate);
        if(await prepareItem(original,await sourceKey(original))!==firstCopy)throw Error('Batch miss');
        if(await get(0,1)===firstCopy || await get(1,1)===await get(0,1))throw Error('Wrong trim');
        if(await get(0,2,5)===firstCopy)throw Error('Wrong rate');
        sessionOwner='b';
        if(await get()===firstCopy)throw Error('Wrong user');
        sessionOwner='a';
        for(const entry of preparedCopies.values())entry.until=0;
        if(await get()===firstCopy)throw Error('Expired');
        const other=new File([original,new Uint8Array([1])],original.name,{type:original.type});
        const same=await get();
        if(await prepareOnce(other,0,2,()=>{},signal,true,10)===same)throw Error("Changed content");
        if(preparedCopies.size>6)throw Error("Cache overflow");
    }""")
    browser.close()
    print('Prepared clip retry checks passed')
