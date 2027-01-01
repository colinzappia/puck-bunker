"""Offline tests for the optional white jersey continuity experiment."""
import unittest
import numpy as np
from broadcast import appearance, identity_guard, local_motion


def player(t, number=None, offset=0):
    x = 20+5*t+offset
    return [[x,20,x+40,120],.7,.12,{number:.99} if number else {}]


class ContinuityTest(unittest.TestCase):
    def test_confirmed_track_stops_on_rival_or_missing_link(self):
        from broadcast import later_team_support
        rows = [[player(i,'22' if i<2 else None)] for i in range(16)]
        for i in range(2):
            rows[i][0][1:3] = [.01,.74]
        tracks = [[1] for _ in rows]
        def frames():
            return list(later_team_support(rows,tracks,'22',10)[0])
        self.assertEqual(frames(),list(range(11)))
        rows[6][0][0][3] = 80
        self.assertEqual(frames(),[0,1,2,3,4,5,7,8,9,10])
        tracks[7] = [2]
        self.assertEqual(frames(),list(range(6)))
        tracks[7] = [1]
        rows[6].append(player(6,offset=20))
        self.assertEqual(frames(),list(range(6)))
        rows[5][0][3] = {'23':.95}
        self.assertEqual(frames(),list(range(5)))

    def test_dim_crop_needs_aligned_torso_and_positive_second_view(self):
        from unittest.mock import patch
        from broadcast import zoom_candidate
        frame = np.zeros((400,400,3),np.uint8)
        box = [170,150,230,250]
        def detect(crop):
            x = len(crop)//2
            return [[x-30,x-50,x+30,x+50]]
        def check(x,score):
            with patch('broadcast.uniform',side_effect=[(-.04,.7),(score,.6)]):
                return zoom_candidate(frame,detect,box,box,[[[x,150,x+20,210],.3,.4,{}]],'22')
        self.assertEqual(check(190,.06),(box,.06,.6))
        self.assertIsNone(check(190,.01))
        self.assertIsNone(check(221,.06))

    def test_late_colour_requires_an_isolated_new_track(self):
        from broadcast import later_team_support
        rows = [[player(i,'22' if i in (2,3) else None)] for i in range(9)]
        for i in (2,3,4):
            rows[i][0][1:3] = [.01,.74]
        tracks = [[0],[0]]+[[1] for _ in range(7)]
        def recover():
            return later_team_support(rows,tracks,'22',10)
        self.assertEqual(recover(),({i:0 for i in range(2,9)},[2,3]))
        for i,col,value in [(3,3,{}),(4,3,{'23':.94}),(4,1,-.2),
                            (6,1,.14),(5,2,.88),(5,0,[200,0,240,100])]:
            old = rows[i][0][col]
            rows[i][0][col] = value
            self.assertEqual(recover(),({},[]))
            rows[i][0][col] = old
        tracks[5] = [2]
        self.assertEqual(recover(),({},[]))
        tracks[5] = [1]
        rows[5].append(player(5,offset=30))
        self.assertEqual(recover(),({},[]))
        rows[5].pop()
        self.assertEqual(later_team_support(rows,[[1]]*9,'22',10),({},[]))

    def test_late_colour_respects_disabled_continuity_and_explicit_eligibility(self):
        from broadcast import support
        rows = [[player(i,'22' if i<2 else None)] for i in range(5)]
        for i in (0,1):
            rows[i][0][1:3] = [.01,.74]
        args = (rows,[[0,0]]*5,'22',10)
        self.assertEqual(support(*args),({},[]))
        self.assertEqual(support(*args,eligible=set(),transforms=[None]*5),({},[]))
        self.assertEqual(support(*args,transforms=[None]*5)[1],[0,1])

    def test_zoom_requires_two_consistent_detections_and_clear_path(self):
        from broadcast import zoom_candidate
        frame = np.full((400,400,3),200,np.uint8)
        box = [170,150,230,250]
        def check(row=(),offset=0):
            def detect(crop):
                x = len(crop)//2
                shift = offset if len(crop)>300 else 0
                return [[x-30+shift,x-50,x+30+shift,x+50]]
            return zoom_candidate(frame,detect,box,box,row,'22')
        self.assertEqual(check()[0],box)
        self.assertIsNone(check(offset=16))
        self.assertIsNone(check([[box,.5,.2,{'23':.98}]]))
        self.assertIsNone(check([[box,.5,.2,{}],[box,.1,.6,{}]]))
        self.assertIsNone(check([[box,-.2,.9,{}]]))
        frame.fill(0)
        self.assertIsNone(check())

    def test_zoom_cannot_cross_cut_or_recover_without_reads(self):
        from unittest.mock import patch
        from broadcast import zoom_gaps
        obs = dict(rows=self.rows,fps=10,stride=1)
        with patch('broadcast.cv2.VideoCapture') as capture:
            self.assertEqual(zoom_gaps(None,obs,{0:0,2:0},0,2,'22',None),{})
            self.assertEqual(zoom_gaps(None,obs,{0:0,2:0},0,3,'22',None),{})
            capture.assert_not_called()

    def test_shadow_needs_two_reads_and_white_before_and_after(self):
        from broadcast import shadow_read
        rows = [[player(i,'22' if i in (1,2) else None)] for i in range(4)]
        for i in (1,2):
            rows[i][0][1:3] = [-.01,.71]
        def accepted():
            return shadow_read(rows,[[1],[1],[1],[1]],1,0,'22',10)
        self.assertTrue(accepted())
        for i,col,value in [(0,1,.03),(3,1,.01),(2,3,{}),(2,2,.9),
                            (3,3,{'23':.91}),(1,1,-.12)]:
            old = rows[i][0][col]
            rows[i][0][col] = value
            self.assertFalse(accepted())
            rows[i][0][col] = old
        rows[1].append(player(1,offset=25))
        self.assertFalse(accepted())

    def test_dim_panels_are_opt_in_and_cannot_validate_normal_panels(self):
        from unittest.mock import patch
        from panel_reads import enhance
        from broadcast import confirm_panels
        rows = [[player(i)] for i in range(2)]
        rows[0][0][1] = .01
        frame = np.zeros((140,120,3),np.uint8)
        with patch('panel_reads.panel_reads',return_value={'22':.99}) as read:
            self.assertEqual(enhance(frame,rows[0],None),[{}])
            read.assert_not_called()
            panels = [enhance(frame,row,None,shadows=True) for row in rows]
        confirm_panels(rows,[[0,0]]*2,[],panels)
        self.assertEqual([row[0][3] for row in rows],[{},{}])

    def setUp(self):
        self.rows = [[player(i,'22' if i in (0,1,5,6) else None)] for i in range(7)]
        self.matches = {i:0 for i in (0,1,5,6)}
        self.features = [[[1.,0.,1.,0.]] for _ in self.rows]
        self.pans = [[5,0]]*7

    def recover(self, blocked=()):
        return identity_guard(self.matches, list(self.matches), self.rows, self.pans,
                              [None]*7, self.features, '22', 10, blocked)

    def test_losing_candidate_cannot_lend_jersey_read_to_winner(self):
        from broadcast import support
        rows = [[player(i,'22' if i<6 else None)] for i in range(10)]
        rows[7].append(player(7,'22',60))
        for options in ({}, dict(transforms=[None]*10, features=[[[1.,0.]]*len(row) for row in rows])):
            trace = {}
            matches, reads = support(rows,[[5,0]]*10,'22',10,trace=trace,**options)
            self.assertEqual(matches[7],0)
            self.assertIn(1,trace[7]['votes'])
            self.assertEqual(reads,list(range(6)))

    def test_vertical_merge_preserves_only_separate_observations(self):
        from broadcast import recover_before_merge
        rows = [[player(i,offset=20*i)] for i in range(9)]
        for i in (4,6):
            rows[i].append([[145,115,185,220],.5,.4,{}])
        rows[5][0][0][3] = 220
        known = {i:0 for i in (0,1,2,6,7,8)}
        features = [[[1.,0.]]*len(row) for row in rows]
        def run(blocked=()):
            return recover_before_merge(known,rows,features,'22',10,blocked)
        self.assertEqual(run(),known|{3:0,4:0})
        self.assertEqual(run({4}),known)
        rows[3].append(player(3,offset=70))
        self.assertEqual(run(),known)
        rows[3].pop()
        rows[4][0][3] = {'12':.97}
        self.assertEqual(run(),known)
        rows[4][0][3] = {}
        features[3][0] = [0.,1.]
        self.assertEqual(run(),known)
        features[3][0] = [1.,0.]
        rows[6].pop()
        self.assertEqual(run(),known)

    def test_two_sided_recovery(self):
        self.assertEqual(self.recover(), {i:0 for i in range(7)})
        self.assertEqual(len(self.matches), 4)
        self.assertEqual(self.recover([3]),self.matches)
        self.rows[5][0][3] = {}
        self.assertEqual(self.recover(), self.matches)

    def test_crossing_and_absence(self):
        self.rows[3].append(player(3,offset=20))
        self.assertEqual(self.recover(), self.matches)
        self.rows[3] = []
        self.assertEqual(self.recover(), self.matches)

    def test_wrong_team_or_number(self):
        self.rows[3] = [player(3,'12')]
        self.assertEqual(self.recover(), self.matches)
        self.rows[3][0][3] = {}
        self.rows[3][0][1] = .02
        self.assertEqual(self.recover(), self.matches)

    def test_appearance_and_missing_motion(self):
        self.features[2] = [[0.,1.,0.,1.]]
        self.assertEqual(self.recover(), self.matches)
        self.features[2] = self.features[0]
        self.pans[3] = None
        self.assertEqual(self.recover(), self.matches)

    def test_zoom_round_trip(self):
        m = [[1.1,0,5],[0,1.1,-2]]
        p = np.array([100.,50.])
        q = p+local_motion(m,p,1,None)
        np.testing.assert_allclose(q,[115.,53.])
        np.testing.assert_allclose(q+local_motion(m,q,-1,None),p)

    def test_different_pants(self):
        image = np.full((100,40,3),220,np.uint8)
        box = [0,0,40,100]
        before = appearance(image,box)
        image[45:70] = 20
        after = appearance(image,box)
        self.assertEqual(before[:10],after[:10])
        self.assertNotEqual(before[10:],after[10:])


