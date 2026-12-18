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
