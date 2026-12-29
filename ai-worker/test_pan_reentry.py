import unittest
from unittest.mock import patch

import numpy as np

from pan_reentry import before_pan, recover


class PanTest(unittest.TestCase):
    def setUp(self):
        self.rows = [[] for _ in range(64)]
        self.tracks = [[] for _ in self.rows]
        self.pans = [[20,0]]*len(self.rows)
        self.matches = {0:0,1:0,55:0,56:0,57:0,58:0}
        self.reads = [0,1,55,58]
        self.images = {}
        texture = np.random.default_rng(12).integers(0,255,(90,54),dtype=np.uint8)
        for j in range(34,59):
            x = 30+20*(j-34)
            image = np.zeros((180,640),np.uint8)
            image[40:130,x:x+54] = texture
            self.images[j] = image
            if j<=45 or j>=55:
                self.rows[j] = [[[x,40,x+54,130],.4,.4,{'22':.97} if j>=55 else {}]]
                self.tracks[j] = [1 if j<=45 else 2]
        self.data = dict(rows=self.rows,tracklets=self.tracks,pans=self.pans,transforms=[],
                         width=640,height=180,fps=10,stride=1,frames=64)

    def run_flow(self):
        return recover(self.images,self.rows,self.tracks,self.pans,'22',55,0,10)

    def test_two_way_motion_only_returns_real_detections(self):
        self.assertEqual(self.run_flow(),dict.fromkeys(range(34,46),0))
        self.images[50][:] = 0
        self.assertFalse(self.run_flow())

    def test_ambiguity_number_and_camera_failure(self):
        self.rows[50] = [[[350,40,404,130],.3,.4,{'23':.9}]]
        self.assertFalse(self.run_flow())
        self.rows[50][0][3] = {}
        self.rows[50].append([[358,40,412,130],.5,.4,{}])
        self.assertFalse(self.run_flow())
        self.rows[50] = []
        self.pans[48] = None
        self.assertFalse(self.run_flow())

    def test_competing_target_outside_motion_path(self):
        self.rows[51] = [[[40,40,94,130],.4,.4,{'22':.99}]]
        self.assertFalse(self.run_flow())

    def test_detector_run_requires_consistent_anchors(self):
        with patch('pan_reentry.cv2.VideoCapture') as cap:
            source = cap.return_value
            source.set.return_value = True
            source.get.side_effect = range(43,57)
            source.read.side_effect = [(True,np.repeat(self.images[i][:,:,None],3,axis=2))
                                       for i in range(42,56)]
            self.assertEqual(before_pan(None,self.data,0,64,self.matches,self.reads,'22'),
                             dict.fromkeys(range(34,46),0))
            source.release.assert_called_once()

    def test_no_search_across_cut_or_without_local_reads(self):
        with patch('pan_reentry.cv2.VideoCapture') as cap:
            self.assertEqual(before_pan(None,self.data,0,50,{0:0,1:0},[0,1],'22'),{})
            self.assertEqual(before_pan(None,self.data,50,64,{5:0,8:0},[5,8],'22'),{})
            self.tracks[57] = [4]
            self.assertEqual(before_pan(None,self.data,0,64,self.matches,self.reads,'22'),{})
            cap.assert_not_called()
