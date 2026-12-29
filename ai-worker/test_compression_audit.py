import unittest

from compression_audit import compare


class Comparison(unittest.TestCase):
    def setUp(self):
        self.source = dict(fps=10,frames=5,stride=1,number='19',method='broadcast_white_v2',
                           size=123,source_key='test',width=960,height=540,ocr_frames=[1,2],
                           points=[self.point(i) for i in (0,1,2,4)])

    def point(self,i,x=.4):
        return dict(frame=i,x=x,y=.5,box=[x-.05,.4,x+.05,.6])

    def test_change_without_change_in_count(self):
        other = dict(self.source,points=[self.point(0,.7),self.point(2),self.point(3),self.point(4)])
        audit = compare(self.source,other)
        self.assertEqual(audit['source']['markers'],audit['copy']['markers'])
        self.assertEqual(audit['source']['marked_ranges'],[[0,2],[4,4]])
        self.assertEqual(audit['shifted'],[[0,0]])
        self.assertEqual(audit['lost'],[[1,1]])
        self.assertEqual(audit['added'],[[3,3]])
        self.assertEqual(audit['copy']['reads'],[2])

    def test_full_rate_with_motion(self):
        for fps in (29.97,30,60):
            stride=round(fps/10)
            source=dict(self.source,fps=fps,detector_stride=stride,frames=10,
                        points=[self.point(0),dict(self.point(1),source='bidirectional_flow'),
                                dict(self.point(stride),source='bidirectional_gap')])
            report=compare(source,source)
            self.assertEqual(report['source']['motion_estimates'],2)
            self.assertEqual(report['source']['marked_sample_frames'],2)
            with self.assertRaises(ValueError):
                compare(source,dict(source,detector_stride=stride+1))

    def test_mismatch(self):
        for fields in (dict(fps=5),dict(number='12'),dict(colour='black'),
                       dict(points=[self.point(0)]*2),dict(points=[self.point(5)])):
            with self.assertRaises(ValueError):
                compare(self.source,dict(self.source,**fields))

    def test_rejects_unrelated_media_of_equal_duration(self):
        import tempfile
        from pathlib import Path
        import cv2
        import numpy as np
        from compression_audit import check_images
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/f'{value}.mp4' for value in (50,200)]
            for path,value in zip(paths,(50,200)):
                out = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),10,(96,54))
                self.assertTrue(out.isOpened())
                for _ in range(5):
                    out.write(np.full((54,96,3),value,np.uint8))
                out.release()
            self.assertEqual(check_images(paths[0],paths[0],5),0)
            with self.assertRaisesRegex(ValueError,'frame rate'):
                check_images(paths[0],paths[0],5,30)
            with self.assertRaisesRegex(ValueError,'alignment'):
                check_images(*paths,5)
            for count in (4,6):
                with self.assertRaises(ValueError):
                    check_images(paths[0],paths[0],count)
