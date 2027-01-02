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


class ConflictTailTest(unittest.TestCase):
    def setUp(self):
        texture = np.random.default_rng(10).integers(0,255,(100,48),dtype=np.uint8)
        self.images = {}
        self.rows = []
        self.tracks = []
        for i,words in enumerate([{}, {'23':.99}, {}, {'23':.98,'63':.97}, {}, {}]):
            x = 60+3*i
            image = np.zeros((200,220),np.uint8)
            image[50:150,x:x+48] = texture
            self.images[i] = image
            self.rows.append([[[x,50,x+48,150],.2,.5,words]])
            self.tracks.append([5])

    def follow(self):
        from pan_reentry import follow_tail
        return follow_tail(self.images,self.rows,self.tracks,[[0,0]]*6,'22',0,5,100)

    def test_crossing_ends_run(self):
        self.assertEqual(list(self.follow()),[1,2,3,4,5])
        self.rows[4].append([[110,50,158,150],.4,.4,{}])
        self.assertEqual(list(self.follow()),[1,2,3])

    def test_consistent_other_number_blocks_recovery(self):
        self.rows[3][0][3] = {'23':.98}
        self.assertEqual(self.follow(),{})

    def test_track_change_or_failed_flow(self):
        self.tracks[2] = [6]
        self.assertEqual(self.follow(),{})
        self.tracks[2] = [5]
        self.images[2][:] = 0
        self.assertEqual(self.follow(),{})


class SourceRateTest(unittest.TestCase):
    def test_sample_positions_relative_to_cut(self):
        from pan_reentry import sample_images
        with patch('pan_reentry.cv2.VideoCapture') as cap:
            src = cap.return_value
            src.get.side_effect = [37,40,43]
            src.read.return_value = True,np.zeros((10,10,3),np.uint8)
            self.assertEqual(list(sample_images(None,10,2,4,3)),[2,3,4])
            src.set.assert_called_once_with(1,36)
            self.assertEqual(src.grab.call_count,4)
            src.release.assert_called_once()
            src.get.side_effect = [37,39]
            self.assertFalse(sample_images(None,10,2,4,3))
            src.get.side_effect = [37]
            src.grab.return_value = False
            self.assertFalse(sample_images(None,10,2,4,3))

    def test_dense_keeps_recovered_marker_provenance(self):
        from dense import refine
        from pathlib import Path
        video = Path(__file__)
        result = dict(method='broadcast_white_v2',video=video.name,size=video.stat().st_size,
                      width=960,height=540,frames=60,stride=3,fps=30,
                      points=[dict(frame=i*6,source=s,track_id=1)
                              for i,s in enumerate(('detector','bidirectional_gap','zoom_detector'))])
        with patch('dense.cv2.VideoCapture') as cap:
            cap.return_value.get.side_effect = [30,960,540]
            self.assertEqual(refine(video,result)['points'],result['points'])


class ShortBridgeTest(unittest.TestCase):
    def setUp(self):
        texture = np.random.default_rng(82).integers(0,255,(90,36),dtype=np.uint8)
        self.images = {}
        self.data = dict(rows=[],tracklets=[[1],[1],[2],[2],[2]],transforms=[],
                         fps=30,stride=3,frames=15,width=240,height=180,pans=[[6,0]]*5)
        for i in range(5):
            x=50+6*i
            self.images[i]=np.zeros((180,240),np.uint8)
            self.images[i][40:130,x:x+36]=texture
            self.data['rows'].append([[[x,40,x+36,130],.25,.35,{'19':.99} if i<2 else {}]])

    def recover(self):
        from pan_reentry import two_sample_gaps
        with patch('pan_reentry.sample_images',return_value=self.images):
            return two_sample_gaps(None,self.data,0,5,{0:0,1:0,4:0},[0,1],'19')

    def test_pan_recovery_needs_stable_isolated_track_and_later_reads(self):
        from pan_reentry import two_sample_gaps
        self.data['pans']=[[45,0]]*6
        self.data['tracklets']=[[1] for _ in range(6)]
        self.data['frames']=18
        self.data['rows'].append([[[80,40,116,130],.3,.3,{'19':.96}]])
        for i in (0,1):
            self.data['rows'][i][0][3]={}
        self.data['rows'][4][0][3]={'19':.97}
        def check():
            with patch('pan_reentry.sample_images',return_value=self.images):
                return two_sample_gaps(None,self.data,0,6,{0:0,1:0,4:0,5:0},[4,5],'19')
        self.assertEqual(check(),{2:0,3:0})
        self.data['rows'][5][0][3]={}
        self.assertEqual(check(),{})
        self.data['rows'][5][0][3]={'19':.96}
        self.data['tracklets'][3]=[9]
        self.assertEqual(check(),{})
        self.data['tracklets'][3]=[1]
        self.data['rows'][2].append([[122,40,158,130],.4,.4,{}])
        self.assertEqual(check(),{})
        self.data['rows'][2].pop()
        self.data['rows'][3][0][3]={'12':.8}
        self.assertEqual(check(),{})
        self.data['rows'][3][0][3]={}
        self.data['pans'][2]=[-45,0]
        self.assertEqual(check(),{})
        self.data['pans'][2]=[45,0]
        self.images[2][:]=0
        self.assertEqual(check(),{})

    def test_two_way_confirmation(self):
        self.assertEqual(self.recover(),{2:0,3:0})
        self.images[3][:]=0
        self.assertEqual(self.recover(),{})

    def test_crossing_competing_read_or_track_break(self):
        self.data['rows'][2].append([[85,40,120,130],.4,.3,{}])
        self.assertEqual(self.recover(),{})
        self.data['rows'][2].pop()
        self.data['rows'][3][0][3]={'12':.9}
        self.assertEqual(self.recover(),{})
        self.data['rows'][3][0][3]={}
        self.data['tracklets'][2]=[3]
        self.assertEqual(self.recover(),{})


