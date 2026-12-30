"""Resume a completed white #19 review on a revised run of the identical video.

python resume_review.py OLD_RESULT OLD_LABELS NEW_RESULT NEW_PROGRESS
Load NEW_PROGRESS in the new offline review. Only unchanged circles retain the
same reviewer's decisions. Inspect every pending circle and confirm before scoring.
"""
import argparse
import json
from pathlib import Path

from evaluate import score
from verify import audit, prediction_digest


def resume(old, labels, new):
    if labels.get('locked') is not True or not old.get('source_key'):
        raise ValueError('Require locked, source-bound manual labels')
    for field in ('source_key','stride','fps','video','number','frames'):
        if old[field] != new[field] or labels.get(field) != old[field]:
            raise ValueError('Mismatch in '+field)
    if (old['number'] != '19' or old['stride'] != 1 or
            any(r.get('colour','white') != 'white' for r in (old,new,labels)) or
            any(r['method'] not in ('white_blue_v1','broadcast_white_v2') for r in (old,new))):
        raise ValueError('Require exhaustive white #19 review')
    audit(old, labels)
    score(new, labels)
    # label.template renders only the centre on each source frame.
    centers = {p['frame']:(p['x'],p['y']) for p in old['points']}
    kept = {}
    pending = []
    for i,p in enumerate(sorted(new['points'], key=lambda p:p['frame'])):
        key = str(p['frame'])
        if centers.get(p['frame']) == (p['x'],p['y']):
            kept[key] = labels['identities'][key]
        else:
            pending.append(i)
    return dict(labels, manual=False, prediction_sha256=prediction_digest(new),
                identities=kept, index=pending[0] if pending else 0,
                previous_prediction_sha256=prediction_digest(old))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('old','labels','new','progress'):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    progress = resume(*(json.loads(p.read_text()) for p in (args.old,args.labels,args.new)))
    with args.progress.open('x') as output:
        json.dump(progress,output,allow_nan=False)
    print(len(progress['identities']), 'unchanged decisions retained. Manual confirmation required.')
