import unittest

import cv2
import numpy as np

from puck import candidates, near_line, triplets


class PuckTest(unittest.TestCase):
    def test_open_ice_and_obstructions(self):
        image = np.full((540,960),210,np.uint8)
        cv2.ellipse(image,(200,250),(3,2),0,0,360,10,-1)
        points = list(candidates(image,[]))
        self.assertEqual(len(points),1)
        self.assertFalse(near_line(image,points[0]))
        self.assertFalse(list(candidates(image,[[180,200,220,260]])))
        cv2.line(image,(199,224),(199,242),50,1)
        self.assertTrue(near_line(image,points[0]))

    def test_motion_vs_camera(self):
        pan = [[1,0,20],[0,1,0]]
        matrices = [None,pan,pan]
        rows = [[(100,200)],[(130,200)],[(160,200)]]
        self.assertEqual(len(list(triplets(rows,matrices,set(),10))),1)
        self.assertFalse(list(triplets(rows,matrices,{1},10)))
        self.assertFalse(list(triplets(rows,[None,None,pan],set(),10)))
        for end in ([],[(159,200),(162,200)],[(190,210)]):
            self.assertFalse(list(triplets(rows[:2]+[end],matrices,set(),10)))
        static = [[(100,200)],[(120,200)],[(140,200)]]
        self.assertFalse(list(triplets(static,matrices,set(),10)))

    def test_proximity_needs_clear_matching_detections(self):
        from puck import player_context
        path=dict(frames=[3,6,9],positions=[[.6,.72]]*3)
        marks={i:dict(track_id=1,source='detector',box=[.4,.3,.6,.7])
               for i in path['frames']}
        rows=[[[[40,30,60,70],.6,.2,{}]] for _ in marks]
        def context():
            return player_context(path,rows,marks,100,100)
        self.assertEqual(context(),'near_candidate_in_image')
        rows[1].append([[65,30,75,70],.2,.7,{}])
        self.assertEqual(context(),'competing_detection')
        rows[1].pop()
        marks[6]['track_id']=2
        self.assertEqual(context(),'unresolved')
        marks[6].update(track_id=1,source='repeated_frame')
        self.assertEqual(context(),'unresolved')
        marks[6]['source']='detector'
        path['positions'][1]=[.99,.99]
        self.assertEqual(context(),'unresolved')
        path['positions'][1]=[.6,.72]
        rows[1]=[]
        self.assertEqual(context(),'unresolved')
