"""Exercise the Runpod response with Studio's actual sequence and draft checks."""
import base64
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

import serverless


class ClipContract(unittest.TestCase):
    def response(self, **extra):
        result = dict(source_key='fixture',size=8,number='19',fps=10,frames=24,
                      ocr_frames=[4,16], points=[dict(frame=i,x=.5,y=.4,track_id=7,
                      source='detector',reads={},box=[0,0,1,1]) for i in range(0,24,2)],**extra)
        with patch.dict('os.environ',PB_BLUE_LINE='0',PB_YOLOX='fixture',PB_OCR='fixture'), \
             patch.object(serverless,'check_clip'),patch.object(serverless,'analyze',return_value=result):
            return serverless.handle({'input':dict(number='19',video=base64.b64encode(b'0000ftyp').decode())})['analysis']

    def test_cut_metadata(self):
        self.assertEqual(self.response()['cut_frames'],[])
        data=self.response(cut_frames=[11])
        self.assertEqual(data['cut_frames'],[11])
        self.assertEqual(set(data['points'][0]),{'frame','x','y','source','track_id'})

    @unittest.skipUnless(shutil.which('node'),'requires Node.js for Studio')
    def test_cannot_pool_reads_across_shots(self):
        node = """
        const src=require('fs').readFileSync('ai-scouting.js','utf8');
        const section=(a,b)=>src.slice(src.indexOf('function '+a+'('),src.indexOf('function '+b+'('));
        const evaluate=Function('archive','data',section('buildClips','showRinkCues')+
          section('directRead','support')+section('draftBarrier','autoCandidates')+
          'return buildClips(data).map(c=>!draftBarrier(c))');
        console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(r=>evaluate(null,r))));
        """
        samples=[self.response(stride=2),self.response(stride=2,cut_frames=[11]),
                 self.response(stride=2,cut_frames=[12]),self.response()]
        output=subprocess.check_output(['node','-e',node],input=json.dumps(samples),text=True,
                                       cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(json.loads(output),[[True],[False,False],[False,False],[False]*12])
