"""Runpod queue handler. Ephemeral per-job files, no credentials in job input."""
import base64
import os
import tempfile
import time
from pathlib import Path

from broadcast import analyze
from reel import render
import subprocess


def check_clip(video):
    """Apply the short clip limit even for submissions outside the browser."""
    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
        "-show_entries", "format=duration", "-of", "csv=p=0", str(video)
    ], timeout=10))
    if not 0 < duration <= 30:
        raise ValueError("Choose an MP4 up to 30 seconds")


def handle(job, device="cuda"):
    data = job["input"]
    number = data["number"]
    if not isinstance(number, str) or not (number.isascii() and number.isdigit() and 1 <= len(number) <= 2):
        raise ValueError("Invalid number")
    colour = data.get("colour", "white")
    if colour != "white" and not (colour=="black" and len(number)==2) and not (colour == "maroon" and (len(number)==2 or number in ("0","6","8","9"))):
        raise ValueError("Unsupported jersey")
    if len(data["video"]) > 4000000:
        raise ValueError("Video exceeds inline upload limit")
    raw = base64.b64decode(data["video"], validate=True)
    if raw[4:8] != b"ftyp":
        raise ValueError("Expected MP4")
    with tempfile.TemporaryDirectory() as folder:
        directory = Path(folder)
        video = directory / "source.mp4"
        video.write_bytes(raw)
        check_clip(video)
        started = time.monotonic()
        models = Path(os.environ["PB_YOLOX"]), Path(os.environ["PB_OCR"])
        if colour == "black":
            from black_gold import analyze as black_analysis
            result = black_analysis(video, models[1], number, device)
        elif colour == "maroon":
            from maroon import studio_analysis
            result = studio_analysis(video, *models, number, device)
        else:
            result = analyze(video, directory / "analysis", number, *models, device,
                             continuity=os.getenv("PB_CONTINUITY")=="1")
        output = {"analysis": {k: result[k] for k in ("source_key", "size", "number", "fps", "frames")}}
        output["analysis"]["review_intervals"] = result.get("review_intervals", [
            {k: group[k] for k in ("start_frame","end_frame","observed_s","unobserved_frames")}
            for group in result.get("review_groups", [])])
        output["analysis"]["colour"] = colour
        output["analysis"]["ocr_frames"] = result.get("ocr_frames", [])
        output["analysis"]["points"] = [
            {k: p[k] for k in ("frame", "x", "y", "track_id")} for p in result["points"]]
        for point, public in zip(result["points"], output["analysis"]["points"]):
            if point.get("source") in ("bidirectional_gap", "bidirectional_flow", "zoom_detector"):
                public["source"] = point["source"]
        if data.get("reel") and result["points"]:
            render(video, result, directory / "raw", context=True)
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
