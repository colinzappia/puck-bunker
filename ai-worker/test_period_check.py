import unittest

from broadcast import attach_number, support
from period_check import check


class PeriodTest(unittest.TestCase):
    def test_ottawa(self):
        result = check()
        self.assertGreaterEqual(result["matched"], 67)
        self.assertEqual(result["misplaced"], 0)
        self.assertEqual(result["forbidden_marks"], 0)

    def test_localization(self):
        player = [[0, 0, 100, 200], 0.5, 0.3, {}]
        other = [[10, 0, 110, 200], 0.5, 0.3, {}]
        for row, x in [([player], 28), ([player, other], 50)]:
            attach_number(row, "12", x, 55, 0.99)
            self.assertFalse(player[3] or other[3])
        attach_number([player], "12", 50, 55, 0.98)
        self.assertEqual(player[3], {"12": 0.98})

    def test_colour_change_after_gap(self):
        white = [[0, 0, 40, 100], 0.55, 0.3, {"12": 0.97}]
        darker = [[0, 0, 40, 100], 0.21, 0.58, {}]
        rows = [[white], [white], [], [darker], [darker]]
        matches, _ = support(rows, [[0, 0]] * 5, "12", 3)
        self.assertEqual(list(matches), [0, 1])