class CropConfirmationTest(unittest.TestCase):
    def run_crop(self, other=None, colour=(.4,.3)):
        from broadcast import pan_crop
        frame=np.zeros((480,640,3),np.uint8)
        def detect(crop):
            side=len(crop)
            box=[side//2-20,side//2-50,side//2+20,side//2+50]
            if side==300 and other:
                return other(box)
            return [box]
        with patch('broadcast.uniform',return_value=colour):
            return pan_crop(frame,detect,np.array([320.,200.]),100)

    def test_needs_consistent_detections(self):
        self.assertEqual(self.run_crop()[0],[300,167,340,267])
        self.assertIsNone(self.run_crop(lambda b:[]))
        self.assertIsNone(self.run_crop(lambda b:[b,b]))
        self.assertIsNone(self.run_crop(lambda b:[np.array(b)+[13,0,13,0]]))
        self.assertIsNone(self.run_crop(colour=(-.1,.7)))


class EndingConflict(unittest.TestCase):
    def test_conflict_requires_two_reads_on_same_path(self):
        from broadcast import ending_conflict
        row = [[10,10,40,70],0,0,{'23':.93}]
        data = dict(rows=[[row],[row],[row]],tracklets=[[6],[6],[6]],
                    stride=1,width=100,height=100,cuts=[])
        result = dict(number='22',points=[dict(frame=0,source='bidirectional_gap',
                                               box=[.1,.1,.4,.7])])
        self.assertTrue(ending_conflict(data,result))
        for changes in [dict(cuts=[1]),dict(tracklets=[[6],[7],[6]]),
                        dict(stride=2),dict(width=200),dict(tracklets=None)]:
            self.assertFalse(ending_conflict(dict(data,**changes),result))
        data['rows'][2]=[[*row[:3],{'22':.92,'23':.94}]]
        self.assertFalse(ending_conflict(data,result))


class EdgeReturnTest(unittest.TestCase):
    def setUp(self):
        self.rows = [[[[max(0,right-60),30,right,130],.4,.3,{}]] for right in (30,50,70,90,110)]
        self.tracks = [[3] for _ in self.rows]

    def recover(self):
        from pan_reentry import edge_samples
        return edge_samples({2:0,3:0,4:0},self.rows,self.tracks,640,'22')

    def test_both_directions_and_partial_visibility(self):
        self.assertEqual(self.recover(),{0:0,1:0})
        for row in self.rows:
            x,y,u,v=row[0][0]
            row[0][0]=[640-u,y,640-x,v]
        self.assertEqual(self.recover(),{0:0,1:0})
        self.rows[0][0][0][0]=625
        self.assertEqual(self.recover(),{1:0})

    def test_conflicting_evidence_stops_extension(self):
        self.rows[1][0][3]={'23':.95}
        self.assertFalse(self.recover())
        self.rows[1][0][3]={}
        self.tracks[1]=[8]
        self.assertFalse(self.recover())
        self.tracks[1]=[3]
        self.rows[1][0][1]=.05
        self.assertFalse(self.recover())
        self.rows[1][0][1]=.4
        self.rows[1].append([[30,30,74,130],.4,.3,{}])
        self.assertFalse(self.recover())
        self.rows[1]=[]
        self.tracks[1]=[]
        self.assertFalse(self.recover())

    def test_no_extension_on_reversal_or_misalignment(self):
        self.rows[1][0][0][3]=112
        self.assertFalse(self.recover())
        self.rows[1][0][0][3]=130
        self.rows[4][0][0][2]=74
        self.assertFalse(self.recover())
