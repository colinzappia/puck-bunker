"""Measure reviewed rink-plane samples in metres. Never use broadcast pixels as metres."""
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
        row = dict(frame=frame,seconds=frame/result['fps'],position_m=pos)
        puck = location(data.get('puck_m'))
        carrier = location(data.get('opposing_carrier_m'))
        if carrier is not None:
            row['carrier_distance_m'] = dist(pos,carrier)
        if puck is not None:
            row['puck_distance_m'] = dist(pos,puck)
        if (previous and previous['frame']+result['stride']==frame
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
            velocity = vx,vy
        else:
            velocity = None
        previous = dict(row,segment=p['track_id'],puck=puck)
        rows.append(row)
    return rows


if __name__=='__main__':
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument('result',type=Path)
    parser.add_argument('calibration',type=Path)
    args = parser.parse_args()
    print(json.dumps(measurements(json.loads(args.result.read_text()),
                                  json.loads(args.calibration.read_text())),allow_nan=False))
