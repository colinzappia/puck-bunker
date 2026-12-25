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

## Cross-reader checks

All eleven original MP4s were transferred using the existing signed pilot reader. All matched storage sizes. The four overlapping uploads also matched byte-for-byte by SHA-256. The reader was restored to its prior disabled configuration with JWT verification. An unsigned probe returned 403 while signed access was enabled and 401 after restoration.

At stride 10 the PP-OCRv4 digit reader returned candidate sequences for 001 (33 frames), 004 (46 frames), and 009 (35 frames). The other eight clips returned none. A close center-ice view at 009 frames 939–950 had readable 19 digits that the original full-frame person path missed. A local detector on a 480 pixel crop found the white and blue skater at each of four probed frames (939, 940, 945, 950). This motivated the additional spatial check in recover.py.

Increasing sampling to 25 Hz in the hybrid person path changed the following development results.

| Clip | Number anchors | Candidate samples | Source ranges at stride 2 |
| --- | ---: | ---: | --- |
| 002 | 0 | 0 | None |
| 004 | 3 | 36 | 18–88 |
| 007 | 5 | 108 | 662–774 and 782–882 |
| 009 | 5 | 22 | 52–94 |

Higher sampling improved the observed span in 007 but shortened the span in 009. These runs do not establish which rate has better precision or visible coverage. A review of sampled crops in 007 showed the white player through the clearer part of the sequence, with blur and unreadable digits near its ends. Inspect these edges manually.

A separate blue-region enlargement experiment on 003 found number 19 at source frames 70 and 90 in the first faceoff. Visual inspection of frames 70, 80 and 90 showed white 19. The full enlarged digit scan produced 27 reads and 31 highlighted frames across two windows, 66–93 and 94–96. Raw OCR reads may be repeated detections of the same view. This was a development check and is not independent ground truth.

In a combined CPU test on the original 009 at stride 10, the hybrid person path and local digit recovery (native digit search) produced 103 highlighted source frames. The first review group covered frames 60–128, including 15 unobserved frames. The second covered frames 909–957. The silent reel decoded to 103 frames at 50 fps and each mapping matched its corresponding result frame. A local Studio browser test with simulated authentication imported 103 points, four unapproved moments and two review groups. No shift or moment was approved. The subsequent enlarged digit mode is a separate configuration requiring its own validation.
