from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json

import cv2
import numpy as np
from reel import draw_candidate, render, studio_reel


class FullClip(TestCase):
    def test_motion_is_dashed(self):
        for source in ('detector','zoom_detector','bidirectional_gap','bidirectional_flow'):
            frame=np.zeros((160,160,3),np.uint8)
            label=draw_candidate(frame,[.25,.25,.75,.75],source)
            dashed=source.startswith('bidirectional')
            self.assertEqual(label=='ESTIMATE',dashed)
            self.assertTrue(frame[40,44].any())
            self.assertEqual(bool(frame[40,52].any()),not dashed)

    def test_full_preserves_unmarked_frames(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            video=root/'sample.mp4'
            writer=cv2.VideoWriter(str(video),cv2.VideoWriter_fourcc(*'mp4v'),10,(160,160))
            for i in range(40):
                writer.write(np.full((160,160,3),i,np.uint8))
            writer.release()
            result=dict(video=video.name,size=video.stat().st_size,width=160,height=160,
                        stride=1,fps=10,frames=40,method='broadcast_white_v2',number='19',
                        points=[dict(frame=3,box=[.25,.25,.75,.75],source='bidirectional_gap')])
            self.assertEqual(render(video,result,root/'short'),1)
            self.assertEqual(studio_reel(video,result,root/'full'),40)
            mapping=json.loads((root/'full'/'sources.json').read_text())['frames']
            self.assertEqual([m['source_frame'] for m in mapping if m['marked']],[3])
            self.assertTrue(mapping[3]['estimated'])

    def test_duration_boundary(self):
        from unittest.mock import patch
        with patch('reel.render') as render_mock:
            for count in (300,301):
                data=dict(frames=count,fps=10,method='broadcast_white_v2')
                studio_reel('video',data,'out')
                render_mock.assert_called_with('video',data,'out',context=True,full=count==300)

    def test_incomplete_inline_video_is_never_published(self):
        from unittest.mock import patch
        from serverless import inline_reel
        with TemporaryDirectory() as d:
            directory=Path(d)
            for filename in ('review.mp4','compact.mp4'):
                (directory/filename).write_bytes(b'fixture')
            with patch('serverless.subprocess.run'), patch('serverless.subprocess.check_output',return_value=b'219\n'):
                self.assertIsNone(inline_reel(directory/'source.mp4',directory,220,10))
