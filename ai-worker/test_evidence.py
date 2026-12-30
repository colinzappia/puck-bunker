from evidence import review, report
from unittest import TestCase

class Evidence(TestCase):
    def test_isolated(self):
        self.assertEqual(review({1:[dict(frame=0)]},{1:[0,0,99]},30,3),([],[],0))

    def test_overlap_and_gaps(self):
        tracks={1:[dict(frame=i) for i in (0,3,6,9,15,18)],2:[dict(frame=i) for i in (3,6)]}
        points,windows,n=review(tracks,{1:[0,9,15,18],2:[3,6]},30,3)
        self.assertEqual(n,2)
        self.assertEqual([p['frame'] for p in points],[0,9,15,18])
        self.assertEqual(len(windows),3)

    def test_missing_frame_invalidates_ocr_pair(self):
        tracks={1:[dict(frame=0),dict(frame=6)]}
        self.assertEqual(review(tracks,{1:[0,6]},30,3),([],[],0))

    def test_report(self):
        result=dict(number='9',warning='Unverified',coverage_of_sampled_frames=0,
                    ambiguous_frames=0,windows=[])
        for d in ['2008-09-16','2009-09-15']:
            self.assertIn('Unresolved',report(result,d))
        for d in ['2008-09-15','2009-09-16','2009-02-29','']:
            with self.assertRaises(ValueError):
                report(result,d)


class Evaluation(TestCase):
    def test_precision_and_recall(self):
        from evaluate import score
        common=dict(video="fixture",number="9",fps=30,frames=12)
        boxes=dict(common,targets={"0":[0,0,.5,.5],"3":[0,0,.5,.5],"6":None,"9":[0,0,1,1]})
        result=dict(common,stride=3,points=[dict(frame=0,x=.25,y=.25),
                    dict(frame=3,x=.9,y=.5),dict(frame=6,x=.5,y=.5)])
        metrics=score(result,boxes)
        self.assertEqual(metrics["precision"],1/3)
        self.assertEqual(metrics["visible_recall"],1/3)
        self.assertEqual(metrics["outside_target"],1)
        self.assertEqual(metrics["absent_target_predictions"],1)
        self.assertEqual(metrics["missed"],1)
        result["points"]=[]
        self.assertIsNone(score(result,boxes)["precision"])
        del boxes["targets"]["3"]
        with self.assertRaises(ValueError):
            score(result,boxes)

class ManualAudit(TestCase):
    def test_overlap_and_binding(self):
        from verify import audit
        import hashlib
        import json
        common = dict(video='test',frames=3,number='19',fps=25)
        result = dict(common,stride=1,points=[dict(frame=i,x=.5,y=.5) for i in range(3)])
        labels = dict(common,manual=True,reviewer='test',
                      targets={'0':[0,0,1,1],'1':[0,0,1,1],'2':None},
                      identities={'0':'target','1':'opponent','2':'uncertain'},
                      prediction_sha256=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest())
        metrics = audit(result,labels)
        self.assertEqual(metrics['precision'],1/3)
        self.assertEqual(metrics['coverage'],.5)
        self.assertEqual(metrics['switches_from_target'],[1])
        result['points'][0]['x'] = .4
        with self.assertRaises(ValueError):
            audit(result,labels)

