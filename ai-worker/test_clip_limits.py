import unittest
from unittest.mock import patch
from serverless import check_clip


class ClipLimits(unittest.TestCase):
    def test_duration_limit(self):
        with patch("serverless.subprocess.check_output", return_value=b"30.0"):
            check_clip("source.mp4")
        for duration in (b"30.01", b"0", b"nan", b"inf", b"N/A"):
            with patch("serverless.subprocess.check_output", return_value=duration):
                with self.assertRaises(ValueError):
                    check_clip("source.mp4")

    def test_continuity_is_worker_controlled(self):
        import base64
        import os
        from serverless import handle

        result = dict(source_key="test", size=[960, 540], number="22", fps=10,
                      frames=10, points=[dict(frame=i,x=.2,y=.6,track_id=1,source=kind)
                        for i,kind in enumerate(("bidirectional_gap","bidirectional_flow","repeated_frame","zoom_detector","private"))])
        video = base64.b64encode(b"0000ftypisom").decode()
        for flag in (None, "0", "1"):
            with self.subTest(flag=flag), patch.dict(os.environ, PB_YOLOX="model", PB_OCR="ocr", PB_BLUE_LINE="0"), \
                    patch("serverless.check_clip"), patch("serverless.analyze", return_value=result) as analyze:
                if flag is None:
                    os.environ.pop("PB_CONTINUITY", None)
                else:
                    os.environ["PB_CONTINUITY"] = flag
                output = handle({"input": {"number": "22", "video": video, "continuity": flag != "1"}})
                self.assertEqual([p.get("source") for p in output["analysis"]["points"]],
                                 ["bidirectional_gap","bidirectional_flow","repeated_frame","zoom_detector",None])
                self.assertIs(analyze.call_args.kwargs["continuity"], flag == "1")

    def test_crossing_cues_require_worker_opt_in_and_keep_detector_labels(self):
        import base64
        import os
        from serverless import handle

        video = base64.b64encode(b"0000ftypisom").decode()
        points = [dict(frame=i, x=.5, y=.5, track_id=3, source="detector",
                       reads={"22": .98}, box=[.4,.4,.6,.6]) for i in (3,4)]
        result = dict(source_key="test", size=12, number="22", fps=10, frames=10, points=points)
        cue = dict(kind="possible_blue_line_crossing", track_id=3, start_frame=3, end_frame=4)
        for flag in ("0","1"):
            with self.subTest(flag=flag), patch.dict(os.environ, PB_YOLOX="model", PB_OCR="ocr",
                    PB_BLUE_LINE=flag), patch("serverless.check_clip"), \
                    patch("serverless.analyze", return_value=result), \
                    patch("blue_line.review_cues", return_value=[cue]*13) as review:
                response = handle({"input":{"number":"22","video":video,"blue_line":flag=="0"}})
                data = response["analysis"]
                self.assertEqual(review.call_count, int(flag))
                self.assertEqual(data.get("review_cues"), [cue]*12 if flag=="1" else None)
                for point in data["points"]:
                    self.assertEqual(point["source"],"detector")
                    self.assertNotIn("reads",point)
                    self.assertNotIn("box",point)

    def test_compact_reel_decodes_all_frames(self):
        import base64
        import subprocess
        import tempfile
        from pathlib import Path
        import cv2
        from serverless import inline_reel

        with tempfile.TemporaryDirectory() as folder, patch('serverless.INLINE_REEL_BYTES', 65000):
            directory = Path(folder)
            source = directory/'source.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=960x540:r=10:d=2',
                            '-c:v','libx264','-crf','16',str(source)],check=True)
            raw = base64.b64decode(inline_reel(source,directory,20,10),validate=True)
            self.assertGreater((directory/'review.mp4').stat().st_size,65000)
            self.assertLessEqual(len(raw),65000)
            self.assertEqual(raw,(directory/'compact.mp4').read_bytes())
            cap = cv2.VideoCapture(str(directory/'compact.mp4'))
            try:
                self.assertEqual(cap.get(cv2.CAP_PROP_FPS),10)
                self.assertEqual(sum(cap.read()[0] for _ in range(21)),20)
            finally:
                cap.release()
