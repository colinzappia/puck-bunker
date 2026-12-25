"""Generate candidate review windows, never inferred hockey grades or events."""
from collections import defaultdict
from datetime import date
from bisect import bisect_left
from itertools import groupby

def review(tracks, votes, fps, stride):
    by_frame = defaultdict(list)
    for tid, points in tracks.items():
        # Independently establish support on each uninterrupted track segment.
        reads = set(votes.get(tid, []))
        for _, segment in groupby(enumerate(points),lambda item:item[1]["frame"]-stride*item[0]):
            samples = [point for _,point in segment]
            anchors = [p["frame"] for p in samples if p["frame"] in reads]
            supported = [a for i,a in enumerate(anchors)
                         if (i and a-anchors[i-1] <= 1.5*fps)
                         or (i+1 < len(anchors) and anchors[i+1]-a <= 1.5*fps)]
            for point in samples:
                frame = point['frame']
                i = bisect_left(supported, frame-.75*fps)
                if i < len(supported) and supported[i] <= frame+.75*fps:
                    by_frame[frame].append(dict(point,track_id=tid))
    accepted = [ps[0] for _,ps in sorted(by_frame.items()) if len(ps)==1]
    return accepted, group_windows(accepted,stride),len(by_frame)-len(accepted)


def group_windows(accepted,stride):
    windows = []
    for p in accepted:
        if (not windows or windows[-1]['track_id']!=p['track_id']
                or windows[-1]['end_frame']+stride!=p['frame']):
            windows.append(dict(track_id=p['track_id'],start_frame=p['frame'],samples=0))
        window=windows[-1]
        window.update(end_frame=p['frame'],samples=window['samples']+1)
    return windows

def eligible_date(value):
    try:
        dob=date.fromisoformat(value)
        return dob.isoformat()==value and date(2008,9,16)<=dob<=date(2009,9,15)
    except (ValueError,TypeError):
        return False

def report(result, birthdate):
    if not eligible_date(birthdate):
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


def review_cues(result, birthdate):
    """Sidecar subtitles for frame-by-frame human review in a local video player."""
    if not eligible_date(birthdate):
        raise ValueError("Verified eligible birthdate required")

    def timestamp(frame):
        total_ms = round(1000*frame/result["fps"])
        seconds, ms = divmod(total_ms,1000)
        minutes, sec = divmod(seconds,60)
        hours, minute = divmod(minutes,60)
        return f"{hours:02}:{minute:02}:{sec:02}.{ms:03}"

    cues=["WEBVTT",""]
    for w in result["windows"]:
        cues.extend([f"{timestamp(w['start_frame'])} --> {timestamp(w['end_frame']+1)}",
                     f"Candidate #{result['number']} • track {w['track_id']} • verify identity",""])
    return "\n".join(cues)+"\n"
