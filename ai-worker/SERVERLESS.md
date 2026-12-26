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
