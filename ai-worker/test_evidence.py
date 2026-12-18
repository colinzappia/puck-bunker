from evidence import review, report
from unittest import TestCase

class Evidence(TestCase):
    def test_isolated(self):
        self.assertEqual(review({1:[dict(frame=0)]},{1:[0,0,99]},30,3),([],[],0))

    def test_overlap_and_gaps(self):
        tracks={1:[dict(frame=i) for i in (0,3,6,9,15)],2:[dict(frame=i) for i in (3,6)]}
        points,windows,n=review(tracks,{1:[0,15],2:[3,6]},30,3)
        self.assertEqual(n,2)
        self.assertEqual([p['frame'] for p in points],[0,9,15])
        self.assertEqual(len(windows),3)

    def test_report(self):
        result=dict(number='9',warning='Unverified',coverage_of_sampled_frames=0,
                    ambiguous_frames=0,windows=[])
        for d in ['2008-09-16','2009-09-15']:
            self.assertIn('Unresolved',report(result,d))
        for d in ['2008-09-15','2009-09-16','2009-02-29','']:
            with self.assertRaises(ValueError):
                report(result,d)
