import unittest
from unittest.mock import patch
import numpy as np

from jersey_search import attach, bins, dark_on_light, regions, resolve, retries
from period_recovery import fuse, guard


def skater(word=None, x=10):
    return [[x, 0, x + 50, 100], 0.6, 0.2, {word: 0.99} if word else {}]


def group(words):
    return dict(
        rows=[[skater(w)] for w in words],
        pans=[[0, 0]] * len(words),
        cuts=[],
        start=0,
        step=5,
    )


class Recovery(unittest.TestCase):
    def test_opposing_number(self):
        jersey = np.full((50, 40, 3), 185, np.uint8)
        jersey[12:28, 12:27] = 40
        self.assertTrue(dark_on_light(jersey))
        self.assertFalse(dark_on_light(255 - jersey))
        self.assertFalse(dark_on_light(np.zeros_like(jersey)))

    def test_ambiguous_crop_and_other_number(self):
        row = [skater(), skater(x=11)]
        attach(row, [(35, 25, {"12": 0.99})], "12")
        self.assertEqual([p[-1] for p in row], [{}, {}])
        row = [skater()]
        attach(row, [(35, 25, {"12": 0.97}), (35, 25, {"17": 0.96})], "12")
        self.assertNotIn("12", row[0][-1])

    def test_two_versions_are_one_observation(self):
        hits = [[10, 35, 25, {"12": 0.98}], [10, 36, 25, {"12": 0.99}]]
        row = [skater()]
        attach(row, bins(hits)[10], "12")
        g = group([None] * 4)
        g["rows"][2] = row
        self.assertFalse(resolve([g], "12"))
        self.assertEqual(retries(hits, "12", {}), [10])
        self.assertEqual(list(regions(hits, "12", 31)), [[0, 10, 20, 30]])

    def test_cut_and_ambiguous_reentry(self):
        g = group(["12", "12", None, None])
        self.assertEqual(sorted(resolve([g], "12")), [0, 5, 10, 15])
        g["cuts"] = [1]
        self.assertFalse(resolve([g], "12"))
        g["cuts"] = []
        with patch("broadcast.link_players", return_value=[[1], [1], [2], [2]]):
            self.assertEqual(sorted(resolve([g], "12")), [0, 5])
        g["rows"][2] = [skater("17")]
        self.assertNotIn(15, resolve([g], "12"))

    def test_no_vote_overrides_conflict(self):
        a = {0: [10, 10, 40, 80]}
        b = {0: [90, 10, 140, 80]}
        self.assertEqual(fuse(a, b, a), {})
        self.assertEqual(fuse(a, a), a)

    def test_conflict_persists_across_recovery_stages(self):
        a = {0: [10, 10, 40, 80]}
        b = {0: [90, 10, 140, 80]}
        conflicts = set()
        recovered = fuse(a, b, conflicts=conflicts)
        self.assertEqual(fuse(a, recovered, conflicts=conflicts), {})

    def test_role_veto(self):
        points = {i: [1, 1, 30, 90] for i in range(0, 60, 10)}
        with patch("period_recovery.features", side_effect=lambda x: x):
            for profile in (
                [0.2, 0.3, 0.4, 0.3, 0.1],
                [0.8, 0.6, 0.1, 0.4, 0],
                [0.7, 0.3, 0.1, 0, 0.01],
            ):
                self.assertFalse(guard(points, lambda f: profile))
            self.assertEqual(
                guard(points, lambda f: [0.8, 0.5, 0.1, 0.4, 0.08]), points
            )

    def test_no_flow_bridge_across_camera_change(self):
        g = group(["12", "12", "12", "12"])
        g["cuts"] = [2]
        links = []
        self.assertEqual(sorted(resolve([g], "12", links)), [0, 5, 10, 15])
        self.assertEqual(links, [(0, 5), (10, 15)])

    def test_isolated_read_cannot_mark_an_entire_sequence(self):
        sequence = group([None, None, "12", None, None])
        self.assertFalse(resolve([sequence], "12"))
        self.assertFalse(resolve([group(["12", "17", "12"])], "12"))

    def test_conflicting_crops_never_enter_forward_chain(self):
        g = group(["12", "12", "17", "12", "12"])
        result = resolve([g], "12")
        self.assertNotIn(10, result)
