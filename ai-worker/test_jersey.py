"""No network, footage or OCR weights required for these regression tests."""
from importlib.util import find_spec
from unittest import TestCase, skipUnless
from unittest.mock import patch
from pathlib import Path
import tempfile


@skipUnless(find_spec("cv2"),"Requires OpenCV")
class JerseyTests(TestCase):
    def test_motion_and_loss(self):
        import numpy as np
        from jersey import follow
        texture=np.random.default_rng(0).integers(0,255,(160,240),dtype=np.uint8)
        frames=[np.roll(texture,i*2,axis=1) for i in range(6)]
        path=follow(frames,(80,80,32),(90,80,32))
        self.assertEqual(len(path),6)
        for i,center in enumerate(path):
            self.assertAlmostEqual(center[0],80+2*i,delta=.5)
        self.assertIsNone(follow(frames,(80,80,32),(130,80,32)))
        frames[3]=np.zeros_like(texture)
        self.assertIsNone(follow(frames,(80,80,32),(90,80,32)))

    def test_refine_and_abstain(self):
        import cv2
        import numpy as np
        from jersey import scan
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"fixture.avi"
            writer=cv2.VideoWriter(str(f),cv2.VideoWriter_fourcc(*"MJPG"),25,(240,160))
            self.assertTrue(writer.isOpened())
            texture=np.random.default_rng(1).integers(0,255,(160,240,3),dtype=np.uint8)
            for i in range(11):
                texture[:20,:20]=i*20
                writer.write(texture)
            writer.release()
            # Known timestamps make the sampling and gap handling deterministic.
            def proposals(frame):
                n=round(float(frame[8,8,0])/20)
                if n in [0,4,5,6,10]: yield (100,80,32),True
                if n==5: yield (50,80,32),True
            with patch('jersey.proposals',proposals):
                result=scan(f,SimpleNamespace(reads_19=bool),5)
            self.assertEqual([p['frame'] for p in result['points']],[0,1,2,3,4,6,7,8,9,10])
            self.assertEqual(result['ambiguous_frames'],1)
            self.assertEqual(len(result['windows']),2)
            self.assertEqual(result['points'][2]['evidence'],'flow')
            self.assertEqual(result['points'][0]['evidence'],'ocr')

    def test_magnification_coordinates(self):
        import numpy as np
        from jersey import small_proposals
        frame=np.full((300,400,3),255,np.uint8)
        frame[100:170,160:210] = (210,60,10)
        def propose(image):
            h,w=image.shape[:2]
            yield (w//2,h//2,20),None
        with patch('jersey.proposals',propose):
            proposals=list(small_proposals(frame))
        self.assertEqual(len(proposals),1)
        (x,y,size),_=proposals[0]
        self.assertAlmostEqual(x,185,delta=1)
        self.assertAlmostEqual(y,135,delta=1)
        self.assertEqual(size,10)
