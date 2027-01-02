# Admin short clip pilot

The review page uses the authenticated studio-analyze API. Keep STUDIO_SERVERLESS unset until a metered test is approved. Set RUNPOD_ENDPOINT_ID and a sensitive server-only RUNPOD_API_KEY scoped to job requests. Enable with STUDIO_SERVERLESS=1 and redeploy. Disable by removing the switch and redeploying. Cancel outstanding jobs separately. Key rotation invalidates signed polling handles.

Use a queue endpoint with zero minimum workers and one maximum. The tested bootstrap revision is 7629140. A cold start can take longer than the clip. The UI accepts short MP4 clips up to 3 MB and 30 seconds for white jerseys. Payloads travel inline to Runpod. This route has no persistent game storage. Review identity before approving observations.

Run node tests/serverless.cjs and node tests/studio-report.cjs locally. Browser regression uses python tests/ai-scouting.py PERIOD_MP4 SHORT_MP4 RESULT_JSON with private local fixtures and mocked network responses. A real signed-in submission, polling and download must still be tested following credential setup. Compare identity against independent annotations before making accuracy claims.

## Isolated period benchmark

Use a separate zero-minimum queue worker with PB_PERIOD_JOB=1 and PB_REV
pinned to a reviewed commit containing period_job.py. The on-demand Studio
endpoint should never have this flag. This experiment accepts a Drive file ID,
byte count, SHA-256 and jersey number in the authenticated job input. It
requires a file already readable by the worker without login. Do not change
sharing to use this path. It is unsuitable for private production storage.
Keep IDs, job input, outputs and footage out of version control.

The worker checks size and digest before running broadcast.analyze on CUDA.
The compressed return contains source metadata and frame-level boxes.
Start a collector immediately after enqueueing. Provider results expire.
Use a restricted job credential from the server environment. Example commands
from ai-worker with a private output directory and httpx installed

    python collect_period.py "$ENDPOINT" "$JOB" /private/results
    python period_result.py "/private/results/$JOB.gz" /private/period.mp4 /private/run-01 --reel

The collector issues only status requests. It can reconnect to a live job
but cannot restore expired output. The scorer accepts only the exact Ottawa
white 12 source, compares every tenth frame with existing development labels,
and flags overlap with previously excluded boxes at IoU >= 0.5. These are
review alerts, not verified switches. The reference score's ungraded count
is limited to the ten-frame grid. All other marks are separate. The reel
includes context and omits isolated single-frame groups. Markers are drawn
only on returned frames, without filling gaps. Candidate groups are not shifts.

### Recovering interrupted status checks

Studio retries temporary status failures after 1, 2 and 4 seconds. It never
automatically retries job creation. After a signed ticket arrives, the tab
can retain it in session storage for lookup for up to ten minutes. Lookup
requires the same signed-in user, analysis file digest, jersey and colour.
The server validates the signature and user on every check.

After a refresh, choose the same file and player in the same tab. A matched
single clip offers Check existing job. This retrieves the existing result
without submitting another upload or requesting Claude writing. For a batch,
the normal confirmation still applies to new jobs. Matching pending tickets
are reused after local preparation. If uncertain, open a single matching
clip first. A different compression output has a different fingerprint.

Recovery is unavailable without session storage or a returned ticket.
Closing the tab, changing browsers or exceeding the lookup window can lose
access. Check the provider before authorizing another submission. This
feature does not persist video, reports, notes or consent to new charges.

### Matching local samples to detector cadence

The optional white-jersey compression checkbox still uses 5 fps unless the
Studio API environment sets STUDIO_WHITE_SAMPLE_FPS=10. For a private trial
with PB_CONTINUITY=1 on the worker, set the API option to 10 to preserve
ten distinct samples per second when available. Changing the API option
does not enable the worker experiment. The unchecked path remains 30 fps.
Original short files within the size limit bypass compression. An input
already sampled at 5 fps cannot regain missing frames by re-encoding.

For an offline timing regression test with Chromium, Playwright, NumPy and
OpenCV available, run from the repository root with private 10 fps clips
of 30 seconds or less.

```sh
python tests/studio-compression.py "$WHITE19" "$WHITE22"
STUDIO_WHITE_SAMPLE_FPS=10 python tests/ai-scouting.py
```

The timing check compares each decoded copy frame to its source sample.
It catches blank starts and major seek errors. It does not measure jersey
readability or tracking accuracy. No file is submitted to a worker.

### Compare tracking before and after compression

Use a private 10 Hz source clip up to 30 seconds long. Set PRIVATE to a new
path outside the site and repository. Keep both videos and run folders
together. The following commands run Chromium and local CPU inference only.

