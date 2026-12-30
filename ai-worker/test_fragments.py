import unittest
from unittest.mock import patch
import numpy as np
from broadcast import fragment_check, single_skater, support


class Fragments(unittest.TestCase):
    def test_two_scales_must_agree(self):
        frame = np.zeros((300,300,3),np.uint8)
        union = (125,126,175,175)
        def detect(crop):
            offset = len(crop)//2
            return [[offset-25,offset-24,offset+25,offset+30]]
        with patch('broadcast.uniform',return_value=(.45,.25)):
            self.assertTrue(single_skater(frame,detect,union))
            for rival in ([],[[52,50,95,100],[74,51,110,105]],[[50,50,100,105]]):
                with self.subTest(rival=rival):
                    self.assertFalse(single_skater(frame,lambda c: detect(c) if len(c)==150 else rival,union))
        with patch('broadcast.uniform',return_value=(.02,.8)):
            self.assertFalse(single_skater(frame,detect,union))

    def test_number_or_disjoint_boxes_veto(self):
        check = fragment_check(None,None,1)
        first = ([125,126,157,156],.5,.2,{})
        for other in [([148,133,175,175],.5,.2,{'12':.9}),
                      ([158,133,175,175],.5,.2,{}),
                      ([148,133,175,175],.03,.8,{})]:
            self.assertFalse(check(10,first,other))

    def test_reconnect_to_detection_without_marking_split(self):
        rows = [[([125,125,175,175],.5,.2,{'19':.96} if i<2 else {})] for i in range(9)]
        rows[6] = [([114,125,164,175],.5,.2,{}),([136,125,186,175],.5,.2,{})]
        for verified in (False,True):
            matches,_ = support(rows,[(0,0)]*9,'19',10,fragments=lambda *_: verified)
            self.assertNotIn(6,matches)
            self.assertEqual(7 in matches,verified)
