import unittest
import numpy as np

from dense import interval
from jersey_reader import combine


class DenseTracking(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(12)
        patch = rng.integers(155,245,(120,80,3),dtype=np.uint8)
        patch[:,20:35] = (200,50,30)
        self.frames = []
        for i in range(6):
            image = np.full((180,240,3),230,np.uint8)
            image[30:150,40+i*3:120+i*3] = patch
            self.frames.append(image)
        self.first = dict(track_id=2,frame=0,box=[40/240,30/180,120/240,150/180])
        self.last = dict(track_id=2,frame=5,box=[55/240,30/180,135/240,150/180])

    def test_bidirectional(self):
        points = interval(self.frames,self.first,self.last,25)
        self.assertEqual([p['frame'] for p in points],[1,2,3,4])
        for i,p in enumerate(points,1):
            self.assertAlmostEqual(p['x']*240,80+i*3,delta=.5)
            self.assertEqual(p['reads'],{})
            self.assertEqual(p['endpoints'],[0,5])

    def test_rejections(self):
        for end in [dict(self.last,track_id=1),dict(self.last,frame=6),
                    dict(self.last,box=[.5,.1,.9,.9])]:
            self.assertEqual(interval(self.frames,self.first,end,25),[])
        self.assertEqual(interval(self.frames,self.first,self.last,10),[])
        self.frames[3][:] = (5,5,5)
        self.assertEqual(interval(self.frames,self.first,self.last,25),[])

    def test_crop_votes(self):
        self.assertEqual(combine([('19',.94),('19',.95),('190',1),('X9',1),('９',1)]),
                         {'19':.95})

    def test_repeated_frames_do_not_duplicate_jersey_evidence(self):
        first=dict(self.first,x=80/240,y=.5,source='detector',reads={'19':.99})
        last=dict(self.last,frame=3,source='detector')
        frames=[self.frames[0]]*3+[self.frames[-1]]
        result=interval(frames,first,last,30,broadcast=True)
        self.assertEqual([p['source'] for p in result],['repeated_frame']*2)
        self.assertTrue(all(not p['reads'] and p['box']==first['box'] for p in result))
        self.assertFalse(interval(frames,first,dict(last,track_id=4),30,broadcast=True))
        from dense import held_frames
        self.assertFalse(held_frames(frames,first,dict(last,source='bidirectional_gap'),30))
        self.assertFalse(held_frames(frames,first,last,10))
        changed=frames[0].copy()
        changed[40:100,50:80]=0
        frames[1]=changed
        self.assertFalse(held_frames(frames,first,last,30))
