[V2 service, audit and validation instructions](V2.md)

# Experimental automatic tracking worker

This is an offline research prototype, not a production feature. No manual seed is required. It detects people, tracks them with BoT-SORT, and uses repeated OCR matches and white-jersey filtering to propose target coordinates. It abstains on conflicting candidates. It does not establish continuous identity, detect shifts, or render video.

## Run locally or on a GPU worker
Use Python 3.11 in a virtual environment. Install requirements, obtain a compatible detector checkpoint (class 0 must represent players/persons), and verify model and dependency commercial licensing before use. EasyOCR may download model weights on first run. Only use footage you have permission to process.

```sh
python -m pip install -r ai-worker/requirements.txt
python ai-worker/track.py /path/to/clips/*.mp4 --number 19 --weights /path/to/model.pt --output-dir results
```

Initial implementation supports white jerseys only. Detector and OCR are not hockey validated. Output coordinates are normalized; y is bottom of bounding box. Candidate points are not verified identities. Missing points must not be interpolated across gaps.

## Pilot acceptance
Label target visibility and identity independently on the 11 Joseph clips. Measure correct highlights / all highlights, correct highlights / visible target samples, and identity switches. Inspect every false positive. Aim for >=95% precision and >=90% coverage of identifiable samples before production. These are targets, not results. No model benchmark has been run yet.

Next: hockey-specific detector and jersey recognition, camera-cut detection, reidentification, rendering, then authenticated asynchronous integration with studio.html. Do not deploy this worker as a public endpoint.

Add `--report` with a verified ISO date supplied privately in `PB_BIRTHDATE` to generate a local text review sheet per clip. Keep footage, JSON and reports outside the site tree. The report contains timestamps, sample counts and ambiguity flags. Review the original frames for jersey and team before drawing conclusions. Run `python -m unittest discover -s ai-worker` for offline regression tests.

## CPU close-up review

The optional panel mode requires Tesseract 5 with English data and Python packages opencv-python-headless and numpy. It only handles tightly framed bright rectangular panels containing dark digits. It checks two OCR configurations per patch. An isolated reading, an unreadable number or multiple matches interrupt continuity. False matches on scoreboard graphics and ads remain possible. It measures normalized panel centers. The person detector measures the bottom center of the box.

```sh
python ai-worker/track.py /private/clip.mp4 --number 19 --panels --output-dir /private/review --report
```

For reports, supply PB_BIRTHDATE privately before starting the worker. The .vtt file provides candidate review captions for a local player. The default stride samples every third frame. The text file lists first and last observed samples in seconds. Repeated observations may share the same recognition error. Treat every window as a request for review.

## Offline evaluation

Run `python ai-worker/evaluate.py /private/review/001.json /private/labels.json`. Create independent labels with matching video basename, jersey number as a string, fps, decoded frames count and a targets object. Each sampled frame number as a string maps to a normalized [left, top, right, bottom] rectangle around the target or null for no identifiable target. Missing labels invalidate the run. Precision counts predictions inside target boxes divided by all predictions. Visible recall divides those same hits by identifiable target samples. A null ratio indicates an empty denominator. Review overlapping boxes manually since point containment alone cannot confirm identity.

## Private Supabase pilot

This is a batch job. The reader is disabled between runs. It serves only the eleven allowlisted pilot objects. Do not place media, output, signing credentials or an enabled configuration in the checkout.

1. Run `python ai-worker/access/worker.py /private/new-directory` in a private terminal with Python 3.11+ and cryptography >= 40. The folder must be new. The process holds a fresh Ed25519 private key in memory and prints only the public configuration.
2. An authorized project operator deploys the two source files from access/ (index.ts and handler.mjs) as pb-pilot-reader, substituting the public configuration plus the fixed pilot filename prefix (the portion before the three-digit object number, including the final underscore) for the disabled object in the in-memory deployment payload. Only this version uses custom signature authentication instead of gateway JWT verification. The public configuration expires in 12 minutes. The request signature covers the reader version, object number and timestamp. The clock tolerance is 30 seconds. TLS is required. The service key stays inside Supabase.
3. Check that an unsigned POST returns 403. Resume the waiting worker. Compare byte counts with the private storage metadata. On success or failure, immediately redeploy the disabled version from disk with gateway JWT verification enabled, then check that an unsigned POST returns 401. No bucket grants or public URLs are needed.
4. Use only authorized media. Keep private processing files outside the site. Run `node --test ai-worker/access/test.mjs` and `python -m unittest discover -s ai-worker/access` for offline transfer tests.

