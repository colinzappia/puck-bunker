"""Offline admin portal tests. Optional original Ottawa period for saved results."""

import sys, re, subprocess, tempfile, base64, json
from pathlib import Path
from playwright.sync_api import sync_playwright

sealed = re.search('sealed:"([^"]+)"', Path("api/studio-analyze.js").read_text())[1]
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    small = Path(tmp) / "clip.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=white:s=320x240:r=30:d=2",
            "-c:v",
            "libx264",
            str(small),
        ],
        check=True,
    )
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium")
    for mode in ["denied", "offline", "online", "resume"] + (
        (["saved"] if len(sys.argv) > 1 else [])
        + (["queue"] if len(sys.argv) == 4 else [])
    ):
        page = browser.new_page()
        page.set_default_timeout(45000)
        errors = []
        uploads = []
        page.on("dialog", lambda dialog: dialog.accept())
        sample = Path(sys.argv[2]) if mode == "queue" else small
        page.on("pageerror", lambda e: errors.append(str(e)))

        def respond(route):
            url = route.request.url
            name = url.split("/")[-1]
            if "supabase-js" in url:
                return route.fulfill(
                    content_type="application/javascript",
                    body="""window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'test'}}})}})}""",
                )
            if name in (
                "ai-scouting.html",
                "ai-scouting.js",
                "ai-scouting.css",
                "puck-bunker-logo.png",
            ):
                return route.fulfill(path=name)
            if name == "studio-analyze":
                payload = route.request.post_data_json
                if mode == "queue" and payload["mode"] == "queue_start":
                    uploads.append(base64.b64decode(payload["video"]))
                    return route.fulfill(json={"job": "test"})
                if mode == "queue" and payload["mode"] == "queue_status":
                    assert payload["job"] == "test"
                    return route.fulfill(
                        json={
                            "status": "COMPLETED",
                            **json.loads(Path(sys.argv[3]).read_text()),
                        }
                    )
                assert route.request.post_data_json == {"mode": "engine_access"}
                return route.fulfill(
                    status=403 if mode == "denied" else 200,
                    json={
                        "admin": True,
                        "serverless": mode == "queue",
                        "dedicatedWorker": mode in ("online","resume"),
                        "archive": {
                            "bytes": 849367349,
                            "number": "12",
                            "sealed": sealed,
                        },
                    },
                )
            if (
                url.startswith("https://engine.puckbunker.com/jobs")
                and mode in ("online","resume")
            ):
                if route.request.method == "POST":
                    if mode == "resume":
                        assert "/jobs/upload?" in url
                        if not route.request.post_data_buffer:
                            return route.fulfill(json={"offset": 12})
                        assert "offset=12" in url
                        uploads.append(small.read_bytes()[:12]+route.request.post_data_buffer)
                        return route.fulfill(json={"id":"f"*32,"offset":small.stat().st_size})
                    uploads.append(route.request.post_data_buffer)
                    return route.fulfill(json={"id": "f" * 32})
                if name == "jobs":
                    if mode == "resume":
                        return route.fulfill(json={"jobs": [], "enabled": True,
                                                   "blockBytes": 16777216,"maxBytes": 2**33})
                    return route.fulfill(json={"jobs": [], "enabled": True})
                if name == "studio.json":
                    import hashlib

                    key = hashlib.sha256(
                        hashlib.sha256(small.read_bytes()).digest()
                    ).hexdigest()
                    return route.fulfill(
                        json=dict(
                            source_key=key,
                            size=small.stat().st_size,
                            number="12",
                            fps=30,
                            frames=60,
                            points=[
                                dict(frame=i, track_id=1, x=0.5, y=0.5)
                                for i in range(30)
                            ],
                        )
                    )
                return route.fulfill(json={"state": "done"})
            route.fulfill(status=404, body="")

        page.route("**/*", respond)
        page.goto("https://test.local/ai-scouting.html")
        page.wait_for_function("notice.textContent!=='Checking admin access…'")
        if mode == "denied":
            assert page.is_hidden("#workspace")
        else:
            page.fill("#number", "12")
            page.set_input_files(
                "#file", Path(sys.argv[1]) if mode == "saved" else sample
            )
            if mode == "offline":
                page.wait_for_function(
                    "document.querySelector('#status').textContent.includes('No saved')"
                )
                assert page.is_disabled("#start")
            else:
                page.click("#start")
                page.wait_for_selector("#results")
                if mode != "queue":
                    assert page.locator("#clips button").count() == (6 if mode == "saved" else 1)
                assert page.locator("#clips button").count() > 0
                assert page.is_disabled("#approve")
                page.check("#verified")
                page.fill("#note", "Test note")
                page.click("#approve")
                assert "Test note" in page.inner_text("#report")
                page.click("#report button")
                page.click("#reject")
                assert "Test note" not in page.inner_text("#report")
        assert uploads == ([sample.read_bytes()] if mode in ("online", "resume", "queue") else [])
        assert not errors, errors
        page.close()
        print(mode, "passed", flush=True)
    browser.close()
