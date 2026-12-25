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
