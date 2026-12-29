import unittest
import numpy as np

from pose_review import stable_legs


class PoseReview(unittest.TestCase):
    def setUp(self):
        self.a = np.zeros((17,3))
        self.a[11::2] = [[30,40,.9],[30,60,.9],[50,60,.9]]
        self.box = [0,0,80,100]

    def test_projected_angle(self):
        result = stable_legs(self.a,self.a,self.box)
        self.assertEqual(set(result),{'left'})
        self.assertEqual(result['left']['projected_angle_deg'],90)
        self.assertEqual(result['left']['crop_difference_deg'],0)

    def test_withhold_inconsistent_or_weak_joints(self):
        self.assertFalse(stable_legs(None,self.a,self.box))
        for joint,coords in [(11,[30,40,.5]),(13,[30,64,.9]),(15,[57,60,.9]),
                             (15,[31,60,.9]),(13,[np.nan,60,.9])]:
            b=self.a.copy()
            b[joint]=coords
            self.assertFalse(stable_legs(self.a,b,self.box))
        self.assertFalse(stable_legs(self.a,self.a,[0,0,45,100]))
