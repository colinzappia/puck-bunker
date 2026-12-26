"""Extract review clips with source timestamps from sampled 30 fps detections."""

import json
import subprocess
import cv2
import numpy as np


def windows(points, count, cuts=()):
    groups = []
    for frame in sorted(points):
        if not 0 <= frame < count:
            raise ValueError("Frame outside source")
        if (
            not groups
            or frame - groups[-1][-1] > 30
            or any(groups[-1][-1] < c <= frame for c in cuts)
        ):
            groups.append([])
        groups[-1].append(frame)
    output = []
    offset = 0
    for i, group in enumerate(groups):
        if len(group) < 2:
            continue
        first, last = group[0], group[-1]
        lower = max([0] + [c for c in cuts if c <= first])
        upper = min([count] + [c for c in cuts if c > last])
        if i:
            lower = max(lower, (groups[i - 1][-1] + first) // 2)
        if i + 1 < len(groups):
            upper = min(upper, (last + groups[i + 1][0]) // 2)
        start, end = max(lower, first - 30), min(upper, last + 31)
        output.append(dict(start=start, end=end, reel_start=offset, samples=group))
        offset += end - start
    return output


def render(video, points, output, number, cuts=(), *, exact=False):
    cap = cv2.VideoCapture(str(video))
    try:
        if cap.get(5) != 30 or (cap.get(3), cap.get(4)) != (1280, 720):
            raise ValueError("Expected 720p30")
        clips = windows(points, int(cap.get(7)), cuts)
        if not clips:
            raise ValueError("No candidate sequences")
        with subprocess.Popen(
            [
                "ffmpeg",
                "-v",
                "error",
                "-n",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "bgr24",
                "-s",
                "960x580",
                "-r",
                "30",
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "21",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(output),
            ],
            stdin=subprocess.PIPE,
        ) as enc:
            for j, clip in enumerate(clips, 1):
                if not cap.set(1, clip["start"]):
                    raise ValueError("Seek failed")
                marks = {}
                samples = clip["samples"]
                if exact:
                    marks = {i: points[i] for i in samples}
                for a, b in (() if exact else zip(samples, samples[1:])):
                    if b - a > 10:
                        continue
                    for n in range(a, b + 1):
                        marks[n] = np.rint(
                            np.array(points[a]) * (b - n) / (b - a)
                            + np.array(points[b]) * (n - a) / (b - a)
                        ).astype(int)
                for n in range(clip["start"], clip["end"]):
                    ok, img = cap.read()
                    if not ok:
                        raise ValueError("Short source")
                    if n in marks:
                        l, y, r, _ = marks[n]
                        x = (l + r) // 2
                        tri = np.int32([[x - 14, y - 30], [x + 14, y - 30], [x, y - 7]])
                        cv2.fillConvexPoly(img, tri, (0, 215, 255))
                        cv2.polylines(img, [tri], True, (10, 20, 30), 2)
                    img = cv2.copyMakeBorder(
                        cv2.resize(img, (960, 540)), 0, 40, 0, 0, 0, value=(32, 24, 16)
                    )
                    cv2.putText(
                        img,
                        f"WHITE #{number}     /     CANDIDATE {j:02}     /     SOURCE {n//1800:02}:{n//30%60:02}     /     REVIEW REQUIRED",
                        (18, 567),
                        0,
                        0.62,
                        (160, 225, 255),
                        1,
                        cv2.LINE_AA,
                    )
                    enc.stdin.write(img.tobytes())
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError("FFmpeg failed")
        output.with_suffix(".json").write_text(
            json.dumps(
                dict(
                    source=video.name, number=number, fps=30, clips=clips, boxes=points
                ),
                indent=2,
            )
        )
    finally:
        cap.release()


def studio_candidates(video, points, number, cuts=()):
    """Bind sparse detections to the original file, never the edited reel."""
    from combine import source_key

    cap = cv2.VideoCapture(str(video))
    try:
        if cap.get(5) != 30 or (cap.get(3), cap.get(4)) != (1280, 720):
            raise ValueError("Expected 720p30")
        count = int(cap.get(7))
    finally:
        cap.release()
    samples = []
    for track, clip in enumerate(windows(points, count, cuts), 1):
        for frame in clip["samples"]:
            l, t, r, b = points[frame]
            if frame % 5 or not (0 <= l < r <= 1280 and 0 <= t < b <= 720):
                raise ValueError("Invalid sampled detection")
            samples.append(dict(frame=frame, track_id=track, x=(l+r)/2560, y=(t+b)/1440))
    return dict(method="adaptive_white_v1", source_key=source_key(video),
                coordinate="box_center", video=video.name, size=video.stat().st_size,
                width=1280, height=720, number=number, fps=30, frames=count,
                stride=5, points=samples)
