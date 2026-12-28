import unittest
from jersey_recheck import corroborate


class Recheck(unittest.TestCase):
    def test_independent_support(self):
        events = [(0,0,.1,{'42':.83},None),(4,.74,.2,{},None),(5,.71,.2,{},None)]
        self.assertEqual(list(corroborate(events,'42',7)),[(4,0,.74),(5,0,.71)])
        for invalid in [events[:2],events[1:],events+[(3,0,.1,{'43':.87},None)],
                        events[:2]+[(5,.8,.01,{},None)]]:
            self.assertFalse(list(corroborate(invalid,'42',7)))
        self.assertFalse(list(corroborate(events,'42',2)))
        self.assertFalse(list(corroborate(events,'43',7)))
