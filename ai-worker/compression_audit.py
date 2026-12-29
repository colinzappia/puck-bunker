"""Compare paired same-rate white-jersey results, without assuming either is ground truth."""
import argparse
import json
from pathlib import Path
import math

import cv2

from combine import source_key


def index(result):
    points = {}
    for p in result['points']:
        i = p['frame']
        if type(i) is not int or not 0<=i<result['frames'] or i in points:
            raise ValueError('Duplicate or invalid tracking frame')
        left,top,right,bottom = p['box']
        if not (0<=left<=p['x']<=right<=1 and 0<=top<=p['y']<=bottom<=1
                and left<right and top<bottom):
            raise ValueError('Invalid detection')
        points[i] = p
    return points


def runs(frames):
    """Inclusive frame ranges for fast review."""
    out = []
    for i in sorted(frames):
        if out and out[-1][1]==i-1:
            out[-1][1] = i
        else:
            out.append([i,i])
    return out


def compare(source, copy):
    if any(source[k]!=copy[k] for k in ('frames','fps','number','method','stride')):
        raise ValueError('Tracking timelines or targets differ')
    stride = source.get('detector_stride',1)
    if (type(stride) is not int or stride<1 or stride!=copy.get('detector_stride',1)
            or not 8<=source['fps']/stride<=12 or not 8<=source['fps']<=120
            or source['stride']!=1 or source['frames']<=0
            or source['method']!='broadcast_white_v2'
            or any(r.get('colour','white')!='white' for r in (source,copy))):
        raise ValueError('Expected paired same-rate white jersey clips')
    a,b = index(source),index(copy)
    both = a.keys() & b.keys()
    shifted = []
    for i in sorted(both):
        p,q = a[i],b[i]
        delta = math.hypot((p['x']-q['x'])*source['width']/source['height'],p['y']-q['y'])
        scale = min(r['box'][3]-r['box'][1] for r in (p,q))
        if delta>.4*scale:
            shifted.append(i)
    def describe(d, points):
        return dict(source_key=d['source_key'],size=d['size'],markers=len(points),
                    marked_sample_frames=sum(i%stride==0 for i in points),
                    repeated_frames=sum(p.get("source")=="repeated_frame" for p in points.values()),
                    motion_estimates=sum(p.get('source') in ('bidirectional_gap','bidirectional_flow')
                                         for p in points.values()),
                    marked_ranges=runs(points),reads=sorted(set(d['ocr_frames']) & points.keys()))
    return dict(number=source['number'],detector_stride=stride,fps=source['fps'],frames=source['frames'],
                source=describe(source,a),copy=describe(copy,b),both=len(both),
                lost=runs(a.keys()-b.keys()),added=runs(b.keys()-a.keys()),shifted=runs(shifted),
                warning='Marker changes only. Frame ranges are inclusive. Review identity independently.')


def check_images(source, copy, frames, fps=10):
    """Guard against comparing different clips with identical durations."""
    a,b = cv2.VideoCapture(str(source)),cv2.VideoCapture(str(copy))
    try:
        if any(not math.isclose(cap.get(cv2.CAP_PROP_FPS),fps,abs_tol=.001) for cap in (a,b)):
            raise ValueError('Media frame rate differs from the analysis')
        worst = 0.
        for i in range(frames):
            ok,x = a.read()
            valid,y = b.read()
            if not ok or not valid:
                raise ValueError('Incomplete media')
            if abs((x.shape[1]/x.shape[0])/(y.shape[1]/y.shape[0])-1)>.01:
                raise ValueError('Aspect ratio mismatch')
            error = float(cv2.absdiff(cv2.resize(x,y.shape[1::-1]),y).mean())
            if error>=20:
                raise ValueError(f'Check source alignment and compression at frame {i}')
            worst = max(worst,error)
        if a.grab() or b.grab():
            raise ValueError('Unexpected extra frames')
        return worst
    finally:
        a.release()
        b.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source','source_run','copy','copy_run'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    results,configs = [],[]
    for video,folder in ((args.source,args.source_run),(args.copy,args.copy_run)):
        result = json.loads((folder/'studio.json').read_text())
        manifest = json.loads((folder/'manifest.json').read_text())
        if source_key(video)!=result['source_key'] or result['source_key']!=manifest['fingerprints'][0]:
            parser.error('Mismatched source or run')
        results.append(result)
        configs.append((manifest['fingerprints'][1:],manifest['code'],manifest['continuity'],manifest['device']))
    if configs[0]!=configs[1]:
        parser.error('Use matching models, code and worker settings')
    report = compare(*results)
    report['worst_mean_pixel_difference'] = check_images(args.source,args.copy,report['frames'],report['fps'])
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
