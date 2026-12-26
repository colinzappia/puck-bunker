import unittest
from unittest.mock import patch
import numpy as np
from black_gold import seeds, consensus, review_groups, clock_state, analyze


class BlackGold(unittest.TestCase):
    def test_same_frame_is_one_vote(self):
        hit = ((6, 210, 104, 15, 16), [("12", 0.94), ("12", 0.99)])
        anchors, _, _ = seeds([hit, hit], "12")
        self.assertEqual(len(anchors), 1)
        self.assertEqual(consensus({6: anchors}), {})

    def test_conflicting_locations_and_teammates(self):
        rows = [((0, x, 120, 15, 16), [("12", 0.96)]) for x in (20, 280)]
        anchors, blocked, _ = seeds(rows, "12")
        self.assertEqual(blocked, {0})
        self.assertFalse(anchors)
        self.assertFalse(seeds([rows[0], (rows[0][0], [("17", 0.95)])], "12")[0])
        self.assertFalse(consensus({5: {0: (20, 120, 16), 6: (280, 120, 16)}}))

    def test_consensus_on_an_unread_frame(self):
        paths = {0: (20, 120, 16), 12: (21, 122, 14)}
        self.assertEqual(consensus({4: paths})[4], paths[0])

    def test_clock_and_groups(self):
        fixed = np.zeros((20, 50), dtype=bool)
        self.assertEqual(clock_state([fixed] * 10), "clock_stopped")
        self.assertEqual(clock_state([fixed, None] * 8), "unknown")
        self.assertEqual(
            clock_state([fixed] * 4 + [~fixed] * 5 + [fixed] * 5), "clock_running"
        )
        windows = [
            dict(start_frame=i, end_frame=i + 5, samples=6) for i in (10, 30, 60, 200)
        ]
        groups = review_groups(windows, {}, [45])
        self.assertEqual(len(groups), 3)
        self.assertEqual(groups[0]["marked_frames"], 12)

    def test_wrong_video_and_unsupported_numbers(self):
        with patch("black_gold.source_key", return_value="A"):
            with self.assertRaises(ValueError):
                analyze(None, None, "12", scan_data={"source_key": "B"})
            for n in ["1", "012", "AB", "１２"]:
                with self.assertRaises(ValueError):
                    analyze(None, None, n)

    def test_private_gate(self):
        from service import check_colour, HTTPException

        with patch.dict("os.environ", PB_BLACK_GOLD="0"):
            with self.assertRaises(HTTPException):
                check_colour("black", "12")
        with patch.dict("os.environ", PB_BLACK_GOLD="1", PB_OCR="fixture"):
            check_colour("black", "12")
            with self.assertRaises(HTTPException):
                check_colour("black", "9")

    def test_timer_requires_bordered_graphic(self):
        from black_gold import clock_mask

        gray = np.full((720, 1280), 32, np.uint8)
        gray[50:69, 375:435:3] = 220
        self.assertIsNone(clock_mask(gray))
        gray[44, 365:447] = 200
        gray[44:83, 446] = 245
        self.assertIsNotNone(clock_mask(gray))

    def test_target_changes_without_reusing_another_number(self):
        rows = [
            ((6, 150, 200, 16, 18), [("43", 0.93)]),
            ((6, 300, 200, 20, 19), [("12", 0.98)]),
        ]
        self.assertEqual(seeds(rows, "12")[0][6][0], 300)
        self.assertEqual(seeds(rows, "43")[0][6][0], 150)
