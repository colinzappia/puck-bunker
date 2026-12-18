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

## CPU wide-angle development run

The [Koshkina and Elder jersey project](https://github.com/mkoshkina/jersey-number-pipeline) provides a hockey-tuned PARSeq checkpoint. This experiment used its tensor state in a separate PARSeq implementation. Checkpoint SHA-256 was 5a31899866c092ff26b245898d1fb16ecaabcd091afaadeb6a9c056ca6c846e3. The research project's license restricts commercial use. No weights or third-party code were added to the application. Software included torch 2.16.0+cpu, torchvision 0.29.2+cpu, timm 1.0.32 and ultralytics 8.4.245.

The crop survey used the uploaded originals, YOLO11n, BoT-SORT, 960 pixel detector input, 0.2 detection threshold and stride 10. Full body OCR was often unreliable. Upper-body crops recovered repeated reads in 009. A closer central crop helped 007. The resulting hybrid reader was tuned on this footage. Its close-up fallback is EasyOCR.

| Clip | Decoded frames | OCR anchors | Candidate samples | Supported source frames after motion checks |
| --- | ---: | ---: | ---: | --- |
| 002 | 350 | 0 | 0 | None |
| 004 | 400 | 2 | 9 | 0–80 |
| 007 | 1250 | 3 | 8 | 740–810 |
| 009 | 1650 | 4 | 7 | 60–90, 100, 110–120 |

Frame numbers are zero-based and ranges inclusive. No interpolation was used across missing detector samples. Repeating refinement with sequential decoding gave identical JSON for 007 and 009. A visual check of the rendered 007 and 009 crops showed white 19 on the clearer views. These clips have not had independent human labelling. The counts above describe output volume only. Raw video duration, sample yield and mask survival cannot establish target visibility or precision.

A synthetic browser check exercised a drawn rectangle, a saved and resumed review, an absence, a target and an overlapping opponent. The audit reported one correct and one wrong highlight and identified the switch. No human labels were generated for the pilot by this test.
