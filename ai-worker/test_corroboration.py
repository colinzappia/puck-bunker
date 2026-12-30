import unittest
from unittest.mock import Mock,patch
import numpy as np
from broadcast import corroborate_reads, reread_jersey


class ReadTests(unittest.TestCase):
    def test_conflicting_variant_vetoes(self):
        crop = np.zeros((70,35,3),np.uint8)
        for a,b,expected in [({'19':.99},{'18':.82},None),({'19':.85},{},None),
                             ({'19':.8},{'19':.81},.81),({},{'19':.94},.94)]:
            self.assertEqual(reread_jersey(crop,Mock(side_effect=[a,b]),'19'),expected)

    @patch('broadcast.cv2.VideoCapture')
    def test_separate_frames_same_local_track(self,video):
        cap = video.return_value
        cap.read.return_value = True,np.zeros((70,35,3),np.uint8)
        cap.get.return_value = 0
        for split,other,miss,expected in [(False,False,False,[0,3,5,6]),
                                          (True,False,False,[5,6]),
                                          (False,True,False,[5,6]),
                                          (False,False,True,[5,6])]:
            scores = [.75,0,0,.76,0,.98,.98]
            points = [dict(frame=i,track_id=1,source='detector',reads={'19':s}) for i,s in enumerate(scores)]
            rows = [[[ [0,0,35,70],.3,.4,p['reads'] ]] for p in points]
            if other:
                rows[0].append(rows[0][0])
            obs = dict(rows=rows,stride=1,tracklets=[[int(split and i>=3)] for i in range(7)])
            result = dict(points=points,fps=10,frames=7,number='19',ocr_frames=[5,6])
            cap.get.side_effect = [1,3 if miss else 4]
            corroborate_reads('test',result,obs,lambda:lambda crop:{'19':.96})
            self.assertEqual(result['ocr_frames'],expected)
            self.assertEqual([p['frame'] for p in points if p.get('read_method')],expected[:-2])
            self.assertEqual(rows[0][0][3]['19'],.75)
