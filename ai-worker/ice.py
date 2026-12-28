"""Measure reviewed rink-plane samples in metres. Never use broadcast pixels as metres."""
from bisect import bisect_right
from math import atan2, degrees, dist, hypot, isfinite


def location(point):
    if point is None:
        return None
    x,y = point
    if not all(isfinite(v) and abs(v)<100 for v in (x,y)):
        raise ValueError('Invalid rink location')
    return x,y


def measurements(result, calibration):
    """Use a per-frame camera transform and verified skate contact in normalized image space."""
    import numpy as np
    if (calibration['video']!=result['video'] or calibration['fps']!=result['fps']
            or calibration['number']!=result['number'] or calibration['units']!='m'):
        raise ValueError('Calibration mismatch')
    if result.get('source_key') and calibration.get('source_key')!=result['source_key']:
        raise ValueError('Calibration source mismatch')
    cuts = sorted(result.get('cut_frames',[]))
    if not isfinite(result['fps']) or result['fps']<=0 or type(result['stride']) is not int or result['stride']<1:
        raise ValueError('Invalid sampling timeline')
    previous = velocity = None
    rows = []
    for p in result['points']:
        frame = p['frame']
        data = calibration['samples'].get(str(frame))
        if not data or data.get('verified') is not True:
            previous = velocity = None
            continue
        x,y = data['contact']
        l,t,r,b = p['box']
        if not (l<=x<=r and t<=y<=b):
            raise ValueError('Contact outside target box')
        H = np.asarray(data['image_to_ice'],dtype=float)
        if H.shape!=(3,3) or not np.isfinite(H).all() or np.linalg.matrix_rank(H)!=3:
            raise ValueError('Invalid camera transform')
        a,c,z = H @ [x,y,1]
        if abs(z)<1e-9:
            raise ValueError('Contact near horizon')
        pos = location((float(a/z),float(c/z)))
        row = dict(frame=frame,seconds=frame/result['fps'],position_m=pos,
                   track_id=p['track_id'],shot=bisect_right(cuts,frame))
        puck = location(data.get('puck_m'))
        carrier = location(data.get('opposing_carrier_m'))
        carrier_id = data.get('opposing_carrier_id')
        if carrier is not None:
            row['carrier_distance_m'] = dist(pos,carrier)
        if puck is not None:
            row['puck_distance_m'] = dist(pos,puck)
        if (previous and previous['frame']+result['stride']==frame
                and previous['shot']==row['shot'] and p['track_id'] is not None
                and previous['segment']==p['track_id']):
            dt = result['stride']/result['fps']
            vx,vy = [(a-b)/dt for a,b in zip(pos,previous['position_m'])]
            row['speed_m_s'] = hypot(vx,vy)
            if velocity is not None:
                u,v = velocity
                row['speed_change_m_s2'] = (hypot(vx,vy)-hypot(u,v))/dt
                if min(hypot(u,v),hypot(vx,vy))>.5:
                    row['heading_change_deg'] = degrees(atan2(u*vy-v*vx,u*vx+v*vy))
            if puck is not None and previous['puck'] is not None:
                row['puck_displacement_m'] = dist(puck,previous['puck'])
            if (carrier is not None and isinstance(carrier_id,str) and carrier_id.strip()
                    and previous['carrier_id']==carrier_id and 'carrier_distance_m' in previous):
                # Positive means the two measured contact points moved closer.
                row['gap_closing_m_s'] = (previous['carrier_distance_m']-row['carrier_distance_m'])/dt
            velocity = vx,vy
        else:
            velocity = None
        previous = dict(row,segment=p['track_id'],puck=puck,carrier_id=carrier_id)
        rows.append(row)
    return rows


def zone_sequences(rows, fps, lines, attack_direction):
    """Group verified contacts by rink zone. Leave line-adjacent samples unresolved."""
    low,high = lines
    if (not all(isfinite(v) for v in (low,high,fps)) or fps<=0 or high-low<=1
            or attack_direction not in ('increasing_x','decreasing_x')):
        raise ValueError('Specify ordered blue lines and attacking direction')
    groups = []
    previous = edge = None
    for row in rows:
        frame = row['frame']
        if previous and frame<=previous['frame']:
            raise ValueError('Expected increasing frame numbers')
        continuous = (previous is not None and frame==previous['frame']+1
                      and row['shot']==previous['shot'] and row['track_id']==previous['track_id'])
        if not continuous:
            edge = None
        previous = row
        x = row['position_m'][0]
        if row['track_id'] is None:
            continue
        if min(abs(x-low),abs(x-high))<=.5:
            line = low if abs(x-low)<=.5 else high
            if continuous and edge is None and groups and groups[-1]['end_frame']==frame-1:
                edge = line
            elif edge!=line:
                edge = None
            continue
        zone = 'neutral'
        if x<low or x>high:
            zone = 'offensive' if (x>high)==(attack_direction=='increasing_x') else 'defensive'
        prev = groups[-1] if groups else None
        adjacent = (prev and frame==prev['end_frame']+1 and row['shot']==prev['shot']
                    and row['track_id']==prev['track_id'])
        if not adjacent or zone!=prev['zone']:
            group = dict(zone=zone,shot=row['shot'],track_id=row['track_id'],
                         start_frame=frame,start_s=frame/fps)
            if (prev and prev['zone']!=zone and 'neutral' in (prev['zone'],zone)
                    and prev['shot']==row['shot'] and prev['track_id']==row['track_id']
                    and frame-prev['end_frame']<=.5*fps):
                attacking = 'offensive' in (prev['zone'],zone)
                boundary = high if attacking==(attack_direction=='increasing_x') else low
                if adjacent or edge==boundary:
                    group.update(transition_from=prev['zone'],transition_start_frame=prev['end_frame'])
            groups.append(group)
        edge = None
        groups[-1].update(end_frame=frame,stop_s=(frame+1)/fps)
    return groups


if __name__=='__main__':
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument('result',type=Path)
    parser.add_argument('calibration',type=Path)
    parser.add_argument('--zones',action='store_true')
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    calibration = json.loads(args.calibration.read_text())
    rows = measurements(result,calibration)
    if args.zones:
        rows = zone_sequences(rows,result['fps'],calibration['blue_lines_m'],calibration['attack_direction'])
    print(json.dumps(rows,allow_nan=False))
