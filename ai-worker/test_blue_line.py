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

    def test_source_frame_timing_and_cuts(self):
        import tempfile
        from pathlib import Path
        from combine import source_key
        from blue_line import review_cues
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'line.mp4'
            video = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),30,(480,270))
            self.assertTrue(video.isOpened())
            frame = np.full((270,480,3),210,np.uint8)
            cv2.line(frame,(240,20),(240,230),(190,140,130),7)
            for _ in range(7):
                video.write(frame)
            video.release()
            result = dict(source_key=source_key(path),frames=7,fps=30,cut_frames=[],
                          detector_stride=3,points=[
                              dict(frame=i,track_id=5,x=x,box=[x-.03,.2,x+.03,.5],source='detector')
                              for i,x in [(0,.45),(3,.5),(6,.55)]])
            cues = review_cues(path,result)
            self.assertEqual([(c['start_frame'],c['end_frame']) for c in cues],[(0,6)])
            self.assertEqual(review_cues(path,dict(result,cut_frames=[4])),[])
            self.assertEqual(review_cues(path,dict(result,frames=901)),[])
            with self.assertRaises(ValueError):
                review_cues(path,dict(result,source_key='wrong'))
            result['points'][1]['source']='bidirectional_flow'
            self.assertEqual(review_cues(path,result),[])

    def test_transition_needs_opposite_angles_and_continuous_track(self):
        def run(slope=-.5,side=-1,interrupt=False):
            sequence=[(0,1,.5,180,12),(1,1,.5,205,-12)]
            sequence.extend((i,1,None,None,None) for i in range(2,20))
            sequence.extend([(20,1,slope,180,-12*side),(21,1,slope,205,12*side)])
            if interrupt:
                sequence[11]=None
            return list(crossings(sequence,10))[-1].get('previous_crossing_frame')
        self.assertEqual(run(),1)
        self.assertIsNone(run(slope=.5))
        self.assertIsNone(run(side=1))
        self.assertIsNone(run(interrupt=True))


class RedLight(unittest.TestCase):
    def test_mask(self):
        from blue_line import lamp_position
        frame = np.zeros((540,960,3),np.uint8)
        frame[30:38,200:214] = (102,106,235)
        self.assertIsNone(lamp_position(frame))
        frame[160:168,200:214] = (102,106,235)
        self.assertEqual(lamp_position(frame),(207,84))
        frame[160:168,200:214] = (128,119,192)
        self.assertEqual(lamp_position(frame),(207,84))
        frame[160:168,300:314] = (102,106,235)
        self.assertIsNone(lamp_position(frame))

    def test_onset(self):
        from blue_line import light_onset
        on = [(180+9*i,90) for i in range(5)]
        off = [None]*6
        self.assertEqual(light_onset(off+on,10),dict(kind='red_light',start_frame=6,end_frame=10))
        for trial in [on*4,off+on[:-1],off+on[:3]+[False]+on,off[1:]+[False]+on,
                      off+on[:-1]+[(500,80)],off+on[:2]+[None]+on]:
            self.assertIsNone(light_onset(trial,10))
