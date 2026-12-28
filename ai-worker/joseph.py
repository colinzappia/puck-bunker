"""Freeze the 11 Joseph originals before running the guarded game.py pipeline."""
import argparse
import json
import os
from pathlib import Path

from benchmark import summarize
from combine import source_key

IDS = [f'{i:03}' for i in range(1,12)]


def freeze(originals):
    paths = {i:originals/(i+'.mp4') for i in IDS}
    if any(not p.is_file() or not p.stat().st_size for p in paths.values()):
        raise ValueError('Supply all originals 001.mp4 through 011.mp4')
    keys = {i:source_key(p) for i,p in paths.items()}
    if len(set(keys.values()))!=len(IDS):
        raise ValueError('Duplicate original')
    return keys


def load(path):
    return json.loads(path.read_text())


def evaluate(keys,runs,labels):
    if sorted(keys)!=IDS or len(set(keys.values()))!=len(IDS):
        raise ValueError('Incomplete or duplicate clip inventory')
    config = None
    pairs = []
    for i in IDS:
        folder = runs/i
        result = load(folder/'studio.json')
        manifest = load(folder/'manifest.json')
        fingerprints = manifest['fingerprints']
        if (len(fingerprints)!=4 or not fingerprints[1] or fingerprints[0]!=keys[i]
                or result.get('source_key')!=keys[i] or manifest['number']!='19'
                or manifest['video']!=result['video'] or result['method'] not in ('white_blue_v1','broadcast_white_v2')
                or result['method']!=manifest.get('method','white_blue_v1')):
            raise ValueError('Source or run mismatch for '+i)
        settings = dict(method=result['method'],device=manifest.get('device'),
                        continuity=manifest.get('continuity',False),code=manifest['code'],
                        stride=manifest['stride'],models=fingerprints[1:])
        if config is not None and settings!=config:
            raise ValueError('Mixed configurations at '+i)
        config = settings
        pairs.append((result,load(labels/(i+'.json'))))
    report = summarize(pairs)
    report.update(configuration=config,inventory=keys,
                  warning='All eleven sources included. Human provenance and independence still require review. Tuning footage cannot establish generalization.')
    return report



def compare(keys, baseline, baseline_labels, trial, trial_labels):
    """Score paired human reviews and expose regressions hidden by pooled rates."""
    before = evaluate(keys, baseline, baseline_labels)
    after = evaluate(keys, trial, trial_labels)
    changes = []
    for clip in IDS:
        old = load(baseline_labels/(clip+'.json'))
        new = load(trial_labels/(clip+'.json'))
        if any(old[k]!=new[k] for k in ('frames','fps','targets')):
            raise ValueError('Different visibility reference for '+clip)
        earlier, later = old['identities'], new['identities']
        gained, lost, introduced, removed = [], [], [], []
        longest = run = 0
        for i in range(new['frames']):
            key = str(i)
            a,b = earlier.get(key), later.get(key)
            if a!='target' and b=='target':
                gained.append(i)
            if a=='target' and b!='target':
                lost.append(i)
            if b not in (None,'target') and a in (None,'target'):
                introduced.append(dict(frame=i,identity=b))
            if a not in (None,'target') and b in (None,'target'):
                removed.append(i)
            run = run+1 if new['targets'][key] and b!='target' else 0
            longest = max(longest,run)
        changes.append(dict(clip=clip,gained=gained,lost=lost,new_errors=introduced,
                            resolved_errors=removed,longest_visible_gap_seconds=longest/new['fps']))
    return dict(baseline=before,trial=after,changes=changes,
                **{field:sum(len(c[field]) for c in changes)
                   for field in ('gained','lost','new_errors','resolved_errors')})


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='action',required=True)
    create = commands.add_parser('freeze')
    create.add_argument('originals',type=Path)
    create.add_argument('inventory',type=Path)
    score = commands.add_parser('evaluate')
    for arg in ('inventory','runs','labels'):
        score.add_argument(arg,type=Path)
    paired = commands.add_parser('compare')
    for arg in ('inventory','baseline','baseline_labels','trial','trial_labels'):
        paired.add_argument(arg,type=Path)
    args = parser.parse_args()
    if args.action=='freeze':
        inventory = freeze(args.originals)
        with args.inventory.open('x') as out:
            json.dump(inventory,out,indent=2)
    elif args.action=='compare':
        print(json.dumps(compare(load(args.inventory),args.baseline,args.baseline_labels,
                                 args.trial,args.trial_labels),indent=2))
    else:
        print(json.dumps(evaluate(load(args.inventory),args.runs,args.labels),indent=2))
