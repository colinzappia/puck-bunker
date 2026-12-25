import unittest
from adaptive import isolated_proposals, recover
from candidate_reel import windows
from ottawa_review import evaluate


class Regression(unittest.TestCase):
    def test_development(self):
        points, m = evaluate()
        self.assertGreaterEqual(m["matched"], 78)
        self.assertEqual(m["forbidden_marks"] + m["misplaced"], 0)
        self.assertEqual(len(windows(points, 56340)), 6)

    def test_schedule(self):
        self.assertEqual(
            isolated_proposals(
                [(100, 0.96), (150, 0.99), (300, 0.99), (500, 0.96), (800, 0.8)], [350]
            ),
            [500],
        )

    def test_cut_and_context(self):
        clips = windows([5, 10, 15, 20], 35, [12])
        self.assertEqual(
            [(c["start"], c["end"], c["reel_start"]) for c in clips],
            [(0, 12, 0), (12, 35, 12)],
        )

    def test_pair(self):
        group = dict(
            start=0,
            cuts=[],
            number="12",
            pans=[[0, 0], [0, 0]],
            rows=[[[[10, 20, 50, 110], 0.55, 0.25, {"12": s}]] for s in [0.76, 0.95]],
        )
        self.assertEqual(sorted(recover(group)), [0, 5])
        group["cuts"] = [1]
        self.assertFalse(recover(group))
        group["cuts"] = []
        group["rows"][0][0][3]["22"] = 0.98
        self.assertFalse(recover(group))
