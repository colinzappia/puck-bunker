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

    def test_bursts_never_double_count_or_escape_video(self):
        from black_gold import burst_frames
        def row(f, score):
            return ((f, 100, 100, 15, 16), [("12", score)])
        data = dict(frames=14, observations=[row(0, .51), row(6, .52)])
        self.assertEqual(burst_frames(data, "12"), [i for i in range(14) if i % 6])
        self.assertEqual(burst_frames(data, "43"), [])
        self.assertFalse(seeds(data["observations"], "12")[0])
        data["observations"] = [row(0, .91), row(6, .92)]
        self.assertEqual(burst_frames(data, "12"), [])

    def test_possible_shift_requires_continuous_clock_and_camera(self):
        fixed = np.zeros((20, 50), dtype=bool)
        clock = {i: fixed if i % 60 < 30 else ~fixed for i in range(0, 361, 6)}
        windows = [dict(start_frame=i, end_frame=i+90, samples=91) for i in (0, 240)]
        def ids(cuts=()):
            groups = review_groups(windows, clock, cuts)
            self.assertEqual(sum(g["marked_frames"] for g in groups), 182)
            return [g["possible_shift"] for g in groups]
        self.assertEqual(ids(), [1, 1])
        self.assertEqual(ids([180]), [1, 2])
        del clock[180]
        self.assertEqual(ids(), [1, 2])
        for i in range(126, 204, 6):
            clock[i] = fixed
        self.assertEqual(ids(), [1, 2])

    def test_black_benchmark_requires_independent_matching_labels(self):
        from benchmark import summarize
        from verify import prediction_digest
        result = dict(method="black_gold_v1", source_key="fixture", colour="black",
                      video="a.mp4", number="12", fps=30, frames=2, stride=1,
                      points=[dict(frame=0, x=.5, y=.5)])
        labels = dict(video="a.mp4", number="12", colour="black", source_key="fixture",
                      fps=30, frames=2, reviewer="test", manual=True,
                      targets={"0": [.4,.4,.6,.6], "1": [.4,.4,.6,.6]},
                      identities={"0": "target"}, prediction_sha256=prediction_digest(result))
        self.assertEqual(summarize([(result, labels)], black_number="12")["coverage"], .5)
        for change in (dict(source_key="other"), dict(colour="white"), dict(manual=False)):
            with self.assertRaises(ValueError):
                summarize([(result, dict(labels, **change))], black_number="12")

    def test_short_gap_with_missing_clock_breaks_shift(self):
        fixed = np.zeros((20, 50), dtype=bool)
        clock = {i: fixed if i % 60 < 30 else ~fixed for i in range(0, 241, 6)}
        windows = [dict(start_frame=i, end_frame=i+90, samples=91) for i in (0, 120)]
        self.assertEqual(len(review_groups(windows, clock, [])), 1)
        del clock[108]
        groups = review_groups(windows, clock, [])
        self.assertEqual([g["possible_shift"] for g in groups], [1, 2])

    def test_recovery_requires_two_agreeing_paths_and_team_evidence(self):
        from black_gold import bridge_path
        gray = {i: np.zeros((80, 80), np.uint8) for i in range(4)}
        masks = {i: np.full_like(im, 255) for i, im in gray.items()}
        p = (40, 40, 14)
        other = (60, 60, 14)
        with patch("black_gold.follow", side_effect=lambda a, b, *pos: pos):
            def run(end=p, conflicts=None, votes=None):
                return bridge_path(gray, masks, p, end, conflicts or {}, votes or {})
            self.assertEqual(run(), {1: p, 2: p})
            self.assertFalse(run(other))
            self.assertFalse(run(conflicts={2: [p]}))
            self.assertFalse(run(votes={1: {4: other}}))
            self.assertFalse(run(votes={1: {4: p, 5: other}}))
            masks[2].fill(0)
            self.assertFalse(run())

    def test_recovery_never_crosses_cut_ambiguity_or_long_gap(self):
        from black_gold import recover_gaps
        positions = {i: (40, 40, 14) for i in (1, 12, 20, 96)}
        self.assertEqual(recover_gaps(None, positions, {12}, {15}, {}, {}), {})

    def test_samples_distinguish_unresolved_from_absence(self):
        from sample_check import compare
        meta = dict(source_key="a", frames=6, number="12", colour="black", fps=30)
        result = dict(meta, points=[dict(frame=i, x=.4, y=.4) for i in (0, 1, 2, 3, 5)])
        ref = dict(meta, samples={"0": [0, 0, .5, .5], "1": [.6, .6, 1, 1],
                                  "2": None, "3": "unresolved", "4": [0, 0, 1, 1]})
        groups = compare(result, ref)["samples"]
        self.assertEqual(groups, dict(inside=[0], outside=[1], marked_absence=[2],
                                      unresolved=[3], missed=[4], correct_absence=[]))
        with self.assertRaises(ValueError):
            compare(result, dict(ref, colour="white"))