```sh
umask 077
python tests/studio-compression.py "$VIDEO" --keep "$PRIVATE"
python ai-worker/broadcast.py "$VIDEO" "$PRIVATE/source" --number "$NUMBER" --weights "$PERSON" --ocr "$OCR" --continuity
python ai-worker/broadcast.py "$PRIVATE/10.mp4" "$PRIVATE/copy" --number "$NUMBER" --weights "$PERSON" --ocr "$OCR" --continuity
python ai-worker/compression_audit.py "$VIDEO" "$PRIVATE/source" "$PRIVATE/10.mp4" "$PRIVATE/copy"
```

The audit checks run fingerprints and per-frame visual alignment, then lists
inclusive frame ranges with lost, added or shifted markers. A shift means
the centres differ by more than 40 percent of the shorter player box height,
accounting for image aspect ratio. This is a review threshold. A shifted
box can be a different skater or a change of pose or detection size.
Neither run establishes identity accuracy. For the human benchmark use
the same original footage and the independent review workflow in V2.md.

### Local Studio and worker integration

From the repository root, use a private white-jersey MP4 of at most 30 seconds,
local ONNX weights, Chromium, Playwright, FFmpeg and the CPU worker dependencies.

```sh
python tests/studio-local-clip.py "$VIDEO" "$PERSON" "$OCR" "$NUMBER" --require-draft
```

This test intercepts browser requests locally. It runs the short-clip handler
on CPU with continuity and blue-line detection enabled. Files over 3 MB go
through Studio's 10 fps WebCodecs path. Smaller files retain their original
encoding. If a reel is returned, FFmpeg checks that it decodes. The test
checks the frame references sent for automatic drafting and simulates an
uncertain Claude reply. The draft must be withheld. Omit `--require-draft`
to inspect clips with insufficient tracking evidence. This test does not
exercise hosted authentication, Runpod or live Claude.

The short-clip handler accepts `PB_BLUE_LINE=1` in the worker environment
for white jerseys. The default is off. When enabled, Studio receives up to
12 possible crossing intervals, each tied to one track. A crossing is a
screen-space cue for reviewing adjacent frames. It cannot establish puck
possession, attacking direction or a successful zone entry.

Two crossings in the same screen direction 1.2–6 seconds apart can
produce a possible transition replay. The stripe slopes must have
opposite signs and the track must continue between the two cues.
Studio suppresses this replay on stopped clocks, edited tracks and
intervals containing motion estimates. The elapsed time is measured
between the second frames of each crossing pair. With six distinct
samples, the automatic draft can include four line views and two jersey
reads. The model receives no inferred transition label.

To check the paired cues locally, run the following from the repository
root with the fixtures described in `tests/private-replay.py`. The full
worker result must match the compressed Runpod output frame for frame.

```sh
python tests/private-replay.py /private/fixtures --compressed19 /private/job.json --line-result /private/studio.json
```

Add `--save-tracking /private/tracking.html` to retain the offline white 19
tracking export after checking its marker gaps and playback links. Use a
new filename. The replay simulates authentication and model responses.
The saved tracking export contains no model-written observations.

A requested reel uses the original 960-pixel-wide H.264 export first. If
that exceeds the inline 1,800,000-byte limit, the worker retries at 720
pixels wide with a bitrate budget based on the actual reel duration. It
keeps the same frame rate, markers and context. When neither file fits,
tracking results still return without an inline download.

To compare separate encodes, add `--keep "$NEW_PRIVATE_DIRECTORY"` outside
the repository. This stores the submitted MP4, matching worker JSON and
any returned reel. Compare source keys before attributing changes to the
tracker. For an exact replay, use the stored submitted.mp4 as the input
so Studio skips encoding.

Browser H.264 encoders may produce slightly different pixels on repeat
encodes of the same source. To preserve the submitted source key on retry,
Studio reuses up to six prepared copies in page memory for ten minutes.
It matches the signed-in user, source content digest, trim and encoding
options. Single inputs above 128 MiB skip this extra hash. Batches already
compute the digest. Reloading or leaving the page discards the copies.
This does not store video in browser storage or authorize a new job.
Run `python tests/studio-prepared-copy.py` from the repository root to
check reuse and isolation in Chromium without a worker.

For two encodes at the same native rate, run the two broadcast commands
and the audit with the corresponding video paths. Both runs must sample
at 8–12 Hz with the same detector stride. For example, a 30 fps pair
uses a stride of three. The audit compares every video frame, including
those between detector samples. The marked_sample_frames count includes
recovered boxes at sample times. The motion_estimates count includes
both recovered boxes and intermediate optical flow positions. These
counts overlap and should never be added to obtain a total.

### Updating an existing endpoint

Run `python -m unittest test_serverless_bundle` from ai-worker before a
release. The startup command on an existing endpoint can be an older copy
of serverless-start.sh. Replace that command and its PB_REV pin together
on the test endpoint. A revision change alone leaves the old download list
in place. The worker fingerprints pan_reentry.py even with continuity off.
The optional blue line path imports blue_line.py. Preserve the previous
command, pin and flags together for rollback. The import test runs locally
and does not verify GPU runtime availability or authorize paid requests.

