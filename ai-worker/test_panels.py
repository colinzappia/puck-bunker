"""Decode a real generated clip and run OCR without any player data."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest import TestCase, skipUnless
from importlib.util import find_spec


@skipUnless(shutil.which("tesseract") and find_spec("cv2"), "CPU OCR dependencies unavailable")
class PanelIntegration(TestCase):
    def test_clip(self):
        import cv2
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            clip = root / "test.avi"
            writer = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"MJPG"), 15, (640,360))
            self.assertTrue(writer.isOpened())
            for i, jersey in enumerate(["19","19","19",None,"19","19","both","22","19"]):
                frame=np.full((360,640,3),40,dtype=np.uint8)
                if jersey:
                    for x in ([30,350] if jersey=="both" else [30+i*5]):
                        value = "19" if jersey=="both" else jersey
                        cv2.rectangle(frame,(x,80),(x+160,200),(240,240,240),-1)
                        cv2.putText(frame,value,(x+24,172),cv2.FONT_HERSHEY_SIMPLEX,
                                    2.8,(10,10,10),6,cv2.LINE_AA)
                writer.write(frame)
            writer.release()
            cmd=[sys.executable,str(Path(__file__).with_name("track.py")),str(clip),
                 "--panels","--number","19","--output-dir",str(root),"--stride","1","--report"]
            denied=subprocess.run(cmd,env={**os.environ,"PB_BIRTHDATE":"2008-09-15"},capture_output=True)
            self.assertNotEqual(denied.returncode,0)
            self.assertFalse((root/"001.json").exists())
            subprocess.run(cmd,check=True,env={**os.environ,"PB_BIRTHDATE":"2008-09-16"})
            result=json.loads((root/"001.json").read_text())
            self.assertEqual([p['frame'] for p in result['points']],[0,1,2,4,5])
            self.assertEqual(result["ambiguous_frames"],1)
            self.assertEqual(len(result["windows"]),2)
            self.assertAlmostEqual(result["points"][0]["x"],110/640,delta=.005)
            self.assertIn("0.267–0.333",(root/"001.txt").read_text())
            self.assertNotIn("2008-09-16",str(result))
            cues=(root/"001.vtt").read_text()
            self.assertEqual(cues.count("-->"),2)
            self.assertIn("00:00:00.267 --> 00:00:00.400",cues)
            self.assertEqual(result["frames"],9)
            self.assertEqual(result["stride"],1)
