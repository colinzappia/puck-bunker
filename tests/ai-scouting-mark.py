"""Offline test: scout taps and one-line descriptions in the AI Scouting review page. No network, no paid calls."""

import hashlib, os, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    small = Path(tmp) / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:r=30:d=4",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(small)], check=True)
    key = hashlib.sha256(hashlib.sha256(small.read_bytes()).digest()).hexdigest()
    browser = pw.chromium.launch(executable_path=next(p for p in ("/usr/bin/chromium", "/usr/bin/google-chrome") if os.path.exists(p)))
    moments = []
    page = browser.new_page()
    page.set_default_timeout(45000)
    errors = []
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
            if payload["mode"] == "moment":
                moments.append(payload)
                return route.fulfill(json={"ok": True, "result": {"what_he_does": "Draft example.", "frame_refs": [1,3]}})
            return route.fulfill(json={"admin": True, "drafts": True, "serverless": False, "dedicatedWorker": True,
                "archive": {"bytes": 849367349, "number": "12", "sealed": "x"},
                "oshawa": {"bytes": 852728953, "number": "12", "sealed": "x"}})
        if url.startswith("https://engine.puckbunker.com/jobs"):
            if route.request.method == "POST":
                return route.fulfill(json={"id": "f" * 32})
            if name == "jobs":
                return route.fulfill(json={"jobs": [], "enabled": True})
            if name == "studio.json":
                # Tracked for the first second only; the second second has no marker.
                return route.fulfill(json=dict(source_key=key, size=small.stat().st_size, number="12", fps=30, frames=120,
                    points=[dict(frame=i, track_id=1, x=0.5, y=0.5, source="consensus") for i in range(30)]))
            return route.fulfill(json={"state": "done"})
        route.fulfill(status=404, body="")

    page.route("**/*", respond)
    page.goto("https://test.local/studio.html")
    page.wait_for_function("notice.textContent!=='Checking admin access…'")
    page.fill("#number", "12")
    page.set_input_files("#file", small)
    page.wait_for_function("digest!==null && video.readyState>=1")
    page.click("#start")
    page.wait_for_selector("#results")
    assert page.locator("#clips button").count() == 1
    assert page.is_enabled("#markMode") and page.is_hidden("#markPad")

    # Marking mode and three taps in the untracked second.
    page.click("#markMode")
    assert page.is_visible("#markPad") and "Done marking" in page.inner_text("#markMode")

    def tap(seconds, fx, fy):
        page.evaluate(f"video.currentTime={seconds}")
        page.wait_for_function("!video.seeking")
        box = page.evaluate("(()=>{const r=video.getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()")
        page.mouse.click(box[0] + fx * box[2], box[1] + fy * box[3])

    tap(1.5, 0.25, 0.4)
    assert page.locator("#clips button").count() == 2
    assert page.evaluate("selected.scout===true && selected.points.length===1 && selected.points[0].source==='scout_mark'")
    x = page.evaluate("selected.points[0].x")
    assert abs(x - 0.25) < 0.02, x
    # The video steps ahead after a tap but stays within the clip.
    page.wait_for_function("!video.seeking")
    assert page.evaluate("video.currentTime>1.5 && video.currentTime<=2.1")
    tap(1.1, 0.3, 0.4)
    tap(1.3, 0.35, 0.45)
    assert page.locator("#clips button").count() == 2
    assert page.evaluate("selected.scout===true && selected.points.length===3")
    assert page.evaluate("selected.points.map(p=>p.frame).join()") == "33,39,45"
    assert page.evaluate("selected.start") == 1.1
    assert "Marked by the scout on 3 frames" in page.text_content("#trackingSupport")
    page.click("#markMode")
    assert page.is_hidden("#markPad")

    # Marker shows only where he was tapped, or dashed between close taps.
    page.evaluate("video.currentTime=1.1+.001")
    page.wait_for_function("!video.seeking")
    assert page.is_visible("#marker")
    assert page.evaluate("getComputedStyle(marker).borderStyle")=="solid"
    page.evaluate("video.currentTime=1.2")
    page.wait_for_function("!video.seeking")
    assert page.is_visible("#marker") and page.evaluate("getComputedStyle(marker).borderStyle")=="dashed"
    page.evaluate("video.currentTime=1.8")
    page.wait_for_function("!video.seeking")
    assert page.is_hidden("#marker")

    # Claude can now draft from the tapped frames. Evidence names them as scout marks.
    page.check("#verified")
    assert page.is_enabled("#suggest")
    page.click("#suggest")
    page.wait_for_function("document.querySelector('#note').value==='Draft example.'")
    evidence = moments[-1]["context"]["evidence"]
    assert evidence["scoutMarkedFrames"] == 3 and evidence["markedFrames"] == 3, evidence
    assert len(moments[-1]["frames"]) == 3
    assert "described" not in moments[-1]["context"]

    assert page.locator("#frameLinks button").count()==2
    page.locator("#frameLinks button").last.click()
    page.wait_for_function("video.paused && !video.seeking")
    expected=(moments[-1]["frames"][2]["frame"]+.5)/evidence["fps"]
    assert abs(page.evaluate("video.currentTime")-expected)<.001

    # A changed position invalidates the previous model observation.
    page.click("#approve")
    page.click("#markMode")
    tap(1.5, 0.65, 0.45)
    page.click("#markMode")
    assert page.is_disabled("#approve") and not page.is_checked("#verified")
    assert page.is_disabled("#print") and page.input_value("#note")=="Draft example."
    assert page.locator("#frameLinks button").count()==0
    assert "marker changed" in page.inner_text("#reviewGuide")
    page.click("#lookRight")
    assert page.is_checked("#verified") and page.is_disabled("#print")
    assert "previous marker" in page.inner_text("#reviewGuide")
    assert page.is_enabled("#suggest")
    page.click("#suggest")
    page.wait_for_function("!drafting && !selected.markerChanged")
    assert len(moments)==2 and page.is_disabled("#print")
    assert page.locator("#frameLinks button").count()==2
    page.fill("#note","Scout correction")
    assert page.locator("#frameLinks button").count()==0
    page.click("#approve")
    page.click("#markMode")
    tap(1.5, 0.7, 0.45)
    page.click("#markMode")
    assert page.input_value("#note")=="Scout correction"
    page.check("#verified")
    assert page.is_disabled("#suggest") and page.is_enabled("#approve")

    # One-line description on a sequence with a single tapped frame.
    page.click("#markMode")
    tap(3.5, 0.5, 0.5)
    page.click("#markMode")
    assert page.locator("#clips button").count() == 3
    assert page.is_disabled("#suggest")
    assert page.is_disabled("#describeGo")
    page.fill("#describe", "Scores on a backhand")
    assert page.is_disabled("#describeGo")  # not yet verified
    page.check("#verified")
    page.fill("#describe", "short")
    assert page.is_disabled("#describeGo")
    page.fill("#describe", "Scores on a backhand")
    assert page.is_enabled("#describeGo")
    page.click("#describeGo")
    page.wait_for_function("document.querySelector('#note').value==='Draft example.'")
    ctx = moments[-1]["context"]
    assert ctx["note"] == "Scores on a backhand" and ctx["described"] is True
    assert len(moments[-1]["frames"]) == 1
    assert page.locator("#frameLinks button").count()==0
    assert "scout’s description" in page.inner_text("#detail")
    page.click("#approve")
    assert "Draft example." in page.inner_text("#report")
    assert not errors, errors
    assert "From scout description" in page.inner_text("#report")
    print("mark and describe passed")
