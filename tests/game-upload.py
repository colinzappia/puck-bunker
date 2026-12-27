"""Loopback Studio → FastAPI transfer test. Fake authentication, no paid calls."""
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from fastapi.responses import FileResponse
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path('ai-worker').resolve()))
from service import app, owner, root, BLOCK
from worker import claim
from combine import source_key


@app.get('/studio.html')
def studio():
    return FileResponse('studio.html')


@app.get('/ai-scouting.{ext}')
def asset(ext: str):
    assert ext in ('html','css','js')
    return FileResponse('ai-scouting.'+ext)


@app.post('/api/studio-analyze')
def access():
    return {'admin':True}


entered = threading.Event()
release = threading.Event()


@app.middleware('http')
async def interrupt(request, call_next):
    import asyncio
    if request.scope['path'].startswith('/engine/jobs'):
        request.scope['path'] = request.scope['path'].removeprefix('/engine')
    if request.query_params.get('offset') == str(BLOCK) and not entered.is_set():
        entered.set()
        while not release.is_set():
            await asyncio.sleep(.02)
    return await call_next(request)


with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock, sync_playwright() as pw:
    os.environ.update(PB_PRIVATE=tmp,PB_DEVICE='cpu',PB_ACCEPT_JOBS='1',PB_REQUIRE_HEARTBEAT='0')
    app.dependency_overrides[owner] = lambda:'fixture'
    sock.bind(('127.0.0.1',0))
    base = 'http://127.0.0.1:'+str(sock.getsockname()[1])
    server = uvicorn.Server(uvicorn.Config(app,log_level='error'))
    thread = threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
    thread.start()
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium')
    try:
        video = Path(sys.argv[1]).resolve()
        assert video.stat().st_size > BLOCK*2
        page = browser.new_page()
        def route(req):
            url=req.request.url
            if 'supabase-js' in url:
                return req.fulfill(content_type='application/javascript',body="""
                window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'test'}}})}})}
                """)
            if url.startswith(base+'/'):
                return req.continue_()
            req.abort()
        page.route('https://**/*',route)
        page.goto(base+'/studio.html')
        page.fill('#number','12')
        page.set_input_files('#file',video)
        page.click('#start')
        page.wait_for_function("document.querySelector('#status').textContent.includes('Private upload')",timeout=90000)
        for _ in range(100):
            if entered.is_set():
                break
            page.wait_for_timeout(50)
        assert entered.is_set()
        page.click('#cancel')
        page.get_by_text('Upload paused.',exact=False).wait_for()
        assert claim() is None
        release.set()
        page.click('#start')
        page.get_by_text('queued ·',exact=False).wait_for(timeout=180000)
        job = claim()
        assert job and claim() is None
        assert source_key(root()/job['id']/'source.mp4')==source_key(video)
        print('Pause, resume and byte verification passed',video.stat().st_size)
    finally:
        release.set()
        server.should_exit=True
        browser.close()
        thread.join(5)
