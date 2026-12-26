# Ottawa white 12 — first-period regression

Run `python period_check.py` in ai-worker with the worker dependencies.
For a fresh digit pass, run
`python period_check.py --refresh /path/to/frames /path/to/rec.onnx`
using PP-OCRv4 and zero-based five-digit JPEG filenames, every tenth
frame from the 30 fps 1280x720 broadcast (MD5 929f3cfb23dcf82db1de09b679a02891).
The cached pass needs neither weights nor video.

The seven detection windows contain 326 samples selected around OCR
candidates from a 5,634-sample search. Each window resets tracking.
The fixture stores YOLOX boxes, white and dark scores, camera motion and
localized OCR hits. Refresh reuses boxes and motion. The localized reader
targets narrow leading digits on white at 720p and is experimental.
Only the post-gap uniform safeguard is shared with the main broadcast worker.

84 reviewed marker positions from the corrected reel (including manual
extensions outside the detection windows) form the positive set.
A match requires the reference x inside the box and the top within
one quarter of box height of the reference y. The 29 forbidden boxes
identify the opposing 12, official and goalie in the frozen detections.
These exact boxes cannot grade a different detector. Other marks remain
ungraded. Unlabelled times are unknown, never assumed absent.

| Development run | Matched | Missed | Misplaced | Forbidden | Ungraded marks |
|---|---:|---:|---:|---:|---:|
| Original period pilot before manual correction | 67 | 17 | 0 | 27 | 6 |
| Localized torso association and gap guard | 67 | 17 | 0 | 0 | 2 |

These examples informed tuning and include detector-derived labels.
They cannot measure generalization, full-period precision, or shift coverage.
An independent visibility pass on unseen windows is still required.

## Adaptive development replay

Run `python ottawa_review.py` or use Python 3.11+ and FFmpeg with
`python ottawa_review.py --render period.mp4 review.mp4`. Use a fresh
output path. The source checksum protects against applying stored boxes to
unrelated footage. The silent MP4 has one second of context on each side
where possible. The JSON maps zero-based source frames to reel offsets
at 30 fps with exclusive clip ends. Marker movement between consecutive
samples up to ten frames apart is linear interpolation, never scored.

The two additional windows were selected after inspecting misses.
The rescan fixture stores fresh YOLOX and PP-OCRv4 detections at 6 Hz
around source frames 19610 and 42230. No corrected coordinates are used
for tracking. The first window has inconsistent associations and is withheld.
The second adds 11 matches on the original 3 Hz grid. Result: 78/84,
six misses, zero forbidden boxes and four ungraded marks on that grid.
Intermediate 6 Hz positions are outside this score.

For new 720p30 work, adaptive.review_pass accepts a sparse map of source
frame numbers to pixel boxes, coarse (frame, confidence) tuples for one
white number, and broadcast.Detector and Numbers instances. It schedules
isolated reads for a second pass. The scheduler has synthetic tests only.
The selected-window replay does not evaluate proposal recall. Clip groups
describe visible sequences, not bench changes, actual shifts or ice time.
No service defaults or Claude billing paths change.

## Review in Studio on the development branch

From the repository root, generate the source-bound review file with
`python ai-worker/ottawa_review.py --studio period.mp4 Ottawa12-studio.json`.
Open Studio with `?engine=v2`, select white 12, link the original period
and choose **Import candidate JSON**. The file may be renamed. Studio
checks its contents. The edited reel and the reel's frame map cannot
substitute for the original period and this JSON.

Six review intervals contain 94 detector samples at mixed cadence.
Markers appear only on sampled frames. The scout must verify identity
throughout each interval before requesting drafts. Drafting and report
generation in a live environment can incur Claude charges.

Run `python tests/studio-engine.py --ottawa period.mp4 Ottawa12-studio.json`
for the offline browser test. It uses the real video and intercepts all
requests, including authentication and model calls. It checks the six
intervals, approval gate, draft for the first interval, citation replay and
invalidation after editing. No private footage is included in the repository.

