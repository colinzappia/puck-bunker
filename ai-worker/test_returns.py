from unittest import TestCase
from verify import prediction_digest
from benchmark import summarize


class Returns(TestCase):
    def test_return_to_teammate_after_gap_is_separate_from_direct_switch(self):
        common = dict(video='test', number='19', frames=9, fps=10, source_key='a')
        identities = dict(zip('023578', ['target','teammate','target','target','uncertain','opponent']))
        result = dict(common, method='broadcast_white_v2', stride=1,
                      points=[dict(frame=int(i), x=.5, y=.5) for i in identities])
        labels = dict(common, manual=True, reviewer='test', identities=identities,
                      targets={str(i): None if i==2 else [0,0,1,1] for i in range(9)},
                      prediction_sha256=prediction_digest(result))
        metrics = summarize([(result, labels)])
        self.assertEqual(metrics['return_counts'], dict(target=1, teammate=1, uncertain=1,
                                                        other=0, opponent=0))
        clip = metrics['clips'][0]
        self.assertEqual(clip['switches_from_target'], [])
        self.assertEqual(clip['returns_after_gap'][0], dict(previous_frame=0, frame=2,
                         seconds=.2, identity='teammate', visible=False, skipped_samples=1))

    def test_support_resets_on_gap_cut_or_track_change(self):
        from verify import marker_support
        points = [dict(frame=i, track_id=int(i>=7),
                       source='bidirectional_gap' if i==6 else 'detector')
                  for i in range(10) if i!=4]
        result = dict(points=points[::-1], stride=1, fps=1, cut_frames=[8],
                      ocr_frames=[2,6,7])
        raw = marker_support(result)
        self.assertEqual({k:v['markers'] for k,v in raw.items()},
                         dict(read_frame=2, within_one_second=2,
                              over_one_second=1, no_read_in_run=4))
        # A crop check alone cannot authorize automatic scouting.
        points[-1]['source'] = 'zoom_detector'
        result['ocr_frames'].append(9)
        self.assertEqual(marker_support(result)['read_frame']['markers'],2)
        self.assertNotIn('precision',raw['read_frame'])
        self.assertEqual(raw['no_read_in_run']['sources']['bidirectional_gap'],1)
        labels = dict(identities={str(p['frame']):'target' for p in points})
        labels['identities']['2'] = 'teammate'
        labels['identities']['6'] = 'uncertain'
        reviewed = marker_support(result, labels)
        self.assertEqual(reviewed['read_frame']['precision'],.5)
        self.assertEqual(reviewed['no_read_in_run']['precision'],.75)
