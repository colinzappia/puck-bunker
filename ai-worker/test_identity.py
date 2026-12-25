from collections import defaultdict
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from evidence import review
from identity import Guard


class Identity(TestCase):
    def setUp(self):
        self.guard = Guard("19",5,1)
        self.tracks, self.votes = defaultdict(list), defaultdict(list)
        self.white = np.full((240,600,3),220,np.uint8)
        self.white[:,60:75] = (180,60,20)
        self.white[:,360:375] = (180,60,20)
        self.dark = self.white.copy()
        self.dark[:,40:140] = 25
        self.boxes = [(7,(40,10,140,210)),(8,(340,10,440,210))]

    def sample(self, i, value='19', frame=None, boxes=None):
        with patch('identity.recognize',return_value={value:.95} if value else {}):
            return self.guard.sample(self.white if frame is None else frame,i,
                self.boxes[:1] if boxes is None else boxes,None,self.tracks,self.votes)

    def accepted(self):
        return [p['frame'] for p in review(self.tracks,self.votes,5,1)[0]]

    def test_opponent_reuses_id(self):
        self.sample(0)
        self.sample(1)
        self.sample(2,frame=self.dark)
        self.sample(3,None)
        self.assertEqual(self.accepted(),[0,1])
        self.sample(4)
        self.sample(5)
        self.assertEqual(self.accepted(),[0,1,3,4,5])

    def test_conflict_jump_and_cut(self):
        self.sample(0)
        self.sample(1,'29')
        self.sample(2)
        self.sample(3,boxes=[(7,self.boxes[1][1])])
        cut = self.white.copy()
        cut[:, :300] = 0
        self.sample(4,frame=cut,boxes=[(7,self.boxes[1][1])])
        self.assertEqual(self.accepted(),[])

    def test_duplicate_breaks_support(self):
        self.sample(0)
        self.assertEqual(self.sample(1,boxes=self.boxes),1)
        self.sample(2)
        self.assertEqual(self.accepted(),[])

    def test_adjacent_id_reassignment_and_gap(self):
        self.sample(0)
        self.sample(1,boxes=[(11,self.boxes[0][1])])
        self.sample(2,boxes=[])
        self.sample(3,None)
        self.assertEqual(self.accepted(),[0,1])

    def test_unreadable_second_view(self):
        self.guard = Guard("19",10,1)
        for i,value in enumerate(["19","19",None,"19"]):
            self.sample(i,value)
        self.assertEqual(self.votes[1],[0,3])
        self.assertEqual(review(self.tracks,self.votes,10,1)[0][-1]['frame'],3)

class Ice(TestCase):
    def test_motion_and_missing_evidence(self):
        from ice import measurements
        common = dict(video='synthetic',fps=2,number='19')
        result = dict(common,stride=1,points=[dict(frame=i,track_id=1,box=[0,0,1,1])
                                             for i in range(5)])
        samples = {str(i):dict(contact=p,image_to_ice=[[10,0,0],[0,10,0],[0,0,1]],
                               puck_m=[i,0],opposing_carrier_m=[0,0],verified=True)
                   for i,p in enumerate([(0,0),(.1,0),(.1,.2),(.2,.2),(.4,.3)])}
        samples['3']['verified']=False
        data = dict(common,units='m',samples=samples)
        rows = measurements(result,data)
        self.assertEqual(rows[2]['speed_change_m_s2'],4)
        self.assertEqual(rows[2]['heading_change_deg'],90)
        self.assertEqual(rows[2]['puck_displacement_m'],1)
        self.assertNotIn('speed_m_s',rows[-1])
        samples['0']['image_to_ice'] = [[0]*3]*3
        with self.assertRaises(ValueError):
            measurements(result,data)
