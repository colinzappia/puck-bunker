# Joseph development log

Baseline commit c4fd5f9. No production deployment. No acceptance benchmark.

## Previous work

The original worker used class 0 YOLO detections, BoT-SORT and EasyOCR on every fifth track observation. Only OCR crops were checked for white pixels. The evidence step bounded support around repeated reads but could propagate identity into an opponent switch with the same tracker ID. The panel experiment requires close-up rectangular panels.

[SAM2 pilot notes](SAM2_PILOT.md) describe PARSeq automatic initialization, 211 nonempty masks among 251 samples, then 194 accepted points after the V9 jump guard. Neither count measures correct identity. The stopped PuckBunker-AI-Dev pod in CA-MTL-1 has a 50 GB volume. The account listed no network volumes or serverless endpoints. No restart or storage changes were made. The pod-local V3, V8 and V9 files were unavailable for direct inspection.

## CPU development checks

* Inspected opening views from all 11 uploads. Source rates were 50 fps. Four originals fit the 32 MiB transfer ceiling (002, 004, 007, 009). Other views were sampled through the video tool.
* Clip 004, first two seconds sampled at 5 Hz, 1280 by 720 lossless reconstruction of ten video-tool images. Baseline YOLO11n with stride 1 emitted zero points. A 20 degree clockwise sleeve correction recovered two high confidence 19 reads where upright OCR read 9 during crop exploration. The first guarded run with multiple angles emitted seven points at 0.0 through 1.2 seconds. Visual inspection placed these on the white center. The other three samples also show him. A silent test reel decoded to seven frames. This is a tuning sequence with no independent manual labels.
* A separate detector survey used 22 sampled 720p images from 002 and 009 across two-second windows starting at 0, 2, 4 and 6 seconds. At confidence 0.2, 960 input produced 214 person detections and 53 uniform candidates. At 1280 the counts were 244 and 55. No exact 19 read appeared in the larger-input candidate crops. These counts include officials and potentially spectators. The images were not a continuous track. More boxes alone do not establish improved recall.
* No inference of actual shift length, skating mechanics, decision quality, puck control or tactical grades from these samples. A calibrated ice plane, verified identities and independent puck, stick and pose evidence are missing.
* Original 004 at 1920 by 1080, 50 fps, stride 10. Before adjacent ID reassociation, two OCR anchors supported nine samples, frames 0 to 80 inclusive every 10 frames. No candidates after the cut. The white center remains visible at frames 90 and 100. Sample yield is not visible-target coverage.
* Original 002 at 1920 by 1080, 50 fps, stride 10. The worker found no anchors or candidate highlights among 35 samples. Target visibility remains unverified.
