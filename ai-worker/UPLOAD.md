# Clip size limit and upload path (design note, not built)

Status: design only. No storage, upload route or paid processing has been added or run.

## Current limit
- The on-demand pilot sends the clip inline as base64 through `api/studio-analyze.js` to Runpod.
- Vercel caps request bodies at about 4.5 MB and base64 adds about 33%, so the code accepts at most 4,000,000 base64 characters, which is roughly a 3 MB MP4 and 30 seconds.
- Studio can prepare a smaller copy on the scout's device (`studio-clip.js`), which makes larger clips usable but cannot add detail back.

## Measured effect (one clip, eyeballed, not an accuracy result)
- Example: a 22 s 1280x720 broadcast clip is 10.1 MB (about 3.5 Mbps). Fitting it in 3 MB needs about 1 Mbps, i.e. roughly 960 px wide.
- In a side-by-side crop of one frame, a back-of-jersey number that is readable in the original is smeared after compression. Numbers on small, distant skaters were not readable in either version.
- This is one frame from one clip judged by eye. It shows the direction of the loss; it does not quantify the effect on recognition. Measuring it needs labelled footage and the worker's own number reads at both sizes.

## Options
1. Private storage with signed URLs (recommended if approved): the browser asks the API for a short-lived signed upload URL for a private bucket (Supabase Storage or an S3-compatible service), uploads the original clip directly, and the worker downloads it with a signed read URL. Keep inline upload for clips of 3 MB or less. Delete objects automatically after the job (for example 24 hours).
2. Keep the 3 MB inline path and improve on-device preparation (for example, crop to the active ice or keep resolution and drop frame rate, the existing experimental 5 fps option). No new storage, but still bitrate-bound.
3. Send only crops around candidate skaters. Avoids storing full footage, but needs a reliable first-pass detector on the device.

## Decisions needed before building option 1
- Footage rights: broadcast video stored on a third-party bucket, even briefly.
- Retention: automatic deletion period; no public URLs; admin-only access.
- Cost: storage and egress rates, plus the Runpod time for longer clips (cold start and execution limits would also need raising).
- Privacy wording in Studio must change from "stays on your computer" wherever the original is uploaded.
