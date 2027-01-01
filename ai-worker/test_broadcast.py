import unittest
from pathlib import Path
import tempfile
import numpy as np

from broadcast import dedup, resolve, support, uniform


def person(x, number=None, team=.5):
    return [[x,10,x+30,90],team,.25,({number:.95} if number else {})]


class Broadcast(unittest.TestCase):
    def test_resume_across_cut(self):
        from unittest.mock import patch
        import cv2
        from broadcast import scan
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)/'cache'
            src = Path(tmp)/'test.mp4'
            out = cv2.VideoWriter(str(src),cv2.VideoWriter_fourcc(*'mp4v'),5,(80,80))
            for i in range(304):
                out.write(np.full((80,80,3),0 if i<300 else 255,np.uint8))
            out.release()
            with patch('broadcast.Detector'), patch('broadcast.Numbers'), \
                 patch('broadcast.observe',return_value=[]) as detect, \
                 patch('broadcast.camera',return_value=[0,0]):
                original = scan(src,None,None,cache=cache)
                self.assertEqual(original['cuts'],[300])
                (cache/'00000300.json').write_text('{')
                detect.reset_mock()
                resumed = scan(src,None,None,cache=cache)
                self.assertEqual(detect.call_count,4)
                self.assertEqual(original,resumed)

    def track(self,rows):
        return support(rows,[[0,0]]*len(rows),'19',5)[0]

    def test_bidirectional(self):
        row = [[person(10+i, '19' if i in (2,3) else None)] for i in range(6)]
        self.assertEqual(list(self.track(row)),list(range(6)))
        row[2] = [person(12)]
        self.assertFalse(self.track(row))

    def test_conflict(self):
        row = [[person(10,'19')],[person(11,'19')],[person(12,'29')],[person(13)]]
        self.assertEqual(list(self.track(row)),[0,1])
        row[2] = [person(12,'19'),person(130,'19')]
        self.assertEqual(list(self.track(row)),[0,1])
        row[2] = [person(2),person(22)]
        self.assertEqual(list(self.track(row)),[0,1])

    def test_team_and_gap(self):
        row = [[person(10,'19')],[person(11,'19')],[person(12,team=.01)],[],[person(15)]]
        self.assertEqual(list(self.track(row)),[0,1,4])
        self.assertLess(uniform(np.full((80,40,3),(20,10,65),np.uint8))[0],0)
        self.assertEqual(len(dedup([person(0),person(2),person(50)])),2)

    def test_camera_cut(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'video.mp4'
            p.write_bytes(b'fixture')
            observations=dict(rows=[[person(10,'19')],[person(12,'19')],[person(14)]],
                              pans=[[0,0]]*3,cuts=[2],fps=5,stride=1,frames=3,width=160,height=100)
            self.assertEqual([p['frame'] for p in resolve(p,observations,'19')['points']],[0,1])

    def test_all_player_links(self):
        from broadcast import link_players
        rows = [[person(5),person(130)], [person(134),person(8)], [person(12)]]
        ids = link_players(rows,[[0,0]]*3)
        self.assertEqual(ids[0],list(reversed(ids[1])))
        self.assertEqual(ids[0][0],ids[2][0])
        ids = link_players([[person(10)], [person(2),person(18)]], [[0,0]]*2)
        self.assertNotIn(ids[0][0],ids[1])

    def test_panel_consensus(self):
        from broadcast import confirm_panels
        for cuts,expected in [([],True),([1],False)]:
            rows = [[person(10)],[person(11)]]
            confirm_panels(rows,[[0,0]]*2,cuts,[[{'42':.97}],[{'42':.88}]])
            self.assertEqual('42' in rows[0][0][3],expected)
        rows = [[person(10),person(140)] for _ in range(2)]
        confirm_panels(rows,[[0,0]]*2,[],[[{'42':.99},{}],[{}, {'42':.99}]])
        self.assertFalse(any(p[3] for row in rows for p in row))

    def test_weak_panel_cannot_borrow_another_skaters_number(self):
        from broadcast import confirm_panels
        for owner in (0,1):
            rows = [[person(10),person(140)] for _ in range(4)]
            for row in rows[:2]:
                row[owner][3]['42'] = .94
            panels = [[{},{}],[{},{}],[{'42':.89},{}],[{'42':.9},{}]]
            confirm_panels(rows,[[0,0]]*4,[],panels)
            self.assertEqual('42' in rows[3][0][3],owner==0)

    def test_reentry_needs_new_evidence(self):
        rows = [[person(10,'19')],[person(12,'19')]] + [[]]*7
        rows += [[person(145)],[person(144)]]
        self.assertEqual(list(self.track(rows)),[0,1])
        rows.extend([[person(143,'19')],[person(142,'19')]])
        self.assertEqual(list(self.track(rows)),[0,1,9,10,11,12])

    def test_dim_opponent_rejected(self):
        rows = [[person(10,'19',.05)] for _ in range(6)]
        self.assertFalse(self.track(rows))

    def test_location_agreement_separates_unscored(self):
        from point_check import compare
        ref = dict(samples=[dict(seconds=i/5,review=[.5,.5]) for i in range(3)])
        result = dict(number='7',fps=5,stride=1,frames=4,
                      points=[dict(frame=i,box=[0,0,r,r]) for i,r in [(0,1),(1,.2),(3,1)]])
        self.assertEqual(compare(result,ref),dict(reviewed=3,candidates=3,matches=1,
                         point_coverage=1/3,outside=[1],unscored=[3],missing=[2]))
