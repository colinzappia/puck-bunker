"""Runpod queue handler. Ephemeral per-job files, no credentials in job input."""
import base64
import os
import tempfile
import time
from pathlib import Path

from broadcast import analyze
from reel import render
import subprocess


def handle(job, device="cuda"):
    data = job["input"]
    number = data["number"]
    if not isinstance(number, str) or not (number.isascii() and number.isdigit() and 1 <= len(number) <= 2):
        raise ValueError("Invalid number")
    if len(data["video"]) > 4000000:
        raise ValueError("Video exceeds inline upload limit")
    raw = base64.b64decode(data["video"], validate=True)
    if raw[4:8] != b"ftyp":
        raise ValueError("Expected MP4")
    with tempfile.TemporaryDirectory() as folder:
        directory = Path(folder)
        video = directory / "source.mp4"
        video.write_bytes(raw)
        started = time.monotonic()
        result = analyze(video, directory / "analysis", number,
                         Path(os.environ["PB_YOLOX"]), Path(os.environ["PB_OCR"]), device)
        output = {"analysis": {k: result[k] for k in ("source_key", "size", "number", "fps", "frames")}}
        output["analysis"]["points"] = [
            {k: p[k] for k in ("frame", "x", "y", "track_id")} for p in result["points"]]
        if data.get("reel") and result["points"]:
            render(video, result, directory / "raw")
            reel = directory / "review.mp4"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(directory/"raw/review.mp4"),
                            "-vf","scale=960:-2","-c:v","libx264","-crf","25","-pix_fmt","yuv420p",
                            "-movflags","+faststart",str(reel)],check=True)
            if reel.stat().st_size <= 1800000:
                output["reel"] = base64.b64encode(reel.read_bytes()).decode()
        output["seconds"] = round(time.monotonic()-started,3)
        return output


if __name__ == "__main__":
    import runpod
    os.umask(0o077)
    runpod.serverless.start({"handler":handle})
