import unittest
from reader_probe import compare


class ProbeTest(unittest.TestCase):
    def test_distinguishes_new_shared_and_competing(self):
        result = dict(number='19',video='test',fps=10,ocr_frames=[1,2,4],
                      points=[dict(frame=i,source='detector' if i<4 else 'bidirectional_gap') for i in range(5)])
        scores = {0:(19,.8),1:(19,.9),2:(13,.86),3:(19,.6)}
        out = compare(result,scores)
        self.assertEqual(out['additional_frames'],[0])
        self.assertEqual(out['shared_frames'],[1])
        self.assertEqual(out['prior_frames'],[1,2])
        self.assertEqual(out['competing_reads'],[dict(frame=2,number=13,score=.86,prior_read=True)])
        with self.assertRaises(ValueError):
            compare(result,{**scores,4:(19,.95)})
        with self.assertRaises(ValueError):
            compare(dict(result,number='0'),scores)