class MergedRunTest(unittest.TestCase):
    def test_rival_path_across_short_overlap(self):
        from broadcast import suppress_merged_runs
        rows = [[player(i),player(i,offset=80)] for i in range(9)]
        for i in [0,1]:
            rows[i][1][1:3] = [-.08,.62]
        tracks = [[1,2],[1,2],[2,3],[2,4],[2,5],[2,6],[7,8],[7,8],[9,7]]
        path = {i:0 for i in (0,1,3,4,5,6,8)}
        def keep():
            return suppress_merged_runs(path,rows,10,tracks)
        self.assertEqual(keep(),{0:0,1:0,8:0})
        self.assertEqual(len(path),7)
        tracks[8]=[7,9]
        self.assertEqual(keep(),path)
        tracks[8]=[9,7]
        rows[0][1][1]=.3
        self.assertEqual(keep(),path)
        rows[0][1][1]=-.08
        rows[1][1][0]=[600,100,660,200]
        self.assertEqual(keep(),path)

    def test_crowded_burst_only(self):
        from broadcast import suppress_merged_runs
        matches = {0:0,2:0,3:0,5:0}
        rows = [[player(i)] for i in range(6)]
        for i in (2,3):
            rows[i][0][0] = [15,10,95,140]
        self.assertEqual(suppress_merged_runs(matches,rows,10),matches)
        for i in (1,4):
            rival = player(i,offset=30)
            rival[1:3] = [0,.65]
            rows[i].append(rival)
        self.assertEqual(suppress_merged_runs(matches,rows,10),{0:0,5:0})
        self.assertEqual(suppress_merged_runs(matches,rows,5),matches)
        rows[3] = [player(3)]
        self.assertEqual(suppress_merged_runs(matches,rows,10),matches)
        self.assertEqual(len(matches),4)


