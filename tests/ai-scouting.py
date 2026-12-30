"""Offline admin portal tests. Optional original Ottawa period for saved results."""

import os, sys, re, subprocess, tempfile, base64, json
from pathlib import Path
from playwright.sync_api import sync_playwright

white_rate = 10 if os.getenv("STUDIO_WHITE_SAMPLE_FPS")=="10" else 5
sealed = re.search('sealed:"([^"]+)"', Path("api/studio-analyze.js").read_text())[1]
black_sealed = re.search('oshawa:.*?sealed: "([^"]+)"', Path("api/studio-analyze.js").read_text())[1]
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
    fixture = json.loads(Path(sys.argv[3]).read_text())["analysis"] if len(sys.argv)==4 else {}
    maroon = fixture.get("colour")=="maroon"
    for mode in ["denied", "offline", "online", "resume", "batch", "multi"] + (
        (["saved"] if len(sys.argv) > 1 and sys.argv[1]!="-" else [])
        + (["queue"] if len(sys.argv) == 4 else [])
    ):
        page = browser.new_page()
        if mode=="offline":
            page.set_viewport_size({"width":375,"height":812})
        page.set_default_timeout(45000)
        errors = []
        uploads = []
        checks = []
        page.on("dialog", lambda dialog: dialog.accept())
        sample = Path(sys.argv[2]) if mode == "queue" else small
        page.on("pageerror", lambda e: errors.append(str(e)))

        def respond(route):
            url = route.request.url
            name = url.split("/")[-1].split("?")[0]
            if url.endswith("/vendor/mp4-muxer/index.js"):
                return route.fulfill(path="vendor/mp4-muxer/index.js")
            if "supabase-js" in url:
                return route.fulfill(
                    content_type="application/javascript",
                    body="""window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'test'}}})}})}""",
                )
            if name in (
                "studio.html",
                "studio-clip.js",
                "studio-editor.html",
                "ai-scouting.js",
                "ai-scouting.css",
                "puck-bunker-logo.png",
            ):
                return route.fulfill(path=name)
            if name == "studio-analyze":
                payload = route.request.post_data_json
                if mode=="multi" and payload["mode"]=="queue_start":
                    uploads.append(base64.b64decode(payload["video"]))
                    return route.fulfill(json={"job":str(len(uploads))})
                if mode=="multi" and payload["mode"]=="queue_status":
                    checks.append(payload["job"])
                    if len(checks)==1 or (payload["job"]=="3" and checks.count("3")<=4):
                        return route.fulfill(status=503,body="Temporary failure")
                    import hashlib
                    raw=uploads[-1]
                    key=hashlib.sha256(hashlib.sha256(raw).digest()).hexdigest()
                    return route.fulfill(json={"status":"COMPLETED","analysis":dict(
                        source_key=key,size=len(raw),number="19",fps=30,frames=60,
                        points=[] if len(uploads)==1 else [dict(frame=0,x=.5,y=.5,track_id=1)])})
                if mode == "queue" and payload["mode"] == "queue_start":
                    assert payload["colour"] == ("maroon" if maroon else "white")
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
                if mode in ("resume","batch") and payload["mode"] == "moment":
                    assert len(payload["frames"]) == 6
                    assert all(f["img"].startswith("data:image/jpeg;base64,") for f in payload["frames"])
                    evidence=payload["context"]["evidence"]
                    assert evidence["samples"] == evidence["markedFrames"] == 30
                    assert evidence["unmarkedFrames"] == 0
                    assert len(evidence["time_normalizedXY"]) == 6
                    assert payload["context"]["evidence"]["identity"] == "Scout verified"
                    return route.fulfill(json={"ok":True,"result":{"what_he_does":"Draft example.","frame_refs":[1,2]}})
                if mode == "resume" and payload["mode"] == "evidence_report":
                    assert [m["text"] for m in payload["moments"]] == ["Test note"]
                    return route.fulfill(json={"ok":True,"result":{"claims":[
                        {"kind":"summary","text":"Fixture summary","refs":[1]}]}})
                assert route.request.post_data_json == {"mode": "engine_access"}
                return route.fulfill(
                    status=403 if mode == "denied" else 200,
                    json={
                        "admin": True, "drafts":mode in ("resume","batch"),
                        "serverless": mode in ("queue","multi"), "whiteSampleRate":white_rate,
                        "maroon": mode == "queue" and maroon,
                        "dedicatedWorker": mode in ("online","resume","batch"),
                        "oshawa": {"bytes":852728953,"number":"12","sealed":black_sealed},
                        "archive": {
                            "bytes": 849367349,
                            "number": "12",
                            "sealed": sealed,
                        },
                    },
                )
            if (
                url.startswith("https://engine.puckbunker.com/jobs")
                and mode in ("online","resume","batch")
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
                            review_cues=[dict(kind="possible_blue_line_crossing",track_id=tid,
                                              start_frame=10,end_frame=14) for tid in (2,1,1)],
                            unconfirmed_windows=[dict(start_frame=40,end_frame=48),
                                                 dict(start_frame=1,end_frame=10)],
                            points=[
                                dict(frame=i, track_id=1+i//30, x=0.5, y=0.5,
                                     source="bidirectional_gap" if i < 5 else "detector")
                                for i in range(60 if mode=="batch" else 30)
                            ],
                        )
                    )
                return route.fulfill(json={"state": "done"})
            route.fulfill(status=404, body="")

        page.route("**/*", respond)
        page.goto("https://test.local/studio.html"+("?engine=v2" if mode=="offline" else ""))
        page.wait_for_function("notice.textContent!=='Checking admin access…'")
        if mode == "denied":
            assert page.is_hidden("#workspace")
        else:
            if mode=="multi":
                page.fill("#number","19")
                files=[dict(name=f"{i}.mp4",mimeType="video/mp4",buffer=small.read_bytes()+bytes(i))
                       for i in (1,1,2,3)]
                files[-1]["buffer"]+=bytes(3000001)
                page.set_input_files("#file",files)
                page.click("#options summary")
                assert not page.is_checked("#sampleWhite")
                assert page.inner_text("#whiteRate")==str(white_rate)
                page.check("#sampleWhite")
                page.click("#start")
                assert f"{white_rate} fps" in page.inner_text("#confirmTarget")
                assert "4 paid jobs" in page.inner_text("#confirmTarget") and not uploads
                page.click('button[value="send"]')
                page.wait_for_selector("#results")
                page.get_by_role("button",name="Check existing job").click()
                page.get_by_role("button",name="Open review").wait_for()
                assert checks==["1","1","2","3","3","3","3","3"], checks
                assert len(uploads)==3 and len(uploads[-1])<3000000
                compressed=Path(tmp)/"white.mp4"
                compressed.write_bytes(uploads[-1])
                assert subprocess.check_output(["ffprobe","-v","error","-select_streams","v",
                    "-show_entries","stream=avg_frame_rate","-of","csv=p=0",str(compressed)]).strip()==f"{white_rate}/1".encode()
                assert "No confirmed matches" in page.inner_text("#queueList")
                assert "Duplicate skipped" in page.inner_text("#queueList")
                page.fill("#note","Keep this")
                page.click("#queueList button")
                assert not page.input_value("#note")
                page.click("#queueList button")
                assert page.input_value("#note")=="Keep this"
                assert not errors, errors
                page.close()
                print("multi passed",flush=True)
                continue
            if mode=="queue":
                page.click("#start")
                assert "step 1" in page.inner_text("#status")
                page.set_input_files("#file",small)
                page.wait_for_function("digest!==null")
                page.click("#start")
                assert "step 2" in page.inner_text("#status")
                oversized=Path(tmp)/"big.mp4"
                oversized.write_bytes(small.read_bytes()+bytes(3000001))
                page.set_input_files("#file",oversized)
                page.wait_for_selector("#prepare")
                page.click("#start")
                page.wait_for_function("file?.name==='analysis-clip.mp4' && digest!==null")
                assert page.is_hidden("#prepare")
                assert not uploads
            if mode=="queue" and maroon:
                page.fill("#colour","Maroon")
                page.fill("#number","9")
            elif mode in ("saved","offline"):
                page.wait_for_selector("#library")
                assert page.is_visible("#playerFields")
                assert page.evaluate("document.body.scrollWidth<=innerWidth")
            else:
                page.fill("#number", fixture["number"] if mode=="queue" else "12")
            if mode=="saved":
                source=Path(sys.argv[1])
                with page.expect_file_chooser() as dialog:
                    page.click("#oshawa" if source.stat().st_size==852728953 else "#ottawa")
                dialog.value.set_files(source)
            else:
                page.set_input_files("#file",sample)
            if mode == "offline":
                page.wait_for_function(
                    "document.querySelector('#status').textContent.includes('No saved')"
                )
                assert page.is_enabled("#start")
                assert page.is_visible("#start")
                assert page.inner_text("#start").startswith("Analyze Player")
                assert page.inner_text("#availability")=="AI tracking paused"
                assert page.is_hidden("#editing")
                assert page.locator("#editor").get_attribute("src") is None
                page.fill("#number","17")
                page.fill("#player","Sample Player")
                page.click("#tools")
                editor=page.frame_locator("#editor")
                editor.locator("#appRoot").wait_for(state="visible")
                editor.locator("#v").wait_for(state="attached")
                page.wait_for_function("editor.contentWindow.document.getElementById('pNum').value==='17'")
                assert editor.locator("#pName").input_value()=="Sample Player"
                page.click("#tools")
                assert page.input_value("#number")=="17"
            else:
                if mode=="saved":
                    page.wait_for_function("digest!==null")
                    assert page.input_value("#number")=="12"
                    assert page.input_value("#colour")==("Black" if Path(sys.argv[1]).stat().st_size==852728953 else "White")
                if mode=="queue":
                    assert "prepaid Runpod credit" in page.inner_text("#notice")
                    page.wait_for_function("digest!==null")
                page.wait_for_function("digest!==null && video.readyState>=1")
                page.click("#start")
                if mode=="queue":
                    page.click('#confirmAnalysis button[value="cancel"]')
                    assert not uploads
                    page.click("#start")
                    page.click('#confirmAnalysis button[value="send"]')
                page.wait_for_selector("#results")
                if mode=="saved" and Path(sys.argv[1]).stat().st_size==852728953:
                    assert page.locator("#clips button").count()==19
                    assert page.input_value("#note")
                    page.click("#next")
                    assert "2 / 19" in page.inner_text("#interval")
                    page.click("#previous")
                elif mode != "queue":
                    assert page.locator("#clips button").count() == (6 if mode == "saved" else 2 if mode=="batch" else 1)
                assert page.locator("#clips button").count() > 0
                assert page.is_disabled("#approve")
                if mode in ("online","saved"):
                    page.click("#editSequence")
                    m=page.frame_locator("#editor").locator("#mNote")
                    m.wait_for(state="attached")
                    assert m.input_value()==page.input_value("#note")
                    m.fill("Updated in the editor")
                    page.click("#useNote")
                    assert page.input_value("#note")=="Updated in the editor"
                    assert not page.is_checked("#verified")
                    page.click("#editSequence")
                    page.wait_for_selector("#useNote")
                    assert page.frame_locator("#editor").locator("#momList .item").count()==1
                    page.click("#tools")
                if mode=="queue" and fixture["number"]=="22" and fixture["frames"]==110:
                    assert page.evaluate("autoCandidates(clips).map(c=>[c.start,c.end])")==[[0,5.6],[16.4,20.4]]
                    assert page.evaluate("autoCandidates(clips.map(c=>({...c,clockState:'clock_stopped'}))).length")==0
                    assert "7.2–13.6s" in page.inner_text("#summary")
                    page.click("#fullClip")
                    page.wait_for_function("!video.paused")
                    page.evaluate("video.currentTime=10")
                    page.wait_for_function("!video.seeking && video.currentTime>=10 && !video.paused && document.querySelector('#marker').hidden")
                    page.evaluate("video.currentTime=18")
                    page.wait_for_function("!video.seeking && selected.start>10 && !document.querySelector('#marker').hidden")
                    page.evaluate("video.pause()")
                    page.locator("#clips button").first.click()
                    page.evaluate("video.pause()")
                if mode=="batch":
                    assert "dashed markers · 5" in page.text_content("#trackingSupport")
                    page.check("#verified")
                    page.locator("#clips button").nth(1).click()
                    assert "dashed markers" not in page.text_content("#trackingSupport")
                    page.check("#verified")
                    assert "(2)" in page.inner_text("#draftBatch")
                    page.click("#draftBatch")
                    page.wait_for_function("document.querySelector('#batchStatus').textContent.startsWith('2 drafts ready')")
                    assert page.is_disabled("#print")
                    page.locator("#clips button").first.click()
                    assert page.input_value("#note")=="Draft example."
                elif mode == "resume":
                    assert page.is_disabled("#suggest")
                    assert page.is_disabled("#compose")
                else:
                    assert page.is_hidden("#suggest")
                if mode=="queue" and json.loads(Path(sys.argv[3]).read_text()).get("reel"):
                    with page.expect_download() as dl:
                        page.click("#save")
                    assert dl.value.path().read_bytes()==base64.b64decode(json.loads(Path(sys.argv[3]).read_text())["reel"])
                page.check("#verified")
                if mode == "resume":
                    assert "Analyze sequence" in page.inner_text("#reviewGuide")
                    page.click("#suggest")
                    page.wait_for_function("document.querySelector('#note').value==='Draft example.'")
                    assert page.is_disabled("#print")
                page.fill("#note", "Test note")
                page.click("#approve")
                assert "Test note" in page.inner_text("#report")
                if mode == "resume":
                    assert page.locator("#rinkCues button").count()==1
                    page.click("#rinkCues button")
                    page.wait_for_function("document.querySelector('#video').paused && !document.querySelector('#video').seeking")
                    assert abs(page.eval_on_selector("#video","v=>v.currentTime")-14.5/30)<.001
                    assert "blue-line" not in page.inner_text("#report")
                    assert page.locator("#unconfirmed button").count()==1
                    page.click("#unconfirmed button")
                    page.wait_for_selector("#possiblePlay[open]")
                    assert page.eval_on_selector("#possibleVideo","v=>v.playbackRate")==.5
                    page.click("#possiblePlay button")
                    assert "Test note" in page.inner_text("#report")
                    page.click("#compose")
                    page.wait_for_selector("#claims button")
                    assert "Fixture summary" in page.inner_text("#claims")
                    page.click("#claims button")
                page.click("#report button")
                page.click("#reject")
                assert page.is_hidden("#claims")
                assert "Test note" not in page.inner_text("#report")
        assert uploads == ([sample.read_bytes()] if mode in ("online", "resume", "queue", "batch") else [])
        assert not errors, errors
        page.close()
        print(mode, "passed", flush=True)
    browser.close()
