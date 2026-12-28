"""Offline analysis with externally verified per-frame rink correspondences."""
import math
import cv2
import numpy as np


def project(landmarks, feet):
    # Pairs of normalized image coordinates and rink coordinates in metres.
    if len(landmarks)<6:
        return None
    image, ice = map(lambda a:np.asarray(a,dtype=np.float64),zip(*landmarks))
    matrix,_ = cv2.findHomography(image,ice,0)
    if matrix is None or not np.isfinite(matrix).all():
        return None
    def transform(xy):
        x,y,z = matrix @ [*xy,1]
        if abs(z)<1e-8:
            return (math.inf,math.inf)
        return (float(x/z),float(y/z))
    if max(math.dist(transform(p),q) for p,q in landmarks) > .5:
        return None
    result = transform(feet)
    return result if all(map(math.isfinite,result)) else None


def trajectory(result, calibration, blue_lines):
    """x increases toward attacking goal. Zone occupancy alone cannot show possession."""
    cuts = set(result.get('cut_frames',[]))
    previous = None
    for p in result['points']:
        f = p['frame']
        xy = project(calibration.get(str(f),[]),(p['x'],p['box'][3]))
        if xy is None:
            previous = None
            continue
        zone = 'defensive' if xy[0]<blue_lines[0] else 'offensive' if xy[0]>blue_lines[1] else 'neutral'
        row = dict(frame=f,track=p['track_id'],estimated_m=xy,zone=zone)
        if previous and f not in cuts and row['track'] is not None and previous['frame']==f-1 and previous['track']==row['track']:
            row.update(displacement_m=math.dist(xy,previous['estimated_m']),
                       zone_transition=zone!=previous['zone'])
        yield row
        previous = row


def knee_angles(keypoints):
    """COCO 2D hip/knee/ankle triplets. No inference about skating efficiency."""
    angles = {}
    for side,i in [('left',11),('right',12)]:
        joints = np.asarray([keypoints[j] for j in (i,i+2,i+4)],float)
        if not np.isfinite(joints).all() or joints[:,2].min()<.75:
            continue
        upper,lower = joints[[0,2],:2]-joints[1,:2]
        denom = np.linalg.norm(upper)*np.linalg.norm(lower)
        if denom>0:
            angles[side] = math.degrees(math.acos(np.clip(upper@lower/denom,-1,1)))
    return angles


def puck_location(candidates):
    """Only use a unique confident puck proposal. Never infer possession."""
    eligible = [(x,y,c) for x,y,c in candidates if c>=.4 and 0<=x<=1 and 0<=y<=1]
    if len(eligible)==1 and eligible[0][2]>=.8:
        return eligible[0][:2]


def context(landmarks, target, opponents, puck):
    """Input positions are normalized skate contact or puck centres."""
    here = project(landmarks,target)
    if here is None:
        return {}
    other = [project(landmarks,p) for p in opponents]
    distances = [math.dist(here,p) for p in other if p is not None]
    row = {}
    if distances:
        row['nearest_detected_opponent_m'] = min(distances)
    point = puck_location(puck)
    if point is not None:
        ice = project(landmarks,point)
        if ice is not None:
            row['puck_distance_m'] = math.dist(here,ice)
    return row