class ReentryTest(unittest.TestCase):
    def test_later_pair_cannot_backtrack_across_lost_association(self):
        from broadcast import support
        rows = [[player(0,'22' if i in (0,1,30,31) else None)] for i in range(33)]
        rows[2:12] = [[] for _ in range(10)]
        rows[26] = []
        tracks,anchors = support(rows,[[0,0]]*33,'22',10,transforms=[None]*33,
                                 features=[[[1.]] if row else [] for row in rows])
        self.assertEqual(anchors,[0,1,30,31])
        self.assertEqual(sorted(tracks),[0,1,27,28,29,30,31,32])

    def test_tilted_search_only_for_large_single_player_crops(self):
        from panel_reads import tilted_patches
        for shape in ((74,40),(90,120),(100,20)):
            self.assertFalse(tilted_patches(np.zeros(shape,np.uint8)))
        patches = tilted_patches(np.zeros((96,50),np.uint8))
        self.assertEqual(np.asarray(patches).shape,(12,48,56))


class ConflictingNumberTest(unittest.TestCase):
    def test_repeated_late_misread_cannot_start_second_identity(self):
        from broadcast import support
        rows = [[player(i,word)] for i,word in enumerate(
            ['22','22',None,None,'23','23','23','23'])]
        def resolve(number):
            return support(rows,[[0,0]]*8,number,10,transforms=[None]*8,
                           features=[[[1.]]]*8)
        self.assertEqual(resolve('23'),({},[]))
        self.assertEqual(resolve('22')[1],[0,1])

    def test_unrelated_track_single_read_and_tied_evidence(self):
        from broadcast import conflicting_tracks
        rows = [[player(i,word)] for i,word in enumerate(['22','22','23','23'])]
        self.assertEqual(conflicting_tracks(rows,[[1],[1],[2],[2]],'23',10),{1})
        self.assertFalse(conflicting_tracks(rows[1:],[[1]]*3,'23',10))
        for row in rows[:2]:
            row[0][3]['23'] = .99
        for number in ('22','23'):
            self.assertEqual(conflicting_tracks(rows,[[1]]*4,number,10),{1})


