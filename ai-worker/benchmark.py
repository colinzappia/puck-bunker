"""Aggregate independent human reviews without averaging clip percentages."""
import argparse
import json
from pathlib import Path

from verify import audit


def summarize(pairs, *, black_number=None):
    if black_number is not None and (
        len(black_number) != 2 or not black_number.isascii() or not black_number.isdigit()
    ):
        raise ValueError("Specify a two-digit black jersey")
    summaries = []
    sources = set()
    for result, labels in pairs:
        key = result.get('source_key') or result.get('sha256')
        if not key or key in sources:
            raise ValueError('Each reviewed video needs a unique source fingerprint')
        if labels.get('source_key')!=key:
            raise ValueError('Visibility labels must identify the reviewed source')
        if black_number is not None:
            if (result['stride'] != 1 or result['method'] != 'black_gold_v1'
                    or result['number'] != black_number or result.get('colour') != 'black'
                    or labels.get('colour') != 'black' or labels.get('source_key') != key):
                raise ValueError("Expected matching black jersey, source and exhaustive timeline")
        elif (result.get('colour','white')!='white' or labels.get('colour','white')!='white'
                or result['stride']!=1 or result['number']!='19' or
                result['method'] not in ('white_blue_v1','blue_white_19','broadcast_white_v2')):
            raise ValueError('Expected exhaustive white 19 results')
        sources.add(key)
        metrics = audit(result,labels)
        summaries.append(dict(video=result['video'],source_key=key,**metrics))
    if not summaries:
        raise ValueError('No reviews')
    correct = sum(r['correct'] for r in summaries)
    visible = sum(r['visible'] for r in summaries)
    highlights = sum(r['highlights'] for r in summaries)
    precision = correct/highlights if highlights else None
    coverage = correct/visible if visible else None
    returns = [event for clip in summaries for event in clip['returns_after_gap']]
    return dict(return_counts={identity: sum(event['identity']==identity for event in returns)
                               for identity in ('target','opponent','teammate','other','uncertain')},
                clips=summaries,correct=correct,visible=visible,highlights=highlights,
                precision=precision,coverage=coverage,
                threshold_comparison=(precision>=.95 and coverage>=.90)
                    if precision is not None and coverage is not None else None,
                switches_from_target=sum(len(r['switches_from_target']) for r in summaries),
                warning='Frame-weighted reviewed subset. Check completeness, reviewer independence and target identity before acceptance.')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--pair',action='append',nargs=2,required=True,type=Path,
                        metavar=('RESULT','LABELS'))
    parser.add_argument('--black-number', help='Benchmark this black jersey instead of white 19')
    args = parser.parse_args()
    pairs = ((json.loads(r.read_text()), json.loads(l.read_text())) for r, l in args.pair)
    print(json.dumps(summarize(pairs, black_number=args.black_number), indent=2))