class Corpus(TestCase):
    def test_resume_only_same_displayed_markers(self):
        from resume_review import resume
        from verify import audit
        old,labels = self.pair('source',5,4)
        labels.update(locked=True,stride=1)
        new = dict(old,points=[old['points'][0],dict(frame=1,x=.51,y=.5),
                               old['points'][3],dict(frame=4,x=.5,y=.5)])
        progress = resume(old,labels,new)
        self.assertEqual(progress['identities'],{'0':'target','3':'target'})
        self.assertEqual(progress['index'],1)
        self.assertFalse(progress['manual'])
        with self.assertRaises(ValueError):
            audit(new,progress)
        for change in [dict(source_key='other'),dict(colour='black'),dict(fps=10)]:
            with self.assertRaises(ValueError):
                resume(old,labels,dict(new,**change))
        for change in [dict(manual=False),dict(locked=False),dict(prediction_sha256='wrong')]:
            with self.assertRaises(ValueError):
                resume(old,dict(labels,**change),new)

    def pair(self, name, n, hits):
        from verify import prediction_digest
        common=dict(video=name,frames=n,fps=50,number='19')
        result=dict(common,source_key=name,method='white_blue_v1',stride=1,
                    points=[dict(frame=i,x=.5,y=.5) for i in range(hits)])
        labels=dict(common,source_key=name,reviewer='synthetic',manual=True,
                    prediction_sha256=prediction_digest(result),
                    targets={str(i):[0,0,1,1] for i in range(n)},
                    identities={str(i):'target' for i in range(hits)})
        return result,labels

    def test_unlocked_or_differently_sampled_review_is_rejected(self):
        from verify import audit
        result,labels=self.pair('clip',3,2)
        for change in (dict(locked=False),dict(locked=None),dict(stride=2),dict(stride=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit(result,dict(labels,**change))
        self.assertEqual(audit(result,dict(labels,locked=True,stride=1))['correct'],2)

    def test_interruption_timing(self):
        from verify import audit, interruptions
        result,labels=self.pair('clip',7,4)
        labels['identities'].update({'1':'teammate','2':'uncertain'})
        labels['targets']['5']=None
        gaps=audit(result,labels)['interruptions']
        self.assertEqual(gaps['longest_seconds'],.04)
        self.assertEqual([(g['start_frame'],g['end_frame_exclusive'])
                          for g in gaps['intervals']],[(1,3),(4,5),(6,7)])
        self.assertEqual(gaps['intervals'][0]['counts'],{'teammate':1,'uncertain':1})
        raw=interruptions(result)
        self.assertEqual(raw['longest_seconds'],.06)
        self.assertEqual(raw['intervals'][0]['end_seconds'],7/50)
        self.assertEqual(interruptions(self.pair('full',2,2)[0])['intervals'],[])
        for fps in [0,-1,float('nan'),float('inf')]:
            with self.assertRaises(ValueError):
                interruptions(dict(result,fps=fps))
        with self.assertRaises(ValueError):
            interruptions(dict(result,stride=2))

    def test_pooled_and_missing(self):
        from benchmark import summarize
        a,b=self.pair('a',90,90),self.pair('b',10,0)
        self.assertIsNone(summarize([b])['threshold_comparison'])
        pooled=summarize([a,b])
        self.assertEqual(pooled['coverage'],.9)
        self.assertEqual(pooled['precision'],1)
        with self.assertRaises(ValueError):
            summarize([a,a])
        with self.assertRaises(ValueError):
            summarize([(a[0],dict(a[1],source_key='wrong'))])
        with self.assertRaises(ValueError):
            summarize([(a[0],dict(a[1],colour='black'))])
        b[0]['stride']=2
        with self.assertRaises(ValueError):
            summarize([a,b])

    def test_joseph_inventory(self):
        import json
        import tempfile
        from pathlib import Path
        from joseph import IDS, freeze, evaluate
        from verify import prediction_digest
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                freeze(root)
            for i in IDS:
                (root/(i+'.mp4')).write_bytes(i.encode())
            keys = freeze(root)
            for i in IDS:
                result, labels = self.pair(i,2,1)
                result.update(source_key=keys[i],method='white_blue_v1')
                labels.update(source_key=keys[i],prediction_sha256=prediction_digest(result))
                manifest = dict(fingerprints=[keys[i],'yolo',None,None],number='19',
                                video=result['video'],stride=3,code='fixture')
                folder = root/i
                folder.mkdir()
                (folder/'studio.json').write_text(json.dumps(result))
                (folder/'manifest.json').write_text(json.dumps(manifest))
                (root/(i+'.json')).write_text(json.dumps(labels))
            self.assertFalse(evaluate(keys,root,root)['threshold_comparison'])
            from joseph import compare
            import shutil
            trial = root/'trial'
            shutil.copytree(root,trial)
            result['points'].append(dict(frame=1,x=.5,y=.5))
            labels.update(identities={'0':'teammate','1':'target'},
                          prediction_sha256=prediction_digest(result))
            (trial/i/'studio.json').write_text(json.dumps(result))
            (trial/(i+'.json')).write_text(json.dumps(labels))
            paired = compare(keys,root,root,trial,trial)
            self.assertEqual(paired['baseline']['coverage'],paired['trial']['coverage'])
            self.assertEqual((paired['gained'],paired['lost'],paired['new_errors']),(1,1,1))
            self.assertEqual(paired['changes'][-1]['longest_visible_gap_seconds'],.02)
            labels['targets']['0'] = None
            (trial/(i+'.json')).write_text(json.dumps(labels))
            with self.assertRaisesRegex(ValueError,'Different visibility'):
                compare(keys,root,root,trial,trial)
            manifest['stride'] = 2
            (folder/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                evaluate(keys,root,root)
            keys.pop('011')
            with self.assertRaises(ValueError):
                evaluate(keys,root,root)


class WhiteFinish(TestCase):
    def test_native_white_result_and_mismatched_team(self):
        import json
        from pathlib import Path
        from sample_check import compare
        ref = json.loads((Path(__file__).parent/'fixtures/white22-finish.json').read_text())
        result = dict(source_key=ref['source_key'], frames=220, number='22', fps=10,
                      method='broadcast_white_v2', points=[dict(frame=201,x=.82,y=.71)])
        groups = compare(result,ref)['samples']
        self.assertEqual(groups['inside'],[201])
        self.assertEqual(len(groups['missed']),23)
        self.assertNotIn('colour',result)
        for mismatch in [dict(colour='black'),dict(method='unknown'),dict(source_key='other')]:
            with self.assertRaises(ValueError):
                compare(dict(result,**mismatch),ref)
