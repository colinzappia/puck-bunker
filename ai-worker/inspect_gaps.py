"""Replay a private continuity cache and explain detector-sample omissions.

python inspect_gaps.py VIDEO detections.json RESULT PERSON.onnx NEW_DIRECTORY
Use the white broadcast result from the same scan, before any manual edits.
"""
import argparse
import json
import os
from pathlib import Path

import cv2
import numpy as np

from broadcast import Detector, resolve
from combine import source_key


def reason(item):
    if item.get('truncated'):
        return 'short box'
    if not item['detections']:
        return 'no detections'
    if item['ambiguous_number']:
        return 'multiple number matches'
    if not item['team_candidates']:
        return 'no team candidates'
    if item.get('fallback'):
        return 'no fallback match'
    if 'guarded' in item and item['selected'] is None:
        return 'possible merged players'
    if item['consensus'] is not None:
        return 'identity guard'
    if item.get('path_stops') and not item['votes']:
        causes = item['path_stops']
        return next(iter(causes)) if len(causes)==1 else 'multiple path stop reasons'
    return 'split or weak votes' if item['votes'] else 'no supporting paths'


def gaps(result, trace):
    marked = {p['frame'] for p in result['points']}
    groups = []
    for i in range(0,result['frames'],result['detector_stride']):
        if i in marked:
            continue
        if not groups or i in result['cut_frames'] or i-groups[-1][-1]['frame']!=result['detector_stride']:
            groups.append([])
        groups[-1].append(dict(frame=i,seconds=i/result['fps'],reason=reason(trace[i]),**trace[i]))
    return groups


def sheet(video, result, groups, output):
    boxes = {p['frame']:p['box'] for p in result['points']}
    stride = result['detector_stride']
    cuts = set(result['cut_frames'])
    cap = cv2.VideoCapture(str(video))
    try:
        for page in range(0,len(groups),6):
            tiles = []
            for group in groups[page:page+6]:
                a,b = group[0]['frame'],group[-1]['frame']
                row = []
                for i in (a-stride,group[len(group)//2]['frame'],b+stride):
                    tile = np.zeros((268,416,3),np.uint8)
                    if 0<=i<result['frames'] and not (i<a and a in cuts or i>b and i in cuts):
                        cap.set(cv2.CAP_PROP_POS_FRAMES,i)
                        ok,frame = cap.read()
                        if not ok or cap.get(cv2.CAP_PROP_POS_FRAMES)!=i+1:
                            raise ValueError(f'Cannot decode frame {i}')
                        h,w = frame.shape[:2]
                        scale = min(416/w,234/h)
                        if i in boxes:
                            x,y,u,v = np.rint(np.array(boxes[i])*[w,h,w,h]).astype(int)
                            cv2.rectangle(frame,(x,y),(u,v),(0,225,255),max(2,round(2/scale)))
                        resized = cv2.resize(frame,None,fx=scale,fy=scale)
                        tile[:resized.shape[0],:resized.shape[1]] = resized
                        label = 'candidate' if i in boxes else group[len(group)//2]['reason']
                        cv2.putText(tile,f'{i/result["fps"]:.2f}s  {label}',(8,257),0,.55,(255,255,255),1,cv2.LINE_AA)
                    row.append(tile)
                tiles.append(np.hstack(row))
            if not cv2.imwrite(str(output/f'gaps-{page//6+1}.jpg'),np.vstack(tiles)):
                raise OSError('Cannot write contact sheet')
    finally:
        cap.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('video','cache','result','weights','output'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    if result['source_key']!=source_key(args.video):
        parser.error('Video mismatch')
    trace = {}
    replay = resolve(args.video,json.loads(args.cache.read_text()),result['number'],
                     zoom=Detector(args.weights),trace=trace)
    if any(replay[k]!=result[k] for k in ('points','fps','frames','detector_stride','cut_frames')):
        parser.error('Replay differs from original tracking')
    groups = gaps(result,trace)
    os.umask(0o077)
    args.output.mkdir()
    report = dict(source_key=result['source_key'],number=result['number'],groups=groups)
    (args.output/'gaps.json').write_text(json.dumps(report,indent=2))
    sheet(args.video,result,groups,args.output)


if __name__=='__main__':
    main()
