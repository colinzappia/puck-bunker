import unittest
from pathlib import Path
import tempfile
import numpy as np

from broadcast import dedup, resolve, support, uniform


def person(x, number=None, team=.5):
    return [[x,10,x+30,90],team,.25,({number:.95} if number else {})]


class Broadcast(unittest.TestCase):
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
