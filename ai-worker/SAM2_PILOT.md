# SAM 2 pilot (experimental)
V8: SAM 2.1 Tiny, upstream commit 2b90b9f5ceec907a1c18123530e92e794ad901a4. Automatic seed from repeated PARSeq jersey 19 recognition. 25 fps, 251 sampled frames, 211 nonempty masks, longest run 8.36 s. V9: reject empty masks or center jumps >45 pixels per sample at 1920x1080; 194 accepted points, 7.72 s. Identity and mask accuracy unverified. Recovery logic not demonstrated; checkpoints must be spatially associated with a mask before accepting recovery.

Persistent Runpod paths: /workspace/pilot/v3 (recognition), /workspace/pilot/v8 (SAM2 source, tiny.pt, test.py, results.json), /workspace/pilot/v9 (guard.py, results.json, preview.mp4). Reinstall dependencies after container restart. Do not commit footage or credentials.

Full-shift plan: process overlapping 10-second windows, use repeated independent jersey detections with bounding boxes as seeds, associate checkpoints spatially, reject ambiguous overlaps, reset segmentation state on loss and reinitialize from a verified candidate. Save per-frame provenance and unresolved intervals. Validate against labeled footage before reporting precision or recall. Do not deploy to main until validated.
