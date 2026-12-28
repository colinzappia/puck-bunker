import unittest

import cv2
import numpy as np

from blue_line import blue_line, crossings


class BlueLine(unittest.TestCase):
    def test_ice_and_ambiguity(self):
        frame = np.full((270,480,3),210,np.uint8)
        self.assertIsNone(blue_line(frame))
        cv2.line(frame,(130,20),(230,220),(190,140,130),7)
        a,c,_ = blue_line(frame)
        self.assertAlmostEqual(a,.5,delta=.08)
        self.assertAlmostEqual(c,187.5,delta=6)
        cv2.line(frame,(340,20),(440,220),(190,140,130),7)
        self.assertIsNone(blue_line(frame))
        frame[frame[:,:,0]==210]=0
        self.assertIsNone(blue_line(frame))

    def test_crossing_requires_continuity(self):
        first = (0,1,.5,180,12)
        last = (6,1,.5,190,-15)
        middle = (3,1,.5,185,2)
        self.assertEqual(len(list(crossings([first,middle,last],30))),1)
        for sequence in ([first,None,last],[first,(6,2,.5,190,-15)],
                         [first,(12,1,.5,190,-15)],[first,(6,1,.5,320,-15)],
                         [first,middle],[first,(6,1,-.5,190,-15)]):
            self.assertFalse(list(crossings(sequence,30)))

    def test_occluded_stripe_requires_same_player(self):
        first = (0,1,.5,180,12)
        last = (6,1,.5,245,-15)
        def cues(track):
            return list(crossings([first,(3,track,None,None,None),last],30))
        self.assertEqual(len(cues(1)),1)
        self.assertFalse(cues(2))
