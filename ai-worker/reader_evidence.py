"""Check independent number reads across every detection before proposing evidence."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

from broadcast import link_players
from reader_field import provenance, validate, detections


def assess(result, data, scores, cutoff=.79):
    """White sweater experiment. Do not use existing markers to choose a winning detection."""
    selected = validate(result,data)
    target = int(result['number'])
    if result.get('colour','white')!='white' or not 1<=target<=99 or not 0<cutoff<=1:
        raise ValueError('Expected white 1–99 and a probability threshold')
    rows, fps = data['rows'],data['fps']
    hits, conflicts = defaultdict(list), []
    competing = set()
    target_scores = {}
    total = 0
    it = iter(scores)
    for i,row in enumerate(rows):
        for k,_ in enumerate(row):
            record = next(it,None)
            if not record or len(record)!=4 or record[:2]!=[i,k]:
                raise ValueError('Missing, repeated or misordered score')
            _,_,number,score = record
            if type(number)!=int or not 1<=number<=99 or not math.isfinite(score) or not 0<=score<=1:
                raise ValueError('Invalid reader output')
            total+=1
            if score<cutoff:
                continue
            if number==target:
                hits[i].append(k)
                target_scores[i,k] = score
            else:
                competing.add((i,k))
                if selected.get(i)==k:
                    conflicts.append(dict(frame=i,number=number))
    if next(it,None) is not None:
        raise ValueError('Unexpected extra score')
    counts = defaultdict(list)
    for i,indices in hits.items():
        for k in indices:
            category = ('selected' if selected.get(i)==k else
                        'other_box' if i in selected else 'no_direct_marker')
            counts[category].append([i,k])
    candidates = []
    cuts = [0,*data['cuts'],len(rows)]
    for start,end in zip(cuts,cuts[1:]):
        tracks = link_players(rows[start:end],data['pans'][start:end])
        by_track = defaultdict(list)
        veto = set()
        for i in range(start,end):
            ids = tracks[i-start]
            for k,(_,white,dark,words) in enumerate(rows[i]):
                if (i,k) in competing or any(word!=str(target) and len(word)>=len(str(target)) and p>=.85
                       for word,p in words.items()):
                    veto.add(ids[k])
                if hits.get(i)==[k] and white>=.105 and dark<=.72:
                    by_track[ids[k]].append((i,k))
        for tid,items in by_track.items():
            if tid in veto:
                continue
            for i,k in items:
                if any(.15*fps<=abs(j-i)<=fps for j,_ in items):
                    candidates.append([i,k])
    eligible = sorted(candidates)
    return dict(**provenance(result,data),number=target,cutoff=cutoff,boxes=total,
                candidate_boxes=len(selected),selected=counts['selected'],
                other_box=counts['other_box'],no_direct_marker=counts['no_direct_marker'],
                competing_numbers=conflicts,ambiguous_frames=[i for i,v in hits.items() if len(v)>1],
                repeated_detections=eligible,
                repeated_scores=[target_scores[i,k] for i,k in eligible],
                repeated_outside_selection=[[i,k] for i,k in eligible if selected.get(i)!=k],
                scope='Unverified detection evidence. No identity accuracy, possession or scoring inference.')


def read_scores(result,data,path):
    with path.open() as handle:
        if json.loads(handle.readline())!=provenance(result,data):
            raise ValueError('Score source, weights or boxes changed')
        return assess(result,data,map(json.loads,handle))


def supplement(data, report):
    # Work on a private copy. A target hit elsewhere in the frame is a veto.
    from copy import deepcopy
    if not data.get('source_key') or report['source_key']!=data['source_key']:
        raise ValueError('Require source-bound detections')
    enhanced = deepcopy(data)
    word = str(report['number'])
    for (i,k),score in zip(report['repeated_detections'],report['repeated_scores'],strict=True):
        row = enhanced['rows'][i]
        if any(j!=k and r[3].get(word,0)>=.79 for j,r in enumerate(row)):
            continue
        row[k][3][word] = max(row[k][3].get(word,0),score)
    return enhanced


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('result','data','scores'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    result,data = json.loads(args.result.read_text()),detections(args.data)
    print(json.dumps(read_scores(result,data,args.scores),indent=2))
