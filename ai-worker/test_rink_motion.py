from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import cv2
import numpy as np

from combine import source_key
from rink_motion import propose, proposals


class RinkMotionTest(TestCase):
    def setUp(self):
        rng = np.random.default_rng(43)
        src = rng.integers(0,255,(240,400),np.uint8)
        self.images = [cv2.warpAffine(src,np.float32([[1,0,3*i],[0,1,i]]),(400,240))
                       for i in range(5)]

    def view(self,i):
        return [([(x+3*i)/400,(y+i)/240],[x/10,y/10])
                for x in (60,200,340) for y in (50,190)]

    def test_pan(self):
        result = propose(self.images,self.view(0),self.view(4))
        self.assertEqual(set(result),{1,2,3})
        for i,s in result.items():
            self.assertFalse(s['verified'])
            xy = [(140+3*i)/400,(100+i)/240,1]
            x,y,z = np.asarray(s['image_to_ice'])@xy
            self.assertAlmostEqual(x/z,14,delta=.05)
            self.assertAlmostEqual(y/z,10,delta=.05)

    def test_failed_flow_and_inconsistent_endpoints(self):
        start,end = self.view(0),self.view(4)
        self.assertFalse(propose(self.images,start,end[:-1]))
        self.assertFalse(propose(self.images,start,self.view(6)))
        self.images[2].fill(0)
        self.assertFalse(propose(self.images,start,end))

    def test_clustered_landmarks_and_unverified_metric_exclusion(self):
        from ice import measurements
        def cluster(i):
            return [([(x+3*i)/400,(y+i)/240],[x/10,y/10])
                    for x in (150,170,190) for y in (100,120)]
        self.assertFalse(propose(self.images,cluster(0),cluster(4)))
        samples = propose(self.images,self.view(0),self.view(4))
        meta = dict(video='test',fps=10,number='19')
        result = dict(meta,stride=1,points=[dict(frame=i,track_id=1) for i in samples])
        calibration = dict(meta,units='m',samples={str(i):v for i,v in samples.items()})
        self.assertEqual(measurements(result,calibration),[])

    def test_video_binding_cut_and_review(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/'pan.avi'
            writer = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'MJPG'),10,(400,240))
            for frame in self.images:
                writer.write(cv2.cvtColor(frame,cv2.COLOR_GRAY2BGR))
            writer.release()
            result = dict(source_key=source_key(path),fps=10,frames=5)
            anchors = dict(source_key=result['source_key'],samples={
                str(i):dict(landmarks=self.view(i),verified=True) for i in (0,4)})
            self.assertEqual(len(proposals(path,result,anchors)['samples']),3)
            self.assertFalse(proposals(path,dict(result,cut_frames=[3]),anchors)['samples'])
            anchors['samples']['4']['verified'] = False
            self.assertFalse(proposals(path,result,anchors)['samples'])
            with self.assertRaises(ValueError):
                proposals(path,dict(result,source_key='wrong'),anchors)
