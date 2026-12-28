"""Conservatively combine frame-level player candidates on a common source."""
from collections import defaultdict
import hashlib
import math


def source_key(path):
    """Match Studio's bounded-memory digest of ordered 4 MiB block digests."""
    root = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda:source.read(4*1024**2), b''):
            root.update(hashlib.sha256(block).digest())
    return root.hexdigest()


def agree(a,b):
    if a['frame']!=b['frame']:
        return False
    l,t,r,d = a['box']
    x,y,u,v = b['box']
    area = max(0,min(r,u)-max(l,x))*max(0,min(d,v)-max(t,y))
    union = (r-l)*(d-t)+(u-x)*(v-y)-area
    return (union>0 and area/union>=.45 and abs(a['x']-b['x'])<=.25*min(r-l,u-x)
            and abs(a['y']-b['y'])<=.2*min(d-t,v-y))


def opportunities(windows, fps, cuts=()):
    """Nearby evidence is grouped for review only. Gaps never earn ice time."""
    from bisect import bisect_right
    groups = []
    for index,w in enumerate(windows):
        start,stop = w['start_frame'],w['end_frame']+1
        shot = bisect_right(cuts,start)
        if shot!=bisect_right(cuts,stop-1):
            raise ValueError('Track window crosses camera boundary')
        if (not groups or start-groups[-1]['stop']>.75*fps
                or shot!=bisect_right(cuts,groups[-1]['stop']-1)):
            groups.append(dict(start=start,stop=stop,windows=[],observed=0))
        group = groups[-1]
        group['windows'].append(index)
        group['stop'] = stop
        group['observed'] += w['samples']
    return [dict(start_frame=g['start'],end_frame=g['stop']-1,
                 start_s=g['start']/fps,stop_s=g['stop']/fps,
                 observed_s=g['observed']/fps,window_indices=g['windows'],
                 unobserved_frames=g['stop']-g['start']-g['observed'],
                 status='boundaries_require_review') for g in groups]


def merge(runs):
    from evidence import group_windows
    base = runs[0]
    meta = {k:base[k] for k in ('video','size','width','height','frames','fps','number',
                                'method','coordinate','stride','source_key')}
    if (meta['method']!='white_blue_v1' or meta['stride']!=1 or meta['coordinate']!='box_center'
            or not meta['source_key'] or not math.isfinite(meta['fps']) or meta['fps']<=0):
        raise ValueError('Expected source-bound per-frame player boxes')
    observations = defaultdict(list)
    for n,run in enumerate(runs):
        if any(run[k]!=v for k,v in meta.items()):
            raise ValueError('Incompatible result source or timeline')
        previous = -1
        for p in run['points']:
            f = p['frame']
            l,t,r,d = p['box']
            if (type(f)!=int or not previous<f<meta['frames'] or
                    not (0<=l<=p['x']<=r<=1 and 0<=t<=p['y']<=d<=1 and l<r and t<d)):
                raise ValueError('Invalid frame or box')
            previous = f
            observations[f].append((n,p))
    points, conflicts = [], []
    segment = 0
    prior = set()
    for f,items in sorted(observations.items()):
        if any(not agree(a,b) for i,(_,a) in enumerate(items) for _,b in items[i+1:]):
            conflicts.append(f)
            continue
        paths = {(n,p['track_id']) for n,p in items}
        if not points or f!=points[-1]['frame']+1 or not paths.intersection(prior):
            segment += 1
        prior = paths
        n,selected = min(items,key=lambda pair:(
            pair[1].get('source')=='bidirectional_flow',
            pair[1].get('source')!='digit_and_detector'))
        points.append(dict(selected,frame=f,t=f/meta['fps'],track_id=segment,
                           selected_run=n,supporting_runs=[i for i,_ in items]))
    windows = group_windows(points,1)
    return dict(meta,points=points,windows=windows,conflict_frames=conflicts,
                inputs=[dict(reader=r['reader'],anchors=r['ocr_anchors'],
                             ambiguous_frames=r['ambiguous_frames']) for r in runs],
                review_groups=opportunities(windows,meta['fps']),
                ambiguous_frames=len(conflicts),coverage_of_sampled_frames=len(points)/meta['frames'],
                status='candidate_review_required' if points else 'unresolved',
                warning='Unverified player evidence. Confirm identity and actual shift boundaries.')
