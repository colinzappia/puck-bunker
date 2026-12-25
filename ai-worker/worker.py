"""Run one supervised consumer per private volume on Linux."""
import fcntl
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from service import database, root


def claim():
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        return db.execute("""UPDATE jobs SET state='running', started=?, attempt=attempt+1, progress=5
          WHERE rowid=(SELECT rowid FROM jobs WHERE state='queued' ORDER BY rowid LIMIT 1)
          RETURNING *""",(time.time(),)).fetchone()


def process(row, command=None):
    key, attempt = row['id'],row['attempt']
    folder = root()/key/str(attempt)
    started = time.monotonic()
    error = 'worker failed'
    child = None
    try:
        folder.mkdir()
        with (folder/'worker.log').open('w') as log:
            child = subprocess.Popen(command or [sys.executable,str(Path(__file__).with_name('pipeline.py').resolve()),
                str(folder),row['number'],str(row['reel'])], stdout=log,stderr=log,start_new_session=True)
            while child.poll() is None:
                stage = folder/'progress'
                progress = int(stage.read_text()) if stage.exists() else 10
                with database() as db:
                    if not db.execute("""UPDATE jobs SET progress=? WHERE id=? AND attempt=?
                            AND state='running'""",(progress,key,attempt)).rowcount:
                        return
                if time.monotonic()-started > int(os.getenv('PB_TIMEOUT',21600)):
                    error = 'timeout'
                    return
                time.sleep(.25)
            if child.returncode==0 and (folder/'studio.json').is_file():
                error = None
    finally:
        if child and child.poll() is None:
            try:
                os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
        seconds = time.monotonic()-started
        rate = os.getenv('PB_USD_HOUR')
        with database() as db:
            db.execute("""UPDATE jobs SET seconds=seconds+?,cost=CASE WHEN ? IS NULL OR
                (seconds>0 AND cost IS NULL) THEN NULL ELSE coalesce(cost,0)+? END,
                started=NULL WHERE id=? AND attempt=?""",
                (seconds,rate,seconds*float(rate or 0)/3600,key,attempt))
            db.execute("""UPDATE jobs SET state=?,error=?,progress=? WHERE id=? AND attempt=?
                AND state='running'""",('failed' if error else 'done',error,0 if error else 100,key,attempt))


if __name__=='__main__':
    os.umask(0o077)
    lock = (root()/'worker.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    with database() as db:
        db.execute("""UPDATE jobs SET state='failed',error='interrupted; retry required',
                   started=NULL,cost=NULL WHERE state='running'""")
    while True:
        job = claim()
        if job:
            process(job)
        else:
            time.sleep(1)
