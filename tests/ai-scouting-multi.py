"""Offline test: several clips in one review (context lines, overview and gaps, next to review, looks right,
draft all, one combined report). Mocked network only, no paid calls."""

import base64, hashlib, json, os, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    clips = []
    for i, src in enumerate(("testsrc", "smptebars")):
        p = Path(tmp) / f"clip{i}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"{src}=s=320x240:r=30:d=4",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(p)], check=True)
        clips.append(p)
    browser = pw.chromium.launch(executable_path=next(p for p in ("/usr/bin/chromium", "/usr/bin/google-chrome") if os.path.exists(p)))
    page = browser.new_page()
    page.set_default_timeout(45000)
    errors, uploads, moments, reports = [], [], [], []
    def accept_dialog(d): d.accept()
    page.on("dialog", accept_dialog)
    page.on("pageerror", lambda e: errors.append(str(e)))

    waiting = []
    lose_start = []
    cancellations = []
    def respond(route):
        url = route.request.url
        name = url.split("/")[-1].split("?")[0]
        if "supabase-js" in url:
            return route.fulfill(content_type="application/javascript",
                body="window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'test',user:{id:'fixture'}}}})}})}")
        if name in ("studio.html", "ai-scouting.js", "ai-scouting.css", "puck-bunker-logo.png", "studio-clip.js"):
            return route.fulfill(path=name)
        if name == "studio-analyze":
            payload = route.request.post_data_json
            if payload["mode"] == "queue_start":
                uploads.append(base64.b64decode(payload["video"]))
                if lose_start:
                    return route.abort()
                return route.fulfill(json={"job": str(len(uploads))})
            if payload["mode"] == "queue_cancel":
                cancellations.append(payload["job"])
                return route.fulfill(json={"status":"IN_PROGRESS"})
            if payload["mode"] == "queue_status":
                if waiting:
                    return route.fulfill(json={"status":"IN_PROGRESS"})
                raw = uploads[-1]
                key = hashlib.sha256(hashlib.sha256(raw).digest()).hexdigest()
                # Both clips are tracked for the first 1.5 seconds only.
                return route.fulfill(json={"status": "COMPLETED", "analysis": dict(
                    source_key=key, size=len(raw), number="22", fps=30, frames=120, ocr_frames=[4,22,24],
                    review_groups=[dict(start_frame=0,end_frame=44,observed_s=1.5,unobserved_frames=0)],
                    review_cues=[dict(kind="possible_blue_line_crossing",track_id=tid,start_frame=12,end_frame=15) for tid in (2,1)],
                    points=[dict(frame=i, track_id=1, x=0.5, y=0.5,source="repeated_frame" if i==22 else "detector") for i in range(45)])})
            if payload["mode"] == "moment":
                moments.append(payload)
                if payload["context"]["evidence"]["identity"].startswith("Automated"):
                    assert {4,24} <= {int(f["label"].split()[-1]) for f in payload["frames"]}
                    return route.fulfill(json={"ok": True, "result": {"identity_supported":True, "frame_refs":[1,6] if len(moments)==1 else [0,99],
                        "confidence":"high","what_he_does":"Candidate play."}})
                return route.fulfill(json={"ok": True, "result": {"frame_refs":[1,1] if len(moments)==1 else [1,6],"what_he_does": "Draft for " + payload["context"]["clip"] + "."}})
            if payload["mode"] == "evidence_report":
                reports.append(payload)
                if len(reports)==1:
                    page.evaluate("document.getElementById('number').value='19'")
                return route.fulfill(json={"ok": True, "result": {"claims": [
                    {"kind": "summary", "area": "Overall", "text": "One summary.", "refs": [1, 2]}]}})
            return route.fulfill(json={"admin": True, "drafts": True, "serverless": True, "dedicatedWorker": False,
                "archive": {"bytes": 849367349, "number": "12", "sealed": "x"},
                "oshawa": {"bytes": 852728953, "number": "12", "sealed": "x"}})
        route.fulfill(status=404, body="")

    page.route("**/*", respond)
    page.goto("https://test.local/studio.html")
    page.wait_for_function("notice.textContent!=='Checking admin access…'")
    page.fill("#number", "22")
    page.set_input_files("#file", [dict(name=f"{n}.mp4", mimeType="video/mp4", buffer=c.read_bytes()) for n, c in zip("ab", clips)])
    assert page.is_hidden("#aboutLabel")
    page.fill("#queueList p:nth-of-type(1) input", "Starts behind the net, scores at the end")
    page.click("#start")
    page.click('#confirmAnalysis button[value="send"]')
    page.wait_for_selector("#results")
    page.wait_for_function("batch.every(i=>i.status==='Ready')")

    page.locator("summary",has_text="Tracking details").click()
    assert "1.50 s marked" in page.inner_text("#trackingSupport")
    assert "Shift boundaries unconfirmed" in page.inner_text("#trackingSupport")
    # Overview lists both clips with their gaps.
    overview = page.inner_text("#overview")
    assert "a.mp4" in overview and "b.mp4" in overview and "No marker" in overview, overview
    gaps = page.locator("#overview button").filter(has_text="Mark ")
    assert gaps.count() == 2
    evidence = page.locator(".jerseyEvidence")
    assert evidence.count() == 2
    # Export a different source from the one playing, without scout notes or paid calls.
    with page.expect_download(timeout=10000) as measured:
        page.locator('.saveMeasurements').nth(1).click()
    embedded=measured.value.path().read_text().split('id="data">',1)[1].split('</script>',1)[0]
    payload=json.loads(embedded)
    assert payload['measured'] and len(payload['videos'])==1 and len(payload['notes'])==1
    assert base64.b64decode(payload['videos'][0])==clips[1].read_bytes()
    assert payload['notes'][0]['label'].startswith('b.mp4')
    assert [r['frame'] for r in payload['notes'][0]['refs']]==[4,24]
    assert 'scores at the end' not in embedded and not moments and not reports
    # The same two reads on different shots must stay separate and non-billable.
    page.evaluate("""()=>{
      window.savedNotes=batch[1].notes;
      batch[1].notes=buildClips({...batch[1].analysis,cut_frames:[12]});
      drawOverview();
    }""")
    assert page.evaluate('autoCandidates(batch[1].notes).length===0')
    assert 'No automatic observation' in evidence.nth(1).inner_text()
    assert evidence.nth(1).inner_text().count('One jersey read at')==2
    with page.expect_download(timeout=10000) as split:
        page.locator('.saveMeasurements').nth(1).click()
    split_data=json.loads(split.value.path().read_text().split('id="data">',1)[1].split('</script>',1)[0])
    assert [[ref['frame'] for ref in note['refs']] for note in split_data['notes']]==[[4],[24]]
    assert not moments and not reports
    page.evaluate("batch[1].notes=window.savedNotes;drawOverview()")
    # Only actual detector reads appear. The repeated frame cannot be cited.
    assert evidence.nth(1).locator("button").count() == 3
    evidence.nth(1).locator("button").last.click()
    page.wait_for_function("viewing===batch[1] && video.paused && !video.seeking")
    assert abs(page.evaluate("video.currentTime") - 24.5/30) < .017
    assert not moments

    # A gap button opens that clip at the gap with marking on.
    gaps.nth(1).click()
    page.wait_for_function("viewing===batch[1] && marking")
    assert abs(page.evaluate("video.currentTime") - 1.5) < 0.1
    page.click("#markMode")

    # Next to review walks across clips. Verify, draft all, approve with one click each.
    page.evaluate("goTo({clip:batch[0].notes[0],item:batch[0]},false)")
    page.wait_for_function("viewing===batch[0]")
    assert page.inner_text("#lookRight") == "Marker looks right"
    page.click("#lookRight")
    assert page.is_checked("#verified")
    page.click("#nextTodo")
    page.wait_for_function("viewing===batch[1]")
    page.click("#lookRight")
    assert "(2)" in page.inner_text("#draftBatch"), page.inner_text("#draftBatch")
    page.click("#draftBatch")
    page.wait_for_function("document.querySelector('#batchStatus').textContent.includes('1 withheld for missing frame citations')")
    assert len(moments) == 2
    assert page.input_value("#note") == "Draft for b.mp4."
    assert "(1)" in page.inner_text("#draftBatch")
    page.click("#draftBatch")
    page.wait_for_function("document.querySelector('#batchStatus').textContent.startsWith('1 draft ready')")
    assert len(moments)==3 and moments[-1]["context"]["clip"]=="a.mp4"
    by_clip = {m["context"]["clip"]: m["context"] for m in moments}
    assert by_clip["a.mp4"]["about"] == "Starts behind the net, scores at the end"
    assert "about" not in by_clip["b.mp4"]
    assert page.input_value("#note") == "Draft for b.mp4."
    assert page.inner_text("#lookRight").startswith("Marker and note look right")
    page.click("#lookRight")  # approves b, then moves on to the next undecided sequence (a)
    page.wait_for_function("viewing===batch[0]")
    assert page.input_value("#note") == "Draft for a.mp4."
    page.click("#lookRight")  # approves a; nothing left
    assert "Every sequence is approved" in page.inner_text("#decision")

    # Reject stale player and video references without requesting a report.
    page.evaluate("document.getElementById('number').value='19'")
    page.click("#compose")
    assert 'player or source' in page.inner_text('#reportStatus') and not reports
    page.evaluate("document.getElementById('number').value='22'")
    page.evaluate("window.originalCopy=batch[1].copy; batch[1].copy=new File([new Uint8Array(originalCopy.size)],originalCopy.name)")
    page.click("#compose")
    assert 'player or source' in page.inner_text('#reportStatus') and not reports
    page.evaluate("batch[1].copy=window.originalCopy")
    # A player change while the provider is responding must discard that response.
    page.click("#compose")
    page.wait_for_function("!drafting && document.getElementById('number').value==='19'")
    assert len(reports)==1 and page.is_hidden('#claims')
    assert 'player or source' in page.inner_text('#reportStatus')
    page.evaluate("document.getElementById('number').value='22'")
    # One report across both clips.
    assert page.inner_text("#report").count("Draft for") == 2
    page.click("#compose")
    page.wait_for_selector("#claims button")
    r = reports[-1]
    assert r["scope"].startswith("2 source videos"), r["scope"]
    assert sorted(m["clip"] for m in r["moments"]) == ["a.mp4", "b.mp4"]
    assert page.locator("#claims button").count() == 6
    assert page.inner_text("#claims h3")=="Draft interpretation"
    page.locator('#claims summary').first.click()
    compared=page.locator('#claims details').first.inner_text()
    for note in r['moments']:
        assert note['clip'] in compared and note['text'] in compared
    page.locator('#claims summary').first.click()
    assert page.inner_text("#report h3")=="Approved observations"
    assert page.locator("#report .frameCounts").all_text_contents()==[
        "Frame counts · 45 marked · 0 unmarked · 2 jersey reads · 1 repeated"]*2
    assert "Frame counts" not in str(r["moments"])
    for note in r["moments"]:
        assert len(note["citedSeconds"])==2
        assert all(note["start"]<=t<note["end"] for t in note["citedSeconds"])
    # Export approved observations and cited frames without unapproved model claims.
    with page.expect_download() as saved:
        page.click('#offlineReport')
    offline=browser.new_page()
    offline.context.set_offline(True)
    offline.set_content(saved.value.path().read_text())
    from playwright.sync_api import expect
    media=offline.locator('video')
    expect(media).to_have_js_property('duration',4)
    assert offline.locator('article').count()==2
    assert 'One summary.' not in offline.inner_text('body')
    for i,name in enumerate(('a.mp4','b.mp4')):
        card=offline.locator('article').nth(i)
        assert name in card.inner_text()
        card.locator('button').first.click()
        expect(media).to_have_js_property('paused',False)
        card.locator('button').last.click()
        expect(media).to_have_js_property('paused',True)
        expect(media).to_have_js_property('seeking',False)
        assert abs(media.evaluate('v=>v.currentTime')-44.5/30)<.01
        assert name in offline.inner_text('#status')
        assert offline.locator('i').is_visible()
    offline.close()
    page.context.set_offline(False)
    # The report survives switching clips, and its buttons open the right clip.
    page.locator("#claims button").nth(3).click()
    page.wait_for_function("viewing===batch[1]")
    assert page.is_visible("#claims") and "One summary." in page.inner_text("#claims")
    # A change clears the stale report.
    page.click("#reject")
    assert page.is_hidden("#claims")
    assert not errors, errors
    print("multi-clip workflow passed")
    page.reload()
    page.wait_for_function("notice.textContent!=='Checking admin access…'")
    uploads.clear()
    moments.clear()
    page.fill("#number","22")
    page.set_input_files("#file",[dict(name="game.mp4",mimeType="video/mp4",buffer=c.read_bytes()) for c in clips])
    page.click("#start")
    assert not page.is_checked("#autoWrite")
    page.check("#autoWrite")
    page.click('#confirmAnalysis button[value="send"]')
    page.wait_for_function("document.querySelector('#autoStatus').textContent.startsWith('First pass complete')")
    assert len(moments)==2
    assert [m["context"]["clip"] for m in moments]==["Clip 1 · game.mp4","Clip 2 · game.mp4"]
    assert page.evaluate("reportTime(59.9998)")=="1:00"
    assert page.evaluate("reportTime(1.125)")=="0:01.125"
    for moment in moments:
        evidence = moment["context"]["evidence"]
        assert evidence["samples"] == 44 and evidence["markedFrames"] == 45
        assert evidence["repeatedFrames"] == 1 and evidence["numberReadFrames"] == [4,24]
        assert [f["frame"] for f in moment["frames"]]==[0,4,12,15,24,44]
        assert "possible_blue_line_crossing" not in str(moment["context"])
        assert [f["frame"] for f in moment["frames"] if "candidate jersey read" in f["label"]]==[4,24]
    assert page.locator("#firstPass button").count()==1
    assert "1 withheld for missing or invalid frame references" in page.inner_text("#autoStatus")
    assert page.is_disabled("#print") and not page.is_checked("#verified")
    assert not errors, errors
    page.click("#firstPass button")
    assert page.locator("#frameLinks button").count()==2
    page.locator("#frameLinks button").last.click()
    page.wait_for_function("document.querySelector('#video').paused && !document.querySelector('#video').seeking")
    expected=(moments[0]["frames"][-1]["frame"]+.5)/moments[0]["context"]["evidence"]["fps"]
    assert abs(page.eval_on_selector("#video","v=>v.currentTime")-expected)<.001
    page.click("#lookRight")
    page.wait_for_function("viewing===batch[1]")
    assert page.locator("#report .reportEvidence button").count()==3
    assert "Clip 1 · game.mp4" in page.inner_text("#report")
    page.fill("#note","Second observation")
    page.click("#lookRight")
    page.click("#compose")
    page.wait_for_selector("#claims button")
    assert page.locator("#claims .reportEvidence").first.locator("button").count()==3
    page.emulate_media(media="print")
    assert page.locator("#claims .reportEvidence").first.locator("button").last.is_visible()
    page.emulate_media(media="screen")
    page.fill("#note","")
    page.locator("#report .reportEvidence button").last.click()
    page.wait_for_function("viewing===batch[0] && video.paused && !video.seeking && video.readyState>=2")
    assert abs(page.eval_on_selector("#video","v=>v.currentTime")-expected)<.001
    page.fill("#note","Scout correction")
    assert "Cited frames" not in page.inner_text("#report")
    assert page.locator("#frameLinks button").count()==0
    assert not page.evaluate("selected.automatic")
    assert page.is_disabled("#print")
    page.click("#lookRight")
    page.wait_for_function("viewing===batch[1]")
    page.fill("#note","Second observation")
    page.click("#lookRight")
    page.click("#compose")
    page.wait_for_selector("#claims button")
    assert [m["text"] for m in reports[-1]["moments"]]==["Scout correction","Second observation"]
    for i in range(2):
        link=page.locator("#claims button").nth(i)
        assert f"Clip {i+1} · game.mp4" in link.inner_text()
        assert "0:01.500" in link.inner_text()
        link.click()
        page.wait_for_function(f"viewing===batch[{i}]")
    page.fill("#note","New correction")
    assert page.is_hidden("#claims")
    # Replay the timing of the white 22 return with three recovered detections.
    page.evaluate("""async () => {
      const points=Array.from({length:19},(_,frame)=>({frame,track_id:1,x:.5,y:.5,
        source:[4,12,15].includes(frame)?'zoom_detector':'detector'}));
      const result={points,frames:19,fps:10,ocr_frames:[7,8]};
      batch=[];
      clips=buildClips(result);
      selected=clips[0];
      autoConsent=true;
      await writeFirstPass();
    }""")
    assert "0.15 seconds" in page.inner_text("#reviewGuide")
    assert "No Claude request sent" in page.inner_text("#autoStatus")
    assert len(moments)==2
    assert page.evaluate("""() => {
        const points=selected.points.map(p=>({...p,read:[7,8,12].includes(p.frame)}));
        const clip={...selected,points};
        const evidence=support(clip);
        return !autoCandidates([clip]).length && evidence.cropChecks===3 &&
          evidence.numberReadFrames.join(',')==='7,8';
    }""")
    assert page.evaluate("""()=>{
        const make=(reads,length)=>({...selected,start:0,end:length/10,
          points:Array.from({length},(_,frame)=>({frame,track_id:1,source:'detector',read:frame<reads}))});
        const more=make(11,13), longer=make(8,18);
        const measured=support(more);
        const mixed={points:[{frame:1,source:'scout_mark',read:true},
          {frame:2,source:'repeated_frame',read:true},{frame:5,source:'bidirectional_gap',read:true},{frame:6,source:'zoom_detector',read:true}]};
        return measured.numberReadFrames.length===8 && measured.numberReadCount===11 &&
          autoCandidates([longer,more])[0]===more &&
          trackingSummary(mixed)==='Frame counts · 4 marked · 2 unmarked · 0 jersey reads · 1 marked by scout · 1 repeated · 1 motion-assisted · 1 close-up check';
    }""")
    print("automatic review passed")

    # Refresh after receiving a ticket. Re-selecting the exact input must only poll.
    uploads.clear()
    moments.clear()
    waiting.append(True)
    def choose_single():
        page.reload()
        page.wait_for_function("notice.textContent!=='Checking admin access…'")
        page.fill("#number","22")
        page.set_input_files("#file",clips[0])
        page.wait_for_function("!!digest")
    # Simulate an accepted upload with no receipt and a same-tab reload.
    lose_start.append(True)
    choose_single()
    page.click("#start")
    page.click('#confirmAnalysis button[value="send"]')
    page.wait_for_function("document.querySelector('#status').textContent.includes('No job receipt')")
    assert len(uploads)==1
    lose_start.clear()
    choose_single()
    page.remove_listener('dialog',accept_dialog)
    warnings=[]
    def decline(d):
        warnings.append(d.message)
        d.dismiss()
    page.on('dialog',decline)
    page.click("#start")
    page.click('#confirmAnalysis button[value="send"]')
    page.wait_for_function("document.querySelector('#status').textContent.includes('No additional job')")
    assert len(uploads)==1 and len(warnings)==1 and 'second charge' in warnings[0]
    page.remove_listener('dialog',decline)
    page.on('dialog',accept_dialog)
    uploads.clear()
    print("Unacknowledged upload warning survived refresh")
    choose_single()
    page.click("#start")
    page.check("#autoWrite")
    page.click('#confirmAnalysis button[value="send"]')
    page.wait_for_function("document.getElementById('status').textContent.includes('Tracking players')")
    assert len(uploads)==1
    with page.expect_response(lambda r: r.request.method=='POST' and r.request.post_data_json.get('mode')=='queue_status'):
        page.click('#cancel')
    assert cancellations==['1'] and len(uploads)==1
    assert page.evaluate("gpuJob==='1' && !autoConsent && pendingJob(digest)==='1'")
    waiting.clear()
    choose_single()
    assert "Check existing job" in page.inner_text("#start")
    page.fill("#number","23")
    assert "Check existing job" not in page.inner_text("#start")
    page.fill("#number","22")
    page.click("#start")
    page.wait_for_selector("#results")
    assert len(uploads)==1 and not moments
    assert not page.evaluate("Object.keys(sessionStorage).some(k=>k.startsWith('studio.pending.'))")
    assert not errors, errors
    print("refresh recovery passed")
    page.fill("#note","Private observation for recovery")
    page.check("#verified")
    page.click("#approve")
    page.click("#keepReview")
    page.wait_for_function("document.querySelector('#reviewStatus').textContent.includes('Progress saved')")
    stored=page.evaluate("sessionStorage.getItem(reviewSlot)")
    assert "Private observation" not in stored and clips[0].name not in stored
    choose_single()
    page.wait_for_selector("#resumeReview")
    page.fill("#number","19")
    assert page.is_hidden("#resumeReview")
    page.fill("#number","22")
    page.evaluate("sessionOwner='other';ready()")
    assert page.is_hidden("#resumeReview")
    page.evaluate("sessionOwner='fixture';ready()")
    page.evaluate("window.originalSession=sb.auth.getSession;sb.auth.getSession=async()=>({data:{session:null}})")
    page.click('#resumeReview')
    page.wait_for_function("document.querySelector('#status').textContent.includes('cannot be opened')")
    assert page.is_hidden('#results')
    page.evaluate("sb.auth.getSession=window.originalSession;ready()")
    page.evaluate("""const bad=JSON.parse(sessionStorage.getItem(reviewSlot));
        bad.body=(bad.body[0]==='A'?'B':'A')+bad.body.slice(1);
        sessionStorage.setItem(reviewSlot,JSON.stringify(bad))""")
    page.click("#resumeReview")
    page.wait_for_function("document.querySelector('#status').textContent.includes('cannot be opened')")
    assert page.is_hidden('#results')
    page.evaluate("s=>{sessionStorage.setItem(reviewSlot,s);ready()}",stored)
    page.click("#resumeReview")
    page.wait_for_selector("#results")
    assert 'Private observation for recovery' in page.inner_text('#report')
    assert page.evaluate("selected.state==='Approved' && !autoConsent")
    assert len(uploads)==1 and not moments
    # A trimmed review must use the exact prepared MP4 and preserve source times.
    page.evaluate("trimOrigins.set(file,{name:'period.mp4',offset:42.5})")
    with page.expect_download() as copy:
        page.click('#keepReview')
    assert copy.value.path().read_bytes()==clips[0].read_bytes()
    choose_single()
    page.click('#resumeReview')
    page.wait_for_selector('#results')
    assert page.evaluate("reportSource(approvedAll()[0]).start===42.5")
    assert 'period.mp4' in page.inner_text('#report')
    assert len(uploads)==1 and not moments
    page.click('#clearReview')
    assert not page.evaluate("sessionStorage.getItem(reviewSlot)")
    page.evaluate("s=>{const row=JSON.parse(s);row.until=Date.now()-1;sessionStorage.setItem(reviewSlot,JSON.stringify(row));ready()}",stored)
    assert not page.evaluate("sessionStorage.getItem(reviewSlot)")
    assert not errors,errors
    print("encrypted opt-in review recovery passed")
    # Re-encoding changes the file digest. Compare moving scenes before paying twice.
    versions=[]
    for quality in ("17","31"):
        path=Path(tmp)/f"repeat{quality}.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
            "testsrc=s=640x240:r=30:d=4","-vf","crop=320:240:2*n:0",
            "-c:v","libx264","-crf",quality,"-pix_fmt","yuv420p",str(path)],check=True)
        versions.append(path)
    page.remove_listener("dialog",accept_dialog)
    for keep in (False,True):
        prompts=[]
        def decide(dialog):
            prompts.append(dialog.message)
            dialog.accept() if keep else dialog.dismiss()
        page.on("dialog",decide)
        page.reload()
        page.wait_for_selector("#workspace")
        page.fill("#number","22")
        uploads.clear()
        page.set_input_files("#file",versions)
        page.click("#start")
        page.click('#confirmAnalysis button[value="send"]')
        page.wait_for_selector("#results")
        assert len(prompts)==1 and 'same play' in prompts[0],prompts
        assert len(uploads)==1+keep
        assert page.evaluate("batch.every(i=>!i.visual)&&batch[1].similarTo===batch[0]")
        assert page.evaluate("!!batch[1].analysis")==keep
        page.remove_listener("dialog",decide)
    page.on("dialog",accept_dialog)
    print("re-encoded footage check passed")


    # A failed private job must be retried explicitly. Simulate the server
    # committing the retry but losing its response. Refresh must only probe.
    low_space = [True]
    private = {}
    writes, retries = [], []
    def private_route(route):
        from urllib.parse import urlsplit, parse_qs
        req = route.request
        url = urlsplit(req.url)
        if url.path.endswith('studio-analyze'):
            assert req.post_data_json['mode']=='engine_access'
            return route.fulfill(json=dict(admin=True,serverless=False,drafts=False))
        if not url.path.startswith('/engine/jobs'):
            return respond(route)
        if url.path=='/engine/jobs':
            return route.fulfill(json=dict(enabled=True,jobs=[],blockBytes=16777216,maxBytes=2**31))
        if url.path.endswith('/upload'):
            if low_space:
                return route.fulfill(status=507,body='Storage full')
            params=parse_qs(url.query)
            digest=params['digest'][0]
            key=digest[:32]
            if req.post_data_buffer:
                writes.append(key)
                private[key]=dict(source_key=digest,size=len(req.post_data_buffer),number='22',
                    fps=30,frames=120,points=[dict(frame=i,track_id=1,x=.5,y=.5) for i in range(30)])
            if key not in private:
                return route.fulfill(json={'offset':0})
            return route.fulfill(json=dict(id=key,offset=private[key]['size']))
        key=url.path.split('/')[3]
        assert key in private
        if url.path.endswith('/retry'):
            retries.append(key)
            return route.abort()
        if url.path.endswith('/studio.json'):
            return route.fulfill(json=private[key])
        if key==writes[0] and not retries:
            return route.fulfill(json=dict(state='failed',attempt=1,seconds=3,cost=.01))
        return route.fulfill(json=dict(state='done',attempt=2 if key in retries else 1,seconds=6,cost=.02))
    page.route('**/*',private_route)
    def private_batch(full=False):
        page.reload()
        page.wait_for_selector('#workspace')
        page.fill('#number','22')
        page.set_input_files('#file',clips)
        page.click('#start')
        page.click('#confirmAnalysis button[value="send"]')
        if full:
            page.wait_for_function("!running && batch[0].status.includes('low on storage')")
        else:
            page.wait_for_selector('#results')
    private_batch(full=True)
    assert not writes and not retries
    assert page.evaluate("batch[1].status==='Skipped'")
    low_space.clear()
    private_batch()
    assert len(writes)==2 and not retries
    page.fill('#note','Keep this edit')
    page.get_by_role('button',name='Retry this clip').click()
    page.wait_for_function("batch.every(item=>item.analysis)")
    assert page.input_value('#note')=='Keep this edit'
    assert retries==writes[:1]
    private_batch()
    assert len(writes)==2 and retries==writes[:1]
    assert not errors,errors
    print('Private retry, lost response and upload probe passed')
