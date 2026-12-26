"""Local CPU smoke test. Real models, queue and clip, simulated signed-in administrator."""

import os, sys, time, tempfile, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient

worker = Path("ai-worker").resolve()
sys.path.insert(0, str(worker))
from service import app, owner

clip, detector, reader = map(lambda name: Path(name).resolve(), sys.argv[1:4])
black = sys.argv[4:] == ["--black"]
maroon = sys.argv[4:] == ["--maroon"]
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    os.environ.update(
        PB_BLACK_GOLD="1" if black else "0",
        PB_ACCEPT_JOBS="1", PB_MAROON="1" if maroon else "0",
        PB_REQUIRE_HEARTBEAT="1",
        PB_DEVICE="cpu",
        PB_PRIVATE=tmp,
        PB_YOLOX=str(detector),
        PB_OCR=str(reader),
    )
    app.dependency_overrides[owner] = lambda: "test"
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium")
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    with TestClient(app) as api, subprocess.Popen(
        [sys.executable, str(worker / "worker.py")]
    ) as process:
        try:
            for _ in range(120):
                if api.get("/jobs").json()["enabled"]:
                    break
                time.sleep(0.25)
            else:
                raise RuntimeError("No worker heartbeat")

            def respond(route):
                url = route.request.url
                name = url.split("/")[-1]
                if "supabase-js" in url:
                    return route.fulfill(
                        content_type="application/javascript",
                        body="""window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'fixture'}}})}})}""",
                    )
                if name in [
                    "ai-scouting.js",
                    "ai-scouting.html",
                    "ai-scouting.css",
                    "puck-bunker-logo.png",
                ]:
                    return route.fulfill(path=name)
                if name == "studio-analyze":
                    return route.fulfill(json={"admin": True, "dedicatedWorker": True})
                if url.startswith("https://engine.puckbunker.com/jobs"):
                    assert route.request.headers["authorization"] == "Bearer fixture"
                    r = api.request(
                        route.request.method,
                        url.split(".com")[1],
                        headers={"Origin": "https://www.puckbunker.com"},
                        content=route.request.post_data_buffer,
                    )
                    assert (
                        r.is_success
                        and r.headers["access-control-allow-origin"]
                        == "https://www.puckbunker.com"
                    )
                    return route.fulfill(
                        body=r.content, headers=dict(r.headers), status=r.status_code
                    )
                route.abort()

            page.route("**/*", respond)
            page.goto("https://www.puckbunker.com/ai-scouting.html")
            page.fill("#number", "9" if maroon else "12")
            if black:
                page.select_option("#colour","Black")
            if maroon:
                page.select_option("#colour", "Maroon")
            page.set_input_files("#file", clip)
            page.click("#start")
            page.wait_for_selector("#results", timeout=240000)
            if black:
                assert "Black #12" in page.inner_text("#title")
            if maroon:
                assert "Maroon #9" in page.inner_text("#title")
            print(page.inner_text("#summary"), flush=True)
            with page.expect_download() as download:
                page.click("#save")
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-xerror",
                    "-i",
                    str(download.value.path()),
                    "-f",
                    "null",
                    "-",
                ],
                check=True,
            )
            assert not errors, errors
        finally:
            process.terminate()
            browser.close()
