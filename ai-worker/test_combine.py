from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import cv2
import numpy as np

from combine import merge, source_key
from game import review_game


def point(frame, x=.25, track=1):
    return dict(frame=frame, x=x, y=.5, box=[x-.1,.3,x+.1,.7], track_id=track)


def run(points):
    return dict(video='g.avi',number='19',size=100,frames=8,fps=10,width=128,height=96,
                method='white_blue_v1',coordinate='box_center',stride=1,source_key='a'*64,
                reader='test',points=points,ocr_anchors=2,ambiguous_frames=0)


class Combine(TestCase):
    def test_support_and_conflict(self):
        a=run([point(i) for i in range(5)])
        b=run([point(2,.8),point(3),point(4),point(5)])
        r=merge([a,b])
        self.assertEqual(r['conflict_frames'],[2])
        self.assertEqual([p['frame'] for p in r['points']],[0,1,3,4,5])
        self.assertEqual([p['track_id'] for p in r['points']],[1,1,2,2,2])
        self.assertEqual(r['points'][2]['supporting_runs'],[0,1])
        self.assertEqual(len(r['review_groups']),1)
        self.assertEqual(r['review_groups'][0]['unobserved_frames'],1)
        self.assertEqual(r['review_groups'][0]['observed_s'],.5)
        self.assertEqual(len(merge([run([point(1)]),run([point(2)])])['windows']),2)

    def test_reject(self):
        for b in [dict(run([]),source_key='b'*64),dict(run([]),fps=50),
                  run([point(8)]),run([point(0),point(0)]),run([point(0,float('nan'))])]:
            with self.assertRaises(ValueError):
                merge([run([]),b])

    def test_resume(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/'g.avi'
            folder=Path(d)/'job'
            weights=Path(d)/'model'
            weights.write_bytes(b'test')
            v=cv2.VideoWriter(str(source),cv2.VideoWriter_fourcc(*'MJPG'),10,(128,96))
            for _ in range(8):
                v.write(np.zeros((96,128,3),np.uint8))
            v.release()
            def stub(video,number,weights,out,*args,**kwargs):
                out.write_text('{}')
                return dict(run([point(0)]),size=video.stat().st_size)
            with patch('game.run',side_effect=stub) as worker:
                first=review_game(source,folder,weights,stride=1)
                second=review_game(source,folder,weights,stride=1)
                self.assertEqual(first,second)
                self.assertEqual(first['source_key'],source_key(source))
                self.assertEqual(worker.call_count,1)
                weights.write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    review_game(source,folder,weights,stride=1)
