import unittest

from broadcast import support
from inspect_gaps import gaps, reason


class GapTests(unittest.TestCase):
    def test_trace_preserves_decisions(self):
        rows = [[([20,20,55,95],.4,.2,{'19':.95})] for _ in range(6)]
        pans = [(0,0)]*6
        trace = {}
        expected = support(rows,pans,'19',10)
        self.assertEqual(expected,support(rows,pans,'19',10,trace=trace))
        self.assertEqual(trace[1]['consensus'],0)

    def test_cut_and_stride(self):
        item = dict(detections=1,team_candidates=[0],ambiguous_number=False,
                    consensus=0,guarded=0,selected=None)
        result = dict(points=[dict(frame=4)],frames=7,detector_stride=2,fps=20,cut_frames=[2])
        groups = gaps(result,{i:item for i in (0,2,6)})
        self.assertEqual([g[0]['frame'] for g in groups],[0,2,6])
        self.assertEqual(reason(item),'possible merged players')
        self.assertEqual(reason(dict(item,truncated=True)),'short box')

    def test_backward_stop_on_conflicting_number(self):
        rows = [[([20,20,55,95],.4,.2,{number:.98})] for number in ('12','19','19')]
        trace = {}
        matches,_ = support(rows,[(0,0)]*3,'19',10,trace=trace)
        self.assertNotIn(0,matches)
        self.assertEqual(trace[0]['path_stops'],{'conflicting jersey':2})
        self.assertEqual(reason(trace[0]),'conflicting jersey')
