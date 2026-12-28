from unittest import TestCase
from ice import measurements, zone_sequences
from rink import trajectory


class IceSequences(TestCase):
    def test_cut_or_carrier_change_resets_motion(self):
        common = dict(video='game',fps=10,number='19',source_key='exact')
        result = dict(common,stride=2,cut_frames=[3],points=[
            dict(frame=i,track_id=1,box=[0,0,1,1]) for i in (0,2,4,6)])
        data = dict(common,units='m',samples={str(i):dict(
            contact=[i/10,.5],verified=True,image_to_ice=[[10,0,0],[0,10,0],[0,0,1]],
            opposing_carrier_m=[8,5],opposing_carrier_id='a' if i<6 else 'b')
            for i in (0,2,4,6)})
        rows = measurements(result,data)
        self.assertAlmostEqual(rows[1]['gap_closing_m_s'],10)
        self.assertNotIn('speed_m_s',rows[2])
        self.assertNotIn('speed_change_m_s2',rows[3])
        self.assertNotIn('gap_closing_m_s',rows[3])
        data['source_key']='different'
        with self.assertRaises(ValueError):
            measurements(result,data)

    def test_line_band_has_no_assigned_zone(self):
        rows = [dict(frame=i,track_id=1,shot=0,position_m=(x,0))
                for i,x in enumerate([19,19.6,20,20.4,21,22])]
        def zones(direction='increasing_x'):
            return zone_sequences(rows,10,[20,40],direction)
        a,b = zones()
        self.assertEqual((a['zone'],a['stop_s']),('defensive',.1))
        self.assertEqual((b['transition_from'],b['start_s']),('defensive',.4))
        self.assertEqual(zones('decreasing_x')[0]['zone'],'offensive')
        for key in ('shot','track_id'):
            rows[2][key]+=1
            self.assertNotIn('transition_from',zones()[1])
            rows[2][key]-=1
        rows.pop(2)
        self.assertNotIn('transition_from',zones()[1])

    def test_projection_resets_at_cut(self):
        landmarks = [((x,y),(60*x,30*y)) for x in (0,.5,1) for y in (0,1)]
        result = dict(cut_frames=[1],points=[dict(frame=i,track_id=4,x=x,box=[0,0,1,.5])
                                             for i,x in enumerate([.3,.4])])
        rows = list(trajectory(result,{'0':landmarks,'1':landmarks},(20,40)))
        self.assertNotIn('zone_transition',rows[1])
