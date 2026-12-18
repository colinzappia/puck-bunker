"""Offline CPU batch orchestration for one constant-rate game or pilot clip."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from combine import merge, source_key
from dense import refine
from jersey import scan, JerseyReader
from recover import recover
from reel import render
from track import run


def write_json(path,value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value,allow_nan=False))
    temp.replace(path)


def stage(folder,name,compute):
    path = folder/(name+'.json')
    if path.exists():
        return json.loads(path.read_text())
    print('Processing',name,flush=True)
    value = compute()
    write_json(path,value)
    return value


def review_game(video,folder,weights,number='19',stride=10,jersey_weights=None,digits=None):
    import cv2
    if not number.isascii() or not number.isdigit() or len(number)>2:
        raise ValueError('Invalid number')
    if digits and number!='19':
        raise ValueError('Digit reader only supports 19')
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    if not 1<=stride<=min(30,.25*fps):
        raise ValueError('Choose a stride yielding at least four samples per second')
    files = [video,weights,jersey_weights,digits]
    manifest = dict(version=1,video=video.name,number=number,stride=stride,
                    fingerprints=[source_key(p) if p else None for p in files])
    # A source, weights, settings or code change requires a fresh job folder.
    code = hashlib.sha256()
    for file in sorted(Path(__file__).parent.glob('*.py')):
        if not file.name.startswith('test_'):
            code.update(file.read_bytes())
    manifest['code'] = code.hexdigest()
    if folder.exists():
        if json.loads((folder/'manifest.json').read_text())!=manifest:
            raise ValueError('Job changed. Use a new output directory')
    else:
        folder.mkdir(parents=True,mode=0o700)
        write_json(folder/'manifest.json',manifest)
    def detect():
        temporary = folder/'detecting.tmp'
        result = run(video,number,weights,temporary,stride,guarded=True,jersey_weights=jersey_weights)
        temporary.unlink()
        return result
    person = stage(folder,'person',detect)
    runs = [stage(folder,'dense',lambda:refine(video,person)) if stride>1 else person]
    if digits:
        from ultralytics import YOLO
        evidence = stage(folder,'digits',lambda:scan(video,JerseyReader(digits),stride,magnify=True))
        runs.append(stage(folder,'redetected',lambda:recover(video,evidence,YOLO(weights))))
    for r in runs:
        r['source_key'] = manifest['fingerprints'][0]
    if source_key(video)!=manifest['fingerprints'][0]:
        raise ValueError('Source changed during analysis')
    result = merge(runs)
    write_json(folder/'studio.json',result)
    return result


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('video',type=Path)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--number',default='19')
    parser.add_argument('--weights',type=Path,required=True)
    parser.add_argument('--jersey-weights',type=Path)
    parser.add_argument('--digits',type=Path)
    parser.add_argument('--stride',type=int,default=10)
    parser.add_argument('--reel',action='store_true')
    args = parser.parse_args()
    result = review_game(args.video,args.folder,args.weights,args.number,args.stride,args.jersey_weights,args.digits)
    if args.reel and result['points'] and not (args.folder/'reel').exists():
        render(args.video,result,args.folder/'reel')
    print(result['status'],len(result['points']),'candidate frames')
