"""Audit individual highlight identities separately from spatial agreement."""
import argparse
import json
import hashlib
from pathlib import Path

from evaluate import score


def prediction_digest(result):
    return hashlib.sha256(json.dumps(result,sort_keys=True,allow_nan=False).encode()).hexdigest()


def audit(result, labels):
    geometry = score(result,labels)
    if not labels.get('reviewer','').strip() or labels.get('manual') is not True:
        raise ValueError('Independent manual review required')
    digest = prediction_digest(result)
    if labels.get('prediction_sha256') != digest:
        raise ValueError('Identity decisions must refer to this exact run')
    predictions = {str(p['frame']):p for p in result['points']}
    decisions = labels['identities']
    if decisions.keys()!=predictions.keys():
        raise ValueError('Review every highlight, including absences')
    errors = []
    switches = []
    last = None
    for key in sorted(predictions,key=int):
        identity = decisions[key]
        if identity not in ('target','opponent','teammate','other','uncertain'):
            raise ValueError('Invalid identity')
        if identity=='target':
            box = labels['targets'][key]
            p = predictions[key]
            if not box or not (box[0]<=p['x']<=box[2] and box[1]<=p['y']<=box[3]):
                raise ValueError('Reconcile target decision with ground truth')
        else:
            errors.append([int(key),identity])
        if last and int(key)-last[0]==result['stride'] and last[1]=='target' and identity in ('opponent','teammate'):
            switches.append(int(key))
        last = int(key),identity
    hits = len(predictions)-len(errors)
    return dict(visible=geometry['visible'],correct=hits,highlights=len(predictions),
                precision=hits/len(predictions) if predictions else None,
                coverage=hits/geometry['visible'] if geometry['visible'] else None,
                errors=errors,switches_from_target=switches,stride=result['stride'])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('result',type=Path)
    parser.add_argument('labels',type=Path,nargs='?')
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    if args.labels:
        print(json.dumps(audit(result,json.loads(args.labels.read_text())),indent=2))
    else:
        print(prediction_digest(result))
