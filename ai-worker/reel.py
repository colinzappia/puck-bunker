"""Produce a private silent, frame-exact candidate reel and source frame map."""
import argparse
import json
import math
import os
from pathlib import Path

import cv2


def review_ranges(result):
    """Include one second around each broadcast candidate, bounded by cuts."""
    from bisect import bisect_right
    pad = round(result['fps']) if result['method'] in ('black_gold_v1','broadcast_maroon_v1','broadcast_white_v2') else 0
    bounds = [0, *result.get('cut_frames', []), result['frames']]
    if bounds != sorted(set(bounds)):
        raise ValueError('Invalid camera boundaries')
    intervals = []
    for f in sorted(p['frame'] for p in result['points']):
        j = bisect_right(bounds, f)
        start, end = max(bounds[j-1], f-pad), min(bounds[j], f+1+pad)
        if intervals and start <= intervals[-1][1] and intervals[-1][0]>=bounds[j-1]:
            intervals[-1][1] = max(intervals[-1][1], end)
        else:
            intervals.append([start, end])
    return intervals


def reel_segments(mapping, cuts, fps):
    """Half-open ranges. Context frames never count as player sightings."""
    sections = []
    boundaries = set(cuts)
    for entry in mapping:
        i = entry['source_frame']
        if not sections or i in boundaries or i!=sections[-1]['source_stop']:
            sections.append(dict(source_start=i,reel_start=entry['reel_frame'],marked_frames=0))
        current = sections[-1]
        current.update(source_stop=i+1,reel_stop=entry['reel_frame']+1)
        current['marked_frames'] += int(entry['marked'])
    for section in sections:
        for key in ('source_start','source_stop','reel_start','reel_stop'):
            section[key+'_s'] = section[key]/fps
    return sections


def draw_candidate(frame, box, source):
    """Keep motion estimates visibly distinct in downloaded footage."""
    h,w=frame.shape[:2]
    x,y,u,v=(int(value*dim) for value,dim in zip(box,(w,h,w,h)))
    gold=(0,210,255)
    if source not in ('bidirectional_gap','bidirectional_flow'):
        cv2.rectangle(frame,(x,y),(u,v),gold,3)
        return 'REVIEW'
    for top in (y,v):
        for i in range(x,u,16):
            cv2.line(frame,(i,top),(min(i+8,u),top),gold,3)
    for left in (x,u):
        for i in range(y,v,16):
            cv2.line(frame,(left,i),(left,min(i+8,v)),gold,3)
    return 'ESTIMATE'


def studio_reel(video, result, output):
    """Keep short broadcast clips intact. Preserve legacy and long-game reels."""
    return render(video, result, output, context=True,
                  full=result['method'] != 'white_blue_v1' and result['frames'] <= 30*result['fps'])


def render(video, result, output, *, context=False, full=False):
    if (result['stride'] != 1 or result['method'] not in ('white_blue_v1','broadcast_white_v2','black_gold_v1','broadcast_maroon_v1') or video.name != result['video']
            or video.stat().st_size != result['size'] or not result['points']):
        raise ValueError('Require matching source and nonempty guarded results')
    from combine import source_key
    if result.get('source_key') and source_key(video)!=result['source_key']:
        raise ValueError('Reel source content mismatch')
    points = {p['frame']:p for p in result['points']}
    width, height, fps = result['width'], result['height'], result['fps']
    if len(points)!=len(result['points']) or not set(points).issubset(range(0,result['frames'],result['stride'])):
        raise ValueError('Invalid candidate timeline')
    output.mkdir(parents=True,exist_ok=False)
    source = cv2.VideoCapture(str(video))
    writer = cv2.VideoWriter(str(output/'review.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(width,height))
    mapping = []
    ranges = iter(review_ranges(result) if context and not full else [[0,result['frames']]])
    start, end = next(ranges)
    try:
        if not writer.isOpened() or not math.isclose(source.get(cv2.CAP_PROP_FPS),fps):
            raise ValueError('Check source fps and MP4 encoder')
        def timeline():
            if full or not context or result['method']!='black_gold_v1':
                yield from range(result['frames'])
                return
            # The full scan already decoded the entire source. Only revisit
            # the candidate regions during export and verify every seek.
            for first,stop in review_ranges(result):
                if not source.set(cv2.CAP_PROP_POS_FRAMES,first):
                    raise ValueError('Cannot seek to candidate')
                yield from range(first,stop)
        for i in timeline():
            ok, frame = source.read()
            if result['method']=='black_gold_v1' and int(source.get(1))!=i+1:
                raise ValueError('Frame alignment failed')
            if not ok or frame.shape[:2] != (height,width):
                raise ValueError('Video ended early or changed resolution')
            if i >= end:
                start, end = next(ranges, (result['frames'], result['frames']))
            if i < start or (not full and not context and i not in points):
                continue
            if i not in points:
                mapping.append(dict(reel_frame=len(mapping),source_frame=i,marked=False))
                cv2.putText(frame,f"CONTEXT  {i/fps:.3f}s",(10,height-15),
                            cv2.FONT_HERSHEY_SIMPLEX,.7,(230,230,230),2)
                writer.write(frame)
                continue
            p = points[i]
            x,y,u,v = p['box']
            if not (0<=x<u<=1 and 0<=y<v<=1):
                raise ValueError('Invalid candidate box')
            label = draw_candidate(frame,p['box'],p.get('source'))
            mapping.append(dict(reel_frame=len(mapping),source_frame=i,marked=True,
                                estimated=label=='ESTIMATE'))
            cv2.putText(frame,f"{label} #{result['number']}  {i/fps:.3f}s",(10,height-15),
                        cv2.FONT_HERSHEY_SIMPLEX,.7,(0,140,240),2)
            writer.write(frame)
    finally:
        writer.release()
        source.release()
    (output/'sources.json').write_text(json.dumps(dict(
        video=video.name,fps=fps,frames=mapping,source_key=result.get('source_key'),
        segments=reel_segments(mapping,result.get('cut_frames',[]),fps))))
    return len(mapping)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('video','result','output'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--full',action='store_true',help='Keep every source frame including tracking gaps')
    args = parser.parse_args()
    os.umask(0o077)
    render(args.video,json.loads(args.result.read_text()),args.output,full=args.full)
