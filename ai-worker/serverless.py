"""Runpod queue handler. Ephemeral per-job files, no credentials in job input."""
import base64
import os
import tempfile
import time
from pathlib import Path

from broadcast import analyze
from reel import studio_reel
import subprocess


def check_clip(video):
    """Apply the short clip limit even for submissions outside the browser."""
    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
        "-show_entries", "format=duration", "-of", "csv=p=0", str(video)
    ], timeout=10))
    if not 0 < duration <= 30:
        raise ValueError("Choose an MP4 up to 30 seconds")


INLINE_REEL_BYTES = 1_800_000


def inline_reel(source, directory, frames, fps):
    """Preserve timing and all candidate/context frames within the response limit."""
    if frames<=0 or fps<=0:
        raise ValueError("Invalid review timeline")
    # Leave space for the initial VBV burst, codec headers and MP4 tables.
    rate = int(.85*8*INLINE_REEL_BYTES/(frames/fps+1))
    for name,options in (
            ("review.mp4",["-vf","scale=960:-2","-crf","25"]),
            ("compact.mp4",["-vf","scale=720:-2","-crf","26","-maxrate",str(rate),
                            "-bufsize",str(rate)])):
        reel = directory/name
        subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(source),
                        "-an","-c:v","libx264",*options,"-pix_fmt","yuv420p",
                        "-movflags","+faststart",str(reel)],check=True)
        if 0<reel.stat().st_size<=INLINE_REEL_BYTES:
            count = subprocess.check_output([
                "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(reel)
            ], timeout=15).strip()
            if count == str(frames).encode():
                return base64.b64encode(reel.read_bytes()).decode()
    return None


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
        # Sampling stride describes the published timeline, not detector cadence.
        output["analysis"]["stride"] = result.get("stride", 1)
        output["analysis"]["review_intervals"] = result.get("review_intervals", [
            {k: group[k] for k in ("start_frame","end_frame","observed_s","unobserved_frames")}
            for group in result.get("review_groups", [])])
        if colour == "white" and os.getenv("PB_BLUE_LINE") == "1":
            from blue_line import review_cues
            output["analysis"]["review_cues"] = review_cues(video, result)[:12]
        if "ending_conflict_frame" in result:
            output["analysis"]["ending_conflict_frame"] = result["ending_conflict_frame"]
        output["analysis"]["colour"] = colour
        output["analysis"]["ocr_frames"] = result.get("ocr_frames", [])
        output["analysis"]["cut_frames"] = result.get("cut_frames", [])
        output["analysis"]["points"] = [
            {k: p[k] for k in ("frame", "x", "y", "track_id")} for p in result["points"]]
        for point, public in zip(result["points"], output["analysis"]["points"]):
            if point.get("source") in ("detector", "bidirectional_gap", "bidirectional_flow", "repeated_frame", "zoom_detector"):
                public["source"] = point["source"]
        if data.get("reel") and result["points"]:
            count = studio_reel(video, result, directory / "raw")
            reel = inline_reel(directory/"raw/review.mp4",directory,count,result["fps"])
            if reel:
                output["reel"] = reel
        output["seconds"] = round(time.monotonic()-started,3)
        return output


if __name__ == "__main__":
    import runpod
    os.umask(0o077)
    runpod.serverless.start({"handler":handle})