## Montreal A40 development run

Source frames 12900–13017 of the original video, re-encoded at 720p30.
Benchmark MP4 SHA-256 75fe0812a5a69851fdba762f5522491e6a456dad058f39a338214fce9007ad2e.
All timings are individual runs, including model initialization for
broadcast.analyze. The GPU host used onnxruntime-gpu 1.22.0. No saved
tracks were supplied to the analyzer.

| Host | Detection | OCR | Analysis seconds | Frames marked |
| --- | --- | --- | ---: | ---: |
| Local | CPU | CPU | 42.68 | 84 |
| A40 | CUDA | CPU | 29.03 | 84 |
| A40 | CUDA | CUDA | 8.13 | 84 |

A separate queue run with both CUDA providers took 12.19 seconds
including FFmpeg. It used the ASGI test client with a test identity.
The private pod had no inbound service port. The origin preflight and
unauthenticated rejection passed. Production routing and authenticated
end-to-end uploads remain unverified.

Both the local and final queued job met the existing box tolerance at
9 of 12 reviewed frames. Frames 80 and 110 were withheld and frame 90
fell outside tolerance. This small development segment does not establish
identity precision, game coverage, or processing time on longer recordings.

## Full first period, broadcast worker revision 9be9a73

The serverless test used the original shared MP4, 56,340 frames at 30 fps.
The recovered run reported 1,999,621 ms execution time on an A40. It
sampled the entire period at 5 Hz, with bidirectional refinement. No manual
player seed was supplied. The first completed run expired before collection.
The retained run is the repeat. See SERVERLESS.md for replay instructions.

| Pass | Marks | Candidate groups | Reference matches | Outside tolerance | Withheld on reference | Exclusion overlaps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Broadcast | 3489 | 14 | 46 | 3 | 35 | 18 |
| Ottawa uniform veto | 781 | 8 | 38 | 0 | 46 | 0 |

The unfiltered pass included maroon players, the white goalie and an
official. The optional --ottawa-uniform veto uses median helmet, torso,
waist and sock colour support on a track and in local windows. It drops
short fragments and never adds marks. It was developed on the same footage.
It lost eight previously matching samples. Do not promote it to the generic
worker without independent evaluation. It cannot distinguish teammates.

The 84 reference positions come from selected windows. Of the retained
marks, 44 more fall at ungraded locations on the ten-frame grid and 699
are outside that grid. The zero outside-tolerance count cannot be used
as an identity precision estimate. Exclusion overlap uses IoU >= 0.5
rather than the exact box matches in the earlier replay. Group count
includes context windows, not an estimate of shifts or ice time.

## Full-period number recovery experiment

Run from ai-worker with the original period, retained serverless payload,
YOLOX person detector and number recognition ONNX weights. Choose a new
private output directory. Keep footage and observations out of Git.

```sh
python period_recovery.py /private/period.mp4 /private/observations.json.gz /models/person.onnx /models/rec.onnx /private/recovery
```

The CLI checks the source digest. It scans at 3 Hz on original and JPEG
frames for dark digits on light fabric, then revisits candidate regions
at 6 Hz. Isolated proposals trigger a short full-rate OCR search.
Multiple versions of a crop count once per time bin. Recovery requires
repeated readings on the same reciprocally linked skater and independent
uniform evidence. Conflicting boxes suppress the marker. Optical flow
can fill short gaps on supported links. The CLI saves search hits,
candidate observations, score and a review reel when candidates survive.
The reference labels are read only for scoring.

The local replay used fresh whole-period OCR and reused cached person
detections for identical source frames where available. It produced 1,106
marked frames across 11 candidate groups. Of 84 selected reference positions,
69 matched, 15 were withheld and zero were misplaced. No exclusion boxes
overlapped. Another 57 marks on the grid and 980 off-grid were ungraded.
The new sequence around 11:17 is outside the scored set. This is a development
benchmark on one player. Independent visibility and identity labels are
still required to evaluate the precision and coverage targets.
