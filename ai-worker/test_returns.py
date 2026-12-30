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
