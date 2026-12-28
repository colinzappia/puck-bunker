"""Offline WebCodecs timing check. Supply silent 10 Hz test clips up to 30 s."""
import base64
import argparse
import tempfile
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright


def check(page, source, folder, rate):
    page.set_input_files('input',source)
    encoded = page.evaluate("""async rate=>{
      const {prepareClip}=await import('./studio-clip.js');
      const file=document.querySelector('input').files[0];
      const copy=await prepareClip(file,0,30,()=>{},new AbortController().signal,true,rate);
      return await new Promise((resolve,reject)=>{
        const reader=new FileReader();
        reader.onload=()=>resolve(reader.result.split(',')[1]);
        reader.onerror=reject;
        reader.readAsDataURL(copy);
      });
    }""",rate)
    target = folder/f'{rate}.mp4'
    target.write_bytes(base64.b64decode(encoded))
    assert 0<target.stat().st_size<=3000000
    original,copy = cv2.VideoCapture(str(source)),cv2.VideoCapture(str(target))
    assert original.get(5)==10 and copy.get(5)==rate
    count=int(original.get(7)*rate/10)
    assert count==copy.get(7)
    errors=[]
    for i in range(count):
        ok,frame=original.read()
        assert ok
        ok,compressed=copy.read()
        assert ok
        resized=cv2.resize(frame,compressed.shape[1::-1])
        errors.append(float(cv2.absdiff(resized,compressed).mean()))
        if rate==5:
            original.grab()
    original.release()
    copy.release()
    print(source.name,rate,count,target.stat().st_size,'mean absolute pixel difference',
          round(np.mean(errors),2),'worst',round(max(errors),2),flush=True)
    assert max(errors)<20


def serve(route):
    name=route.request.url.split('/')[-1]
    if name=='test':
        return route.fulfill(content_type='text/html',body='<input type=file>')
    if name in ('studio-clip.js','index.js'):
        return route.fulfill(path=name if name!='index.js' else 'vendor/mp4-muxer/index.js')
    route.abort()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clips',nargs='+',type=Path)
    parser.add_argument('--keep',type=Path,help='New private directory for one source and both encoded copies')
    args = parser.parse_args()
    if args.keep and len(args.clips)!=1:
        parser.error('Use one source with --keep')
    if args.keep:
        args.keep.mkdir(mode=0o700,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium')
        page=browser.new_page()
        page.route('**/*',serve)
        page.goto('https://test.local/test')
        for path in args.clips:
            for rate in (5,10):
                check(page,path,args.keep or Path(tmp),rate)
        browser.close()
