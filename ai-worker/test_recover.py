from unittest import TestCase

from recover import associate


class Recovery(TestCase):
    def test_jersey_must_be_on_single_white_torso(self):
        white = (320,240,90,150,(.55,.2,.12))
        opponent = (330,240,85,155,(.05,.03,.7))
        self.assertEqual(associate([white],(320,210)),white)
        self.assertIsNone(associate([white],(320,290)))
        self.assertIsNone(associate([white],(250,220)))
        self.assertIsNone(associate([opponent],(320,210)))
        self.assertIsNone(associate([white,opponent],(320,210)))
        self.assertIsNone(associate([opponent],prior=white))
        self.assertIsNone(associate([white],prior=(480,240,*white[2:])))
        self.assertEqual(associate([white],prior=(330,245,*white[2:])),white)

    def test_chunks(self):
        from recover import chunks
        points = [dict(frame=i) for i in (1,5,8,11,35,37)]
        self.assertEqual([[p['frame'] for p in group] for group in chunks(points,10)],
                         [[1,5,8],[8,11],[35,37]])
