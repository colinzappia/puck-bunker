"""Run one supervised consumer per private volume on Linux."""
import fcntl
import logging
import math
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from service import database, root, enabled


def heartbeat():
    if os.getenv('PB_REQUIRE_HEARTBEAT') == '1' and enabled():
        (root()/'consumer.ready').touch(mode=0o600)


def claim():
    if not enabled():
        return None
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        return db.execute("""UPDATE jobs SET state='running', started=?, attempt=attempt+1, progress=5
          WHERE rowid=(SELECT rowid FROM jobs WHERE state='queued' AND started IS NULL ORDER BY rowid LIMIT 1)
          RETURNING *""",(time.time(),)).fetchone()


def hourly_rate():
    value = os.getenv('PB_USD_HOUR')
    if value is None:
        return None
    rate = float(value)
    if not math.isfinite(rate) or rate < 0:
        raise ValueError('Invalid PB_USD_HOUR')
    return rate


def recover_interrupted():
    with database() as db:
        db.execute("""UPDATE jobs SET state='failed',error='interrupted; retry required',
                   started=NULL,cost=NULL
                   WHERE state='running'""")
        db.execute("""UPDATE jobs SET started=NULL,cost=NULL WHERE started IS NOT NULL
                   AND state IN ('cancelled','queued')""")


def process(row, command=None):
    key, attempt = row['id'],row['attempt']
    folder = root()/key/str(attempt)
    started = time.monotonic()
    recorded = started
    rate = hourly_rate()
    def estimate(now):
        if rate is None:
            return row['recorded_cost']
        return (row['recorded_cost'] or 0)+(now-started)*rate/3600
    error = 'worker failed'
    child = None
    try:
        folder.mkdir()
        with (folder/'worker.log').open('w') as log:
            # Serialize launch with cancellation. Release the write lock before polling.
            with database() as db:
                db.execute('BEGIN IMMEDIATE')
                current = db.execute("SELECT state,started FROM jobs WHERE id=? AND attempt=?",
                                     (key,attempt)).fetchone()
                if not current or current['started'] is None:
                    return
                if current['state']!='running':
                    # The job was cancelled, possibly already queued for retry.
                    # No subprocess ran. Preserve any earlier attempt's accounting.
                    db.execute("""UPDATE jobs SET started=NULL,
                               cost=CASE WHEN attempt=1 AND ? IS NOT NULL THEN 0 ELSE cost END
                               WHERE id=? AND attempt=?""",(rate,key,attempt))
                    return
                child = subprocess.Popen(command or [
                    sys.executable,str(Path(__file__).with_name('pipeline.py').resolve()),
                    str(folder),row['number'],str(row['reel']),row['colour']],
                    stdout=log,stderr=log,start_new_session=True)
            while child.poll() is None:
                heartbeat()
                stage = folder/'progress'
                progress = int(stage.read_text()) if stage.exists() else 10
                now = time.monotonic()
                with database() as db:
                    if not db.execute("""UPDATE jobs SET progress=?,seconds=seconds+?,recorded_cost=? WHERE id=? AND attempt=?
                            AND state='running'""",(progress,now-recorded,estimate(now),key,attempt)).rowcount:
                        return
                recorded = now
                if now-started > int(os.getenv('PB_TIMEOUT',21600)):
                    error = 'timeout'
                    return
                time.sleep(.25)
            if child.returncode==0 and (folder/'studio.json').is_file():
                error = None
    except (OSError, ValueError):
        logging.exception('Attempt failed for job %s',key)
    finally:
        if child and child.poll() is None:
            try:
                os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
        end = time.monotonic()
        with database() as db:
            db.execute("""UPDATE jobs SET seconds=seconds+?,recorded_cost=?,cost=CASE WHEN ? IS NULL OR
                (attempt>1 AND cost IS NULL) THEN NULL ELSE ? END,
                started=NULL WHERE id=? AND attempt=? AND started IS NOT NULL""",
                (end-recorded,estimate(end),rate,estimate(end),key,attempt))
            db.execute("""UPDATE jobs SET state=?,error=?,progress=? WHERE id=? AND attempt=?
                AND state='running'""",('failed' if error else 'done',error,0 if error else 100,key,attempt))


if __name__=='__main__':
    os.umask(0o077)
    lock = (root()/'worker.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    hourly_rate()
    recover_interrupted()
    def terminate(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM,terminate)
    if os.getenv('PB_REQUIRE_HEARTBEAT') == '1':
        from broadcast import Detector, Numbers
        Detector(os.environ['PB_YOLOX'], os.getenv('PB_DEVICE','cpu'))
        Numbers(os.environ['PB_OCR'], os.getenv('PB_DEVICE','cpu'))
    while True:
        heartbeat()
        job = claim()
        if job:
            process(job)
        else:
            time.sleep(1)
