"""Offline tests for the optional white jersey continuity experiment."""
import unittest
import numpy as np
from broadcast import appearance, identity_guard, local_motion


def player(t, number=None, offset=0):
    x = 20+5*t+offset
    return [[x,20,x+40,120],.7,.12,{number:.99} if number else {}]


class ContinuityTest(unittest.TestCase):
    def setUp(self):
        self.rows = [[player(i,'22' if i in (0,1,5,6) else None)] for i in range(7)]
        self.matches = {i:0 for i in (0,1,5,6)}
        self.features = [[[1.,0.,1.,0.]] for _ in self.rows]
        self.pans = [[5,0]]*7

    def recover(self, blocked=()):
        return identity_guard(self.matches, list(self.matches), self.rows, self.pans,
                              [None]*7, self.features, '22', 10, blocked)

    def test_two_sided_recovery(self):
        self.assertEqual(self.recover(), {i:0 for i in range(7)})
        self.assertEqual(len(self.matches), 4)
        self.assertEqual(self.recover([3]),self.matches)
        self.rows[5][0][3] = {}
        self.assertEqual(self.recover(), self.matches)

    def test_crossing_and_absence(self):
        self.rows[3].append(player(3,offset=20))
        self.assertEqual(self.recover(), self.matches)
        self.rows[3] = []
        self.assertEqual(self.recover(), self.matches)

    def test_wrong_team_or_number(self):
        self.rows[3] = [player(3,'12')]
        self.assertEqual(self.recover(), self.matches)
        self.rows[3][0][3] = {}
        self.rows[3][0][1] = .02
        self.assertEqual(self.recover(), self.matches)

    def test_appearance_and_missing_motion(self):
        self.features[2] = [[0.,1.,0.,1.]]
        self.assertEqual(self.recover(), self.matches)
        self.features[2] = self.features[0]
        self.pans[3] = None
        self.assertEqual(self.recover(), self.matches)

    def test_zoom_round_trip(self):
        m = [[1.1,0,5],[0,1.1,-2]]
        p = np.array([100.,50.])
        q = p+local_motion(m,p,1,None)
        np.testing.assert_allclose(q,[115.,53.])
        np.testing.assert_allclose(q+local_motion(m,q,-1,None),p)

    def test_different_pants(self):
        image = np.full((100,40,3),220,np.uint8)
        box = [0,0,40,100]
        before = appearance(image,box)
        image[45:70] = 20
        after = appearance(image,box)
        self.assertEqual(before[:10],after[:10])
        self.assertNotEqual(before[10:],after[10:])


class MergedRunTest(unittest.TestCase):
    def test_crowded_burst_only(self):
        from broadcast import suppress_merged_runs
        matches = {0:0,2:0,3:0,5:0}
        rows = [[player(i)] for i in range(6)]
        for i in (2,3):
            rows[i][0][0] = [15,10,95,140]
        self.assertEqual(suppress_merged_runs(matches,rows,10),matches)
        for i in (1,4):
            rival = player(i,offset=30)
            rival[1:3] = [0,.65]
            rows[i].append(rival)
        self.assertEqual(suppress_merged_runs(matches,rows,10),{0:0,5:0})
        self.assertEqual(suppress_merged_runs(matches,rows,5),matches)
        rows[3] = [player(3)]
        self.assertEqual(suppress_merged_runs(matches,rows,10),matches)
        self.assertEqual(len(matches),4)


if __name__ == '__main__':
    unittest.main()
