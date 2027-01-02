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


class FieldProbeTest(unittest.TestCase):
    def setUp(self):
        self.data = dict(source_key='test',width=200,height=100,fps=10,frames=4,stride=1,pans=[[0,0]]*4,cuts=[],
                         rows=[[[[10,10,40,90],.6,.3,{}],[[140,10,170,90],.5,.2,{}]] for _ in range(4)])
        self.result = dict(width=200,height=100,fps=10,frames=4,number='19',source_key='test',
                           points=[dict(frame=i,box=[.05,.1,.2,.9],source='detector') for i in range(3)])
        self.scores = [[i,k,19,.9 if k==0 else .1] for i in range(4) for k in range(2)]

    def evaluate(self):
        from reader_evidence import assess
        return assess(self.result,self.data,self.scores)

    def test_selection_cannot_affect_blind_read(self):
        out=self.evaluate()
        self.assertEqual(out['repeated_outside_selection'],[[3,0]])
        self.assertEqual(out['selected'],[[0,0],[1,0],[2,0]])
        for point in self.result['points']:
            point['box']=[.7,.1,.85,.9]
        changed=self.evaluate()
        self.assertEqual(changed['repeated_detections'],out['repeated_detections'])
        self.assertEqual(changed['other_box'],out['selected'])

    def test_ambiguity_conflict_and_shot_change(self):
        self.scores[1][3]=.9
        out=self.evaluate()
        self.assertEqual(out['ambiguous_frames'],[0])
        self.assertNotIn([0,0],out['repeated_detections'])
        self.scores[4][2]=12
        self.assertFalse(self.evaluate()['repeated_detections'])
        self.scores[4][2]=19
        self.data['cuts']=[2]
        self.assertFalse(self.evaluate()['repeated_detections'])

    def test_wrong_team_baseline_conflict_and_incomplete_scores(self):
        for row in self.data['rows']:
            row[0][1]=.02
        self.assertFalse(self.evaluate()['repeated_detections'])
        for row in self.data['rows']:
            row[0][1]=.5
        self.data['rows'][1][0][3]={'12':.92}
        self.assertFalse(self.evaluate()['repeated_detections'])
        self.scores.pop()
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_unsupported_number_must_not_override_another_detection(self):
        from reader_evidence import supplement
        self.data['source_key']='test'
        self.data['rows'][0][1][3]['19']=.95
        result = supplement(self.data,self.evaluate())
        self.assertNotIn('19',result['rows'][0][0][3])
        self.assertEqual(result['rows'][1][0][3],{'19':.9})
        self.assertFalse(self.data['rows'][1][0][3])

    def test_no_preselection_needs_source_binding(self):
        self.result['points']=[]
        self.data.pop('source_key')
        with self.assertRaises(ValueError):
            self.evaluate()
        self.data['source_key']='test'
        out=self.evaluate()
        self.assertEqual(out['repeated_detections'],[[i,0] for i in range(4)])
        self.assertEqual(out['no_direct_marker'],out['repeated_detections'])

    def test_no_reuse_after_box_change(self):
        from reader_evidence import provenance,read_scores
        from pathlib import Path
        import json,tempfile
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'scores'
            rows=[provenance(self.result,self.data),*self.scores]
            path.write_text('\n'.join(map(json.dumps,rows)))
            self.assertEqual(read_scores(self.result,self.data,path),self.evaluate())
            self.data['rows'][0][1][0][0]+=1
            with self.assertRaises(ValueError):
                read_scores(self.result,self.data,path)

    def test_replay_can_hide_existing_target_without_mutating_source(self):
        from reader_replay import replay
        from reader_field import provenance
        from combine import source_key
        import json,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'scores'
            video=Path(folder)/'stub.mp4'
            video.write_bytes(b'synthetic source for resolution from cached boxes only')
            key=source_key(video)
            self.result.update(source_key=key,size=video.stat().st_size)
            self.data['source_key']=key
            for row in self.data['rows']:
                row[0][3]['19']=.99
            path.write_text('\n'.join(map(json.dumps,[provenance(self.result,self.data),*self.scores])))
            out=replay(video,self.result,self.data,path,mask_target=True)
            self.assertEqual(out['comparison']['marked_before'],0)
            self.assertEqual(out['comparison']['added'],[0,1,2,3])
            self.assertEqual(self.data['rows'][1][0][3]['19'],.99)

    def test_empty_track_recovery_needs_consistent_assigned_reads(self):
        from unittest.mock import patch
        from reader_fallback import recover
        from reader_field import provenance
        from combine import source_key
        import json,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            video=Path(folder)/'sample.mp4'
            video.write_bytes(b'test')
            source=source_key(video)
            self.data['source_key']=source
            self.result.update(source_key=source,stride=1,points=[],size=4)
            def score(video,result,data,weights,path):
                path.write_text('\n'.join(map(json.dumps,[provenance(result,data),*self.scores])))
            with patch('reader_fallback.run',side_effect=score) as infer:
                def trial():
                    return recover(video,self.result,self.data,Path('fixture'))
                recovered=trial()
                self.assertEqual(recovered['number_reader']['frames'],list(range(4)))
                self.assertEqual(self.result['points'],[])
                for p in recovered['points']:
                    p['box']=[.7,.1,.85,.9]
                with patch('broadcast.resolve',return_value=recovered):
                    self.assertIs(trial(),self.result)
                for s in self.scores:
                    s[3]=.1
                self.assertIs(trial(),self.result)
                self.result['points']=[{'frame':0}]
                self.assertIs(trial(),self.result)
                self.result.update(points=[],colour='maroon')
                self.assertIs(trial(),self.result)
                self.assertEqual(infer.call_count,3)
