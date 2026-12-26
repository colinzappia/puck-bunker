"""Read-only collector. Does not submit, retry, or cancel any GPU job."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import tempfile
import time


def save(folder, job, result):
    output = result['output']
    data = base64.b64decode(output['payload'],validate=True)
    if not data.startswith(b'\x1f\x8b'):
        raise ValueError('Expected compressed observations')
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    target = folder/(job+'.gz')
    Path(handle.name).replace(target)
    stats = {k:result.get(k) for k in ('delayTime','executionTime','status')}
    stats.update({k:output.get(k) for k in ('samples','frames','seconds')})
    target.with_suffix('.json').write_text(json.dumps(stats,indent=2))
    return target


def collect(endpoint, job, folder, client, timeout=4200, pause=time.sleep):
    import httpx
    if not re.fullmatch('[a-z0-9]{8,32}',endpoint) or not re.fullmatch('[A-Za-z0-9_-]{8,120}',job):
        raise ValueError('Invalid endpoint or job ID')
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if folder.stat().st_mode & 0o077:
        raise ValueError('Require private directory')
    dest = folder/(job+'.gz')
    if dest.exists():
        return dest
    deadline = time.monotonic()+timeout
    url = f'https://api.runpod.ai/v2/{endpoint}/status/{job}'
    previous = None
    while time.monotonic()<deadline:
        try:
            response = client.get(url)
        except httpx.TransportError:
            pause(15)
            continue
        if response.status_code in (408,429) or response.status_code>=500:
            pause(15)
            continue
        response.raise_for_status()
        row = response.json()
        if row['id']!=job:
            raise ValueError('Wrong job')
        status = row['status']
        if previous!=status:
            print(status,flush=True)
            previous = status
        if status=='COMPLETED':
            return save(folder,job,row)
        if status not in ('IN_QUEUE','IN_PROGRESS'):
            raise RuntimeError('Job ended without usable results')
        pause(15)
    raise TimeoutError('Collector timed out. Check job status before resubmitting.')


if __name__=='__main__':
    import httpx
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('endpoint')
    parser.add_argument('job')
    parser.add_argument('folder',type=Path)
    args = parser.parse_args()
    with httpx.Client(headers={'Authorization':'Bearer '+os.environ['RUNPOD_API_KEY']},
                      timeout=30,follow_redirects=False) as client:
        print(collect(args.endpoint,args.job,args.folder,client))
