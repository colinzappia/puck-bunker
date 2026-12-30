"""Offline test: any typed jersey colour opens a manual review (no upload, no paid call); any number is accepted."""

import hashlib, os, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    small = Path(tmp) / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:r=30:d=4",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(small)], check=True)
    browser = pw.chromium.launch(executable_path=next(p for p in ("/usr/bin/chromium", "/usr/bin/google-chrome") if os.path.exists(p)))
    page = browser.new_page()
    page.set_default_timeout(45000)
    errors, paid, moments = [], [], []
    page.on("dialog", lambda d: d.accept())
    page.on("pageerror", lambda e: errors.append(str(e)))

    def respond(route):
        url = route.request.url
        name = url.split("/")[-1].split("?")[0]
        if "supabase-js" in url:
            return route.fulfill(content_type="application/javascript",
                body="window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'test'}}})}})}")
        if name in ("studio.html", "ai-scouting.js", "ai-scouting.css", "puck-bunker-logo.png", "studio-clip.js"):
            return route.fulfill(path=name)
        if name == "studio-analyze":
            payload = route.request.post_data_json
            if payload["mode"].startswith("queue_"):
                paid.append(payload["mode"])
                return route.fulfill(status=500, json={"error": "must not be called"})
            if payload["mode"] == "moment":
                moments.append(payload)
                return route.fulfill(json={"ok": True, "result": {"what_he_does": "Draft example.", "frame_refs": [1,1] if len(moments)==1 else [1,3]}})
            return route.fulfill(json={"admin": True, "drafts": True, "serverless": True, "dedicatedWorker": False,
                "archive": {"bytes": 849367349, "number": "12", "sealed": "x"},
                "oshawa": {"bytes": 852728953, "number": "12", "sealed": "x"}})
        route.fulfill(status=404, body="")

    page.route("**/*", respond)
    page.goto("https://test.local/studio.html")
    page.wait_for_function("notice.textContent!=='Checking admin access…'")
    page.set_input_files("#file", small)
    page.wait_for_function("digest!==null && video.readyState>=1")

    # The colour is a text field with suggestions. White keeps the normal tracking path.
    assert page.get_attribute("#colour", "list") == "colourList"
    page.fill("#number", "7")
    assert "Analyze Player" in page.inner_text("#start")
    page.fill("#colour", "Burgundy and teal")
    assert "Review clip manually" in page.inner_text("#start")
    assert page.is_enabled("#start")
    assert "Nothing is uploaded" in page.inner_text("#explain")
    page.fill("#colour", "")
    assert page.is_disabled("#start")
    page.fill("#colour", "Burgundy and teal")
    page.fill("#number", "07")
    page.click("#start")
    page.wait_for_selector("#results")
    assert not paid
    assert page.locator("#clips button").count() == 0
    assert page.evaluate("document.querySelector('.review article').inert===true")
    assert "No automatic tracking for burgundy and teal" in page.inner_text("#summary")
    assert page.locator("#overview button").count() == 1  # the whole clip is one gap

    # Gap button turns marking on. Three taps create a scout-marked sequence and unlock the panel.
    page.click("#overview button")
    page.wait_for_function("marking")

    def tap(seconds, fx, fy):
        page.evaluate(f"video.currentTime={seconds}")
        page.wait_for_function("!video.seeking")
        box = page.evaluate("(()=>{const r=video.getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()")
        page.mouse.click(box[0] + fx * box[2], box[1] + fy * box[3])

    tap(1.0, 0.4, 0.5); tap(1.2, 0.45, 0.5); tap(1.4, 0.5, 0.5)
    assert page.locator("#clips button").count() == 1
    assert page.evaluate("document.querySelector('.review article').inert===false")
    assert page.evaluate("selected.points.length===3 && selected.scout===true")
    page.click("#markMode")
    page.check("#verified")
    page.click("#suggest")
    page.wait_for_function("document.querySelector('#decision').textContent.includes('Draft withheld')")
    assert page.input_value("#note") == ""
    assert page.is_disabled("#approve")
    page.click("#suggest")
    page.wait_for_function("document.querySelector('#note').value==='Draft example.'")
    assert moments[-1]["player"]["colour"] == "burgundy and teal"
    assert moments[-1]["context"]["evidence"]["scoutMarkedFrames"] == 3
    page.click("#approve")
    assert "Draft example." in page.inner_text("#report")
    assert not paid and not errors, (paid, errors)
    print("typed colour and manual review passed")