## Blue and white jersey 19 pilot

Use OpenCV, NumPy, onnxruntime and a compatible PP-OCRv4 recognition model. The pilot used ch_PP-OCRv4_rec_infer.onnx from rapidocr-onnxruntime 1.4.4 (SHA-256 48fc40f24f6d2a207a2b1091d3437eb3cc3eb6b676dc3ef9c37384005483683b). Inference runs locally.

```sh
python ai-worker/track.py /private/clips/*.mp4 --number 19 --stride 10 --jersey19 /private/models/ch_PP-OCRv4_rec_infer.onnx --output-dir /private/review --report
```

Supply the verified date privately as described above. The first pass finds candidate digit pairs and compensates for rotation before OCR. The second pass reads every frame near those candidates. A window needs two matching OCR observations with consistent optical flow in between. JSON coordinates track the number on a sleeve or back. A window ends at the last supported observation. Sample coverage uses all decoded frames as its denominator. Sparse search can miss an entire play. Review captions and timestamps locally before making any scouting claims. This mode has only been tried on this pilot and does not establish precision, recall, identity or shift duration.

## White and blue pilot

Use a constant frame rate source. This offline option keeps the original worker and panel mode available. It targets white and blue against black and gold. The uniform heuristic does not prove club identity.

```sh
python ai-worker/track.py /private/game.mp4 --white-blue --weights /private/yolo11n.pt --number 19 --stride 1 --output-dir /private/run
python ai-worker/reel.py /private/game.mp4 /private/run/001.json /private/new-reel
python -m unittest discover -s ai-worker
node tests/studio-candidates.cjs
```

The CPU path checks torso colours every sample and tests upright and tilted OCR crops. It splits on lost evidence, abrupt motion or appearance changes, duplicate reads, conflicting full-length numbers and likely cuts. Adjacent tracker ID changes require unique spatial and uniform agreement. A fresh segment needs repeated number evidence. This cannot establish continuity through long occlusions. A partial digit alone never confirms 19. Incorrect OCR and switches between teammates are still possible.

Link the same video in Studio, enter the number and white jersey colour, then use **Import candidate JSON** on a clip without existing points. File metadata must match. Imported moments start unapproved. Check each highlight before using Studio's approved-only render. Each overlay lasts one source frame. The private CLI reel requires stride 1, has no audio and includes every candidate with a source frame index. Windows are contiguous observations and do not count toward Studio shift statistics. The existing report eligibility rules still apply.

### Identity audit

Keep validation clips separate from tuning. Label every frame without seeing predictions. Use the evaluate.py format above, counting partially visible targets too. Resolve uncertain visibility independently before scoring. Run `python ai-worker/verify.py /private/run/001.json` to get the prediction digest. In a separate pass review every predicted frame against the source and add these fields to the private labels file.

* Set manual to true and reviewer to a reviewer identifier only after human verification.
* Set prediction_sha256 to the printed digest.
* Map frame strings in identities to target, opponent, teammate, other or uncertain. Include exactly the predictions. Uncertain predictions count against precision.

Run `python ai-worker/verify.py /private/run/001.json /private/labels.json`. The digest binds decisions to one output. It cannot establish reviewer independence. The switch list records direct transitions from the target to another skater. Inspect all errors for switches after gaps too. Pool correct counts, highlights and visible frames across the complete held-out set before dividing. Do not extrapolate sampled runs to full-frame coverage.

### Reviewed ice-plane measurements

`python ai-worker/ice.py result.json calibration.json` prints timestamped measurements for independently verified samples only. Supply matching video basename, fps, number, units "m" and samples keyed by frame strings. Each reviewed sample needs verified true, contact [x,y] at the skate contact in normalized image coordinates, and image_to_ice as a 3 by 3 homography for that frame mapping normalized image points onto a common rink plane in metres. Optional puck_m and opposing_carrier_m are independently established rink [x,y] locations. Do not project an airborne puck.

Finite differences break at missing samples and segment changes. Camera calibration error and contact jitter amplify in speed changes and turns. These research measurements cannot establish edge quality, a tactical gap grade, possession or decision quality. Only synthetic geometry has been tested.

## Experimental wide-angle reader and frame review

