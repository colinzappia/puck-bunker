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
