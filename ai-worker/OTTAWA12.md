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
