"""Generate candidate review windows, never inferred hockey grades or events."""
from collections import defaultdict
from datetime import date
from bisect import bisect_left

def review(tracks, votes, fps, stride):
    by_frame = defaultdict(list)
    for tid, points in tracks.items():
        anchors = sorted(set(votes.get(tid, [])))
        # An isolated read cannot borrow support across a cut or a long occlusion.
        supported = [a for i,a in enumerate(anchors)
                     if (i and a-anchors[i-1] <= 1.5*fps)
                     or (i+1 < len(anchors) and anchors[i+1]-a <= 1.5*fps)]
        for point in points:
            frame = point['frame']
            i = bisect_left(supported, frame-.75*fps)
            if i < len(supported) and supported[i] <= frame+.75*fps:
                by_frame[frame].append(dict(point,track_id=tid))
    accepted = [ps[0] for _,ps in sorted(by_frame.items()) if len(ps)==1]
    windows = []
    for p in accepted:
        if (not windows or windows[-1]['track_id']!=p['track_id']
                or windows[-1]['end_frame']+stride!=p['frame']):
            windows.append(dict(track_id=p['track_id'],start_frame=p['frame'],samples=0))
        window=windows[-1]
        window.update(end_frame=p['frame'],samples=window['samples']+1)
    return accepted,windows,len(by_frame)-len(accepted)

def report(result, birthdate):
    dob=date.fromisoformat(birthdate)
    if dob.isoformat()!=birthdate or not date(2008,9,16)<=dob<=date(2009,9,15):
        raise ValueError("Verified eligible birthdate required")
    lines=[f"Video review • jersey {result['number']}",result['warning'],
           f"Sample coverage: {result['coverage_of_sampled_frames']:.1%}",
           f"Ambiguous samples withheld: {result['ambiguous_frames']}"]
    if not result['windows']:
        lines.append("Unresolved. No supported review windows.")
    for w in result['windows']:
        start,end=[w[k]/result['fps'] for k in ('start_frame','end_frame')]
        lines.append(f"{start:.3f}–{end:.3f} s • track {w['track_id']} • {w['samples']} samples")
    lines.append("Verify jersey and team in each clip before assessing play. No grades assigned.")
    return '\n'.join(lines)+'\n'
