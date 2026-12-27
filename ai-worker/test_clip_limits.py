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
