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
                        for i,kind in enumerate(("bidirectional_gap","bidirectional_flow","zoom_detector","private"))])
        video = base64.b64encode(b"0000ftypisom").decode()
        for flag in (None, "0", "1"):
            with self.subTest(flag=flag), patch.dict(os.environ, PB_YOLOX="model", PB_OCR="ocr"), \
                    patch("serverless.check_clip"), patch("serverless.analyze", return_value=result) as analyze:
                if flag is None:
                    os.environ.pop("PB_CONTINUITY", None)
                else:
                    os.environ["PB_CONTINUITY"] = flag
                output = handle({"input": {"number": "22", "video": video, "continuity": flag != "1"}})
                self.assertEqual([p.get("source") for p in output["analysis"]["points"]],
                                 ["bidirectional_gap","bidirectional_flow","zoom_detector",None])
                self.assertIs(analyze.call_args.kwargs["continuity"], flag == "1")