The optional `--jersey-weights` mode takes a trusted CPU-loadable PARSeq state dictionary for the 97-token, 32×128 PARSeq base architecture. Install a compatible [PARSeq](https://github.com/baudm/parseq/tree/1902db043c029a7e03a3818c616c06600af574be) package on PYTHONPATH with timm, torchvision and Pillow. Pass a state dictionary only, without a training checkpoint wrapper. Use weights licensed for the intended purpose. Research weights are excluded from this repo. The reference jersey research code has a noncommercial restriction. No clearance for commercial use is implied.

The reader tests three torso views, requires an end token and scores over the full character vocabulary. Multiple views of one observation count once. Large crops use the existing EasyOCR path. Adjacent frames are correlated and token probabilities are not identity probabilities.

```sh
python ai-worker/track.py /private/game.mp4 --white-blue --number 19 --weights /private/yolo11n.pt --jersey-weights /private/state.pt --stride 10 --output-dir /private/run
python ai-worker/dense.py /private/game.mp4 /private/run/001.json /private/run/dense.json
python ai-worker/reel.py /private/game.mp4 /private/run/dense.json /private/review
python ai-worker/label.py /private/game.mp4 /private/run/dense.json /private/labels
```

For a constant 50 fps recording the example samples at 5 Hz. Choose a stride of 2–30 frames yielding at least 4 Hz for refinement. The second pass checks optical flow from both endpoints within a single supported track. It drops all intermediate points if flow fails, paths diverge or a frame loses uniform support. A successful motion check is not an independent jersey read. Import dense.json into Studio for frame-level review.

Open review.html in the generated private folder. Keep the JPEGs alongside it. This uses one image per sampled frame and is intended for short validation clips with adequate disk space. The first pass labels white-jersey visibility. Resolve uncertain frames independently before locking. In the second pass inspect each highlighted player. Use Save progress before closing. Resume requires a matching prediction digest. The reviewer must explicitly attest to the final export. Run verify.py on the same result and exported labels. This tool hides overlays in the first pass, but the file contains predictions. Use separate personnel and controlled access for blinded evaluation. Never publish review folders.

The Studio candidate importer also accepts blue_white_19 runs on pilot clips up to 64 MiB. It verifies the linked source with a local SHA-256 digest, so private working copies can be renamed. The digit-center coordinates differ from player boxes. Each moment remains unapproved and requires human review. Keep candidate files outside the public repository.

### Score a private white #19 review

For a single offline file, use `python ai-worker/label.py /private/game.mp4 /private/run/dense.json /private/review.html --standalone`. Keep the HTML private because it contains the footage. Complete visibility first, then check every circle. After **Verify and export**, the page shows the clip scores and links to questionable markers. Editing a decision hides those scores until the next export.

Run `python ai-worker/benchmark.py --pair /private/run/dense.json /private/game.mp4.labels.json` on the exported labels. Add a separate `--pair` for each distinct source. Precision uses all markers as the denominator. Coverage uses all visible frames. Both count only correct identities in the numerator. A clip used to tune the tracker cannot establish performance on new games.

When reviewing a revised run of the same clip, use `python ai-worker/resume_review.py OLD_RESULT OLD_LABELS NEW_RESULT NEW_PROGRESS`. Open the new review and load NEW_PROGRESS with **Resume**. The same reviewer must inspect new and moved circles and export again. Keep the old labels for comparison.

## Combined offline game workflow

Use a local constant-frame-rate source. A 50 fps example with all optional readers follows. The number-specific ONNX mode supports only white and blue #19. Omit `--digits` for other numbers. Omit `--jersey-weights` for EasyOCR throughout the player detector.

```sh
python ai-worker/game.py /private/game.mp4 /private/job --weights /private/yolo11n.pt --number 19 --stride 10 --jersey-weights /private/state.pt --digits /private/ch_PP-OCRv4_rec_infer.onnx --reel
```

Use a new private directory per source and configuration. Repeating the same command reuses completed stages after checking the source, model and code fingerprints. A changed source, model, script or sampling setting requires a new directory. Mid-stage interruptions require that stage to be rerun. Budget storage for local JSON and a silent MP4. Large full-game throughput and variable frame rate sources have not been validated.

The primary path verifies player tracks at the supplied stride. The optional digit reader proposes nearby regions for higher resolution person detection. This second path requires two jersey observations, a unique player with matching uniform and bounded agreement with motion between samples. Local extensions stop on loss of support. If two paths disagree about location the combined output withholds that frame. A handoff between readers requires a shared observation for a continuous segment.

Load the same game in Studio and import `studio.json`. The source check uses SHA-256 over the ordered binary SHA-256 hashes of sequential 4 MiB blocks. Verification stays in the browser. Studio shows possible shifts based on sightings within 0.75 seconds of one another. Select one to seek to two seconds before the first sighting. Use S and D for reviewed on-ice boundaries. Partial sightings cannot establish bench entry or exit. Only marked shifts count in the report. Unapproved candidate moments are excluded from approved reports.

`reel/review.mp4` and `reel/sources.json` are produced for nonempty results with `--reel`. An empty result is unresolved. Both the JSON and the footage are private review material.

### Pilot regression and review

The combined command enables a second search in enlarged blue uniform regions when a digit reader is supplied. To run only this pass alongside the original digit search, add `--magnify` to the `--jersey19` command. Keep outputs from different runs separate.

`python ai-worker/benchmark.py --pair result1.json labels1.json --pair result2.json labels2.json` pools reviewed per-frame counts and lists individual error frames for the supplied set. Supply all intended pairs, including unresolved runs. Empty denominators produce null. It checks prediction digests, source uniqueness, jersey and stride. It cannot attest that labels were made by a human or that the entire intended validation set was included. Pilot tuning clips are unsuitable for estimating generalization.

### Local browser upload

Run the local worker from a trusted checkout with a fresh private directory outside the repository.

```sh
python ai-worker/local_review.py /private/game-review --weights /private/yolo11n.pt --jersey-weights /private/state.pt --digits /private/ch_PP-OCRv4_rec_infer.onnx --stride 10
```

Open the private URL printed in the terminal on that same computer. The fragment is an access secret. Do not paste it into a public ticket, expose the port or forward the link. The server binds a random loopback port and accepts one video up to 32 GiB. It saves a copy, processes it locally and exposes only this job's result files through authenticated requests. Keep sufficient disk space for the copy, the reel and intermediate files. Stop the worker with Ctrl+C after processing. The private folder remains on disk. For very large results, open the files in its job subdirectory directly. Only trusted inputs and model files should be used.

After downloading the JSON, link the same recording in Studio, enter the jersey number and white colour, and import the candidate JSON. Uploading to this local worker does not send a video to the hosted Studio or call the AI drafting API.

### Black and gold tracking review

Use a 30 fps, 16:9 broadcast and a two-digit jersey number. The first pass
samples every sixth frame. With an OCR model, the worker scans up to 12
frames on either side of isolated reads scoring at least 0.45. These are
search hints only. Two distinct frames scoring at least 0.72 must support
a location through optical flow. Paths stop at detected camera cuts, lost
uniform evidence or conflicting nearby numbers. Each path reaches at most
150 frames in either direction. Repeated OCR errors and drift are possible.

A source-matched scan can be reused across numbers. Pass the OCR model to
`analyze` even with `scan_data` to enable the second pass. Cached observations
are never modified. For comparisons keep the video, scan and weights fixed,
count marked source frames separately from reel padding, and inspect new
locations against independent player and visibility annotations.

A possible shift ID groups moving-clock intervals up to 12 seconds apart
when the gap has continuous timer evidence and no detected cut or prolonged
clock freeze. This relies on the supported score graphic. IDs are review
aids only. Gaps remain unmarked and a replay may still show a running clock.
Do not derive ice time, shift counts or identity accuracy from these IDs.

Run `python benchmark.py --black-number 12 --pair tracking.json labels.json`
for independently labeled footage. Include the exact source_key and colour
"black" in the labels alongside the exhaustive visibility boxes and manual
identity decisions required by verify.py. The default benchmark remains white 19.

Short tracking gaps of up to 74 missing frames get a second pass using optical
flow on grayscale combined with a gold mask. Both directions must reach the
opposite endpoint and agree throughout. A blocked frame, detected cut, conflicting
track, conflicting jersey or lost uniform evidence vetoes recovery. Recovered
points have source `bidirectional_gap`. They do not count as new number reads.

For a development spot check, run `python sample_check.py tracking.json samples.json`.
Copy source_key, frames, number, colour and fps from the matching video result.
In samples, map source frame strings to normalized upper-body rectangles
[left, top, right, bottom], null for confirmed absence, or "unresolved".
Unsampled frames are ignored. Use the exhaustive benchmark for acceptance.