### Private report downloads

**Save tracking evidence with video** includes a full-clip replay of the
unverified positions. **Next marker gap** pauses on the first frame of the
next unmarked interval and wraps at the end. The full replay omits rejected
sequences, corrected tracks and scout taps. Missing markers can reflect
review decisions or tracking gaps even when the player is visible.

**Save report with video** creates a standalone HTML document locally from
approved observations. Open it in a browser that can play the source MP4.
Each approved interval has a replay button. Frame-linked notes retain the
original source timestamps and seek within the embedded analysis copy.
Draft interpretations and rejected notes stay out of the download.

The file includes each referenced analysis clip in full. This may include
audio and footage outside the approved intervals. Anyone with the downloaded
file can play it without signing in. Keep it in private storage. The export
supports clips up to 30 seconds and a combined 32 MB of source media to
bound browser memory use. Print / Save PDF remains available for longer games.

### Optional review recovery

After tracking one short clip, **Save progress in tab** keeps a snapshot
for up to 30 minutes. This is separate from pending-job recovery and is
off by default. Saving replaces the previous snapshot. Save again after
edits. Only one completed review at a time is supported, with a maximum
of 30 seconds and 32 MB. Batches, manual-only sessions and archived games
are excluded.

After refreshing, sign in with the same account, select the same MP4,
colour and jersey number, then choose **Resume saved review**. If Studio
prepared a trim it downloads the matching MP4 at save time. Keep that
private file and choose it to restore the original timestamps. Re-encoding
may produce different bytes.

The snapshot includes tracking, sequence decisions, marker edits and
observation text. For a trim it also includes the original name and offset.
It excludes video bytes, access tokens, report interpretations, reels and
spending consent. Tab storage contains the owner, clip fingerprint, jersey,
colour and expiry alongside the encrypted payload. The key is derived
from the MP4, so anyone with both the MP4 and stored data could read it.
Clear saved progress before leaving a shared device. Storage restrictions
and closing the tab can prevent recovery. Export approved observations
separately for long-term use.

The short clip PB_BLUE_LINE pilot also checks for a sustained red light in
the boards region during the same decode. A red_light cue requires a clear
0.6 s lead-in and at least 0.4 s of consistent light across adjacent frames
without a known cut. This experimental broadcast-specific filter can mistake
advertising for a lamp and miss dim, small or obscured lamps. Studio replays
the preceding three seconds for context. The cue has no player ID, does
not modify tracking and cannot establish a shot, goal, assist or scorer.

### Missing serverless receipts

Before sending a paid job, Studio records a ten-minute warning for the
signed-in user, prepared clip digest, colour and number. Where available,
the original digest and preparation settings also identify the same trim
if WebCodecs emits different bytes after a reload. The warning holds no
video, filename or key for accessing Runpod. It lives in the same tab's
session storage with a page-memory fallback. An accepted job with a signed
ticket uses the existing status-only recovery path. A dropped or malformed
receipt instead requires an explicit duplicate-charge decision on resubmit.
Declining sends no further request and stops the batch.

A warning cannot recover a missing Runpod job ID or guarantee exactly-once
billing across tabs, devices or expired sessions. If the receipt never
arrives, check the provider job history before starting another job. An
unrecognized response status leaves the signed ticket available. A pending
cancellation rechecks the same ticket without automatic Claude writing.

### Repeated footage in a batch

Studio skips identical source or prepared file hashes. For batches it also
compares six 48 × 27 luminance samples from each original in browser memory.
A close match across moving scenes of similar duration prompts before another
upload. Declining skips that copy. Keeping both flags possible overlap in
approved notes and offline reports, and sends a shared group number with
approved observations to Claude. The samples are discarded after the batch.

This check can miss shifted trims, alternate angles, static scenes and clips
that fail to seek within twelve seconds. A match is a warning, never proof of
identity. Different files alone cannot establish a repeated hockey behaviour.

### Playback across a pan

Short automatic reviews with a gap of at least one second between markers
offer an optional skip control. It starts unchecked. It does not trim the
source, skip the beginning or ending, or change the evidence timeline.
Paused seeking and manual marking remain available. The standalone tracking
export offers this option during full playback and clears it when a gap is
inspected. Use `--save-22 /private/review22.html` with the paired replay
test to retain the private export.

For the white 22 development clip, two clipped detections at 13.5 and 13.6 s
precede the previously marked return. They passed the same-track, team,
inside-edge and foot-position checks. The interval [7.1, 13.5) remains
unmarked. The candidate has 135 positions on 220 frames. The two extra
samples are displayed as estimates and cannot supply direct jersey reads.
