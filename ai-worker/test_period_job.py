import base64
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from period_job import download, pack
from period_result import OTTAWA, decode, evaluate


class Period(unittest.TestCase):
    def setUp(self):
        self.meta = dict(source_key=OTTAWA, number='12', width=1280,height=720,
                         frames=56340,fps=30,size=849367349)
        self.mark = [10,1,[.25,.25,.5,.5]]

    def test_roundtrip(self):
        f,track,box=self.mark
        result=dict(self.meta,points=[dict(frame=f,track_id=track,box=box)])
        data=json.loads(gzip.decompress(base64.b64decode(pack(result))))
        self.assertEqual(decode(data),{10:[320,180,640,360]})

    def test_invalid_timeline(self):
        for marks in [[self.mark,self.mark], [[56340,*self.mark[1:]]],
                      [[-1,*self.mark[1:]]], [[10,1,[-1,0,1,1]]]]:
            with self.assertRaises(ValueError):
                decode(dict(self.meta,marks=marks))
        with self.assertRaises(ValueError):
            decode(dict(self.meta,source_key='other',marks=[]))

    def test_unknown_is_not_negative(self):
        box=[320,180,640,360]
        labels=dict(visible={'1':[400,200],'2':[900,20],'3':[400,180]},
                    excluded_boxes={'5':[[321,180,640,360]]})
        result=evaluate({10:box,20:box,40:box,41:box,50:box},labels)
        self.assertEqual(result['reviewed_frames'],{10:'matched',20:'outside',30:'withheld'})
        self.assertEqual(result['exclusion_overlap_frames'],[50])
        self.assertEqual(result['reference']['ungraded_marks'],2)
        self.assertEqual(result['outside_reference_grid'],1)

    @patch('period_job.subprocess.run')
    def test_source_guard(self,run):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'source.mp4'
            with self.assertRaises(ValueError):
                download(dict(drive_id='https://example.org',size=12),path)
            run.assert_not_called()
            def fake(*args,stdout):
                stdout.write(bytes(12))
                return type('Result',(),{'returncode':0})
            run.side_effect=fake
            with self.assertRaisesRegex(ValueError,'Source mismatch'):
                download(dict(drive_id='abcdefghijk',size=12,sha256='wrong'),path)

    def test_collect_without_resubmission(self):
        import httpx
        from collect_period import collect
        replies = iter([503,'IN_QUEUE','IN_PROGRESS','COMPLETED'])
        def respond(req):
            self.assertEqual(req.method,'GET')
            state=next(replies)
            if state==503:
                return httpx.Response(503)
            return httpx.Response(200,json=dict(id='benchmark-12',status=state,
                output=dict(payload=pack(dict(self.meta,points=[])))))
        with tempfile.TemporaryDirectory() as tmp, httpx.Client(transport=httpx.MockTransport(respond)) as client:
            args = ('endpoint12','benchmark-12',Path(tmp),client)
            path = collect(*args,pause=lambda _:None)
            self.assertEqual(collect(*args),path)
            self.assertEqual(decode(json.loads(gzip.decompress(path.read_bytes()))),{})

    def test_ottawa_veto_does_not_bridge_tracks_or_invent_marks(self):
        from uniform_review import filter_tracks
        white = [.7,.6,.1,.3,.1]
        dark = [.1,.2,.4,.4,.1]
        marks = [(i,1,None) for i in range(50) if i!=20]
        marks.extend((i,2,None) for i in range(50,70))
        marks.extend((i,3,None) for i in range(70,110))
        with patch('uniform_review.features',side_effect=lambda x:x):
            result=filter_tracks(marks,lambda f: white if f<70 else dark)
        self.assertEqual(result,set(range(50))-{20})