class IsolatedSampleTest(unittest.TestCase):
    def test_dim_sample_needs_separate_anchors_and_no_rival(self):
        from broadcast import restore_dim_samples
        rows = [[player(i,'22' if i in (0,3) else None)] for i in range(4)]
        rows[1][0][1:3] = [.01,.77]
        matches = {0:0,2:0,3:0}
        features = [[[.1,.2]] for _ in rows]
        tracks = [[1] for _ in rows]
        def check(anchors=(0,3),blocked=()):
            return restore_dim_samples(matches,anchors,rows,tracks,features,'22',10,blocked)
        self.assertEqual(check(),{0:0,1:0,2:0,3:0})
        self.assertEqual(check((0,)),matches)
        self.assertEqual(check(blocked={1}),matches)
        tracks[1] = [2]
        self.assertEqual(check(),matches)
        tracks[1] = [1]
        features[1] = [[1.,0.]]
        self.assertEqual(check(),matches)
        features[1] = features[0]
        rows[1].append(player(1,offset=30))
        self.assertEqual(check(),matches)

    def test_partial_torso_requires_two_full_detections(self):
        from broadcast import zoom_candidate
        frame = np.full((540,960,3),200,np.uint8)
        box = [440,220,500,320]
        sizes = []
        def detect(crop):
            side = len(crop)
            sizes.append(side)
            mid = side//2
            return [[mid-30,mid-50,mid+30,mid+50]]
        row = [[[450,220,485,276],.25,.5,{}]]
        self.assertEqual(zoom_candidate(frame,detect,box,box,row,'22')[0],box)
        self.assertEqual(sizes,[460,520])
        self.assertIsNone(zoom_candidate(frame,lambda crop: detect(crop) if len(crop)<500 else [],
                                         box,box,row,'22'))


class VerticalOverlap(unittest.TestCase):
    def test_lower_crop_consensus(self):
        from broadcast import lower_skater
        from unittest.mock import patch
        frame = np.zeros((540,960,3),np.uint8)
        def run(dx=0,duplicate=False):
            def detect(crop):
                x = len(crop)//2+(dx if len(crop)>120 else 0)
                return [[x-20,9,x+20,69]]*(2 if duplicate else 1)
            return lower_skater(frame,detect,np.array([350,180]),60,220)
        with patch('broadcast.uniform',return_value=(.31,.4)):
            self.assertEqual(run()[0],[330,160,370,220])
            self.assertIsNone(run(7))
            self.assertIsNone(run(duplicate=True))
        with patch('broadcast.uniform',return_value=(-.2,.6)):
            self.assertIsNone(run())

    def test_vertical_path_abstains(self):
        from broadcast import split_vertical
        from unittest.mock import patch
        a = [[260,160,300,220],.4,.3,{}]
        b = [[300,160,340,220],.4,.3,{}]
        merged = [[280,115,320,220],.3,.4,{}]
        data = dict(tracklets=[[7],[7],[7]],stride=1,frames=3,fps=10,rows=[[a],[merged],[b]])
        def run(x=301,**changes):
            with patch('pan_reentry.sample_images',return_value={0:1,1:2,2:3}), \
                 patch('pan_reentry.step',side_effect=[np.array([300,180]),np.array([x,180])]):
                return split_vertical(None,dict(data,**changes),1,0,0,'19')
        self.assertIsNotNone(run())
        self.assertIsNone(run(310))
        self.assertIsNone(run(tracklets=[[7],[7],[8]]))
        self.assertIsNone(run(rows=[[a],[merged,a],[b]]))
        self.assertIsNone(run(rows=[[a],[a],[b]]))
        merged[3]['13']=.9
        self.assertIsNone(run())

    def test_read_support_stops_at_gap_or_conflict(self):
        from broadcast import zoom_gaps
        from unittest.mock import patch
        rows = [[player(i,'19' if i in (0,1,6) else None)] for i in range(7)]
        obs = dict(rows=rows,fps=10,stride=1)
        def run(skip=()):
            matches = {i:0 for i in (0,1,2,4,5,6) if i not in skip}
            with patch('broadcast.cv2.VideoCapture') as cap, \
                 patch('broadcast.zoom_candidate',return_value=None), \
                 patch('broadcast.split_vertical',return_value=None) as split:
                cap.return_value.read.return_value = True,None
                cap.return_value.get.return_value = 4
                zoom_gaps(None,obs,matches,0,7,'19',None)
                return split.called
        self.assertTrue(run())
        self.assertFalse(run([6]))
        self.assertFalse(run([5]))
        rows[5][0][3]['13']=.91
        self.assertFalse(run())


if __name__ == '__main__':
    unittest.main()
