import unittest
import numpy as np
from maroon import uniform, confirmed, select, check_neighbor


def skater(x=10, reads=None, team=.5):
    return [[x,20,x+40,100],team,.3,reads or {}]


class Maroon(unittest.TestCase):
    def test_team(self):
        self.assertEqual(uniform(np.full((100,50,3),(30,10,70),np.uint8)),(1,0))
        for color in [(200,200,200),(20,20,20),(120,20,10)]:
            self.assertEqual(uniform(np.full((100,50,3),color,np.uint8))[0],0)

    def test_confirmation(self):
        a = [(10,20,.97)]
        self.assertTrue(confirmed(a, [(11,21,.89)],80))
        self.assertFalse(confirmed(a, [],80))
        self.assertFalse(confirmed(a, a+a,80))
        self.assertFalse(confirmed(a, [(20,20,.99)],80))
        crop = np.full((80,40,3),(30,10,70),np.uint8)
        anchors = {}
        check_neighbor(crop,[(0,[0,0,40,80],a,crop)],None,'9',anchors,0)
        self.assertFalse(anchors)

    def test_cut_and_disappearance(self):
        rows = [[skater()],[skater()],[skater()],[],[skater()]]
        self.assertEqual(select(rows,[[0,0]]*5,[1],{(2,0):True},'9'),{1:0,2:0})

    def test_two_digit_conflict(self):
        rows = [[skater(reads={'9':.99})],[skater(reads={'24':.98})],
                [skater(reads={'24':.96})]]
        self.assertFalse(select(rows,[[0,0]]*3,[],{(0,0):True},'9'))

    def test_ambiguity(self):
        rows = [[skater(),skater(200)]]*3
        self.assertFalse(select(rows,[[0,0]]*3,[],{(0,0):True,(2,1):True},'9'))

    def test_double_digits(self):
        from maroon import two_digit_anchors
        rows = [[skater(reads={'12':.96})] for _ in range(4)]
        pans = [[0,0]]*4
        self.assertEqual(len(two_digit_anchors(rows,pans,[],'12')),4)
        self.assertFalse(two_digit_anchors(rows,pans,[2],'12'))
        self.assertFalse(two_digit_anchors(rows,pans,[],'17'))
        rows[-1][0][1] = .3
        self.assertFalse(two_digit_anchors(rows,pans,[],'12'))

    def test_uniform_loss_breaks_identity_in_both_directions(self):
        from maroon import two_digit_anchors
        rows = [[skater(reads={'12':.98})] for _ in range(5)]
        rows[2]=[skater(team=.04)]
        rows[2][0][2]=.81
        pans = [[0,0]]*5
        # A white skater at the same location must not carry jersey evidence
        # across the crossing, even if the geometric association is reciprocal.
        self.assertFalse(two_digit_anchors(rows,pans,[],'12'))
        self.assertEqual(select(rows,pans,[],{(0,0):True},'12'),{0:0,1:0})
        self.assertEqual(select(rows,pans,[],{(4,0):True},'12'),{3:0,4:0})
        paths={}
        self.assertEqual(select(rows,pans,[],{(0,0):True,(3,0):True},'12',paths),
                         {0:0,1:0,3:0,4:0})
        self.assertNotEqual(paths[1],paths[3])
