"""Private single-host Studio API. Mount behind TLS at /engine."""
import os
import errno
import shutil
import time
import uuid
import sqlite3
from pathlib import Path
from contextlib import closing, contextmanager

import httpx
from fastapi import FastAPI, Depends, HTTPException, Request, Header, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


app.add_middleware(CORSMiddleware,
    allow_origins=['https://www.puckbunker.com', 'https://puckbunker.com'],
    allow_methods=['GET','POST'], allow_headers=['Authorization','Content-Type'])


def root():
    path = Path(os.environ['PB_PRIVATE']).resolve()
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.stat().st_mode & 0o077:
        raise RuntimeError('Require private storage mode 0700')
    return path


@contextmanager
def database():
    with closing(sqlite3.connect(root()/'jobs.db', timeout=10)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, owner TEXT, number TEXT, reel INTEGER,
            state TEXT, progress INTEGER DEFAULT 0, attempt INTEGER DEFAULT 0,
            started REAL, seconds REAL DEFAULT 0, cost REAL, error TEXT)""")
        additions = {'colour': "TEXT NOT NULL DEFAULT 'white'", 'recorded_cost': 'REAL'}
        def columns():
            return {r['name'] for r in db.execute('PRAGMA table_info(jobs)')}
        if additions.keys()-columns():
            db.execute('BEGIN IMMEDIATE')
            for field in additions.keys()-columns():
                db.execute(f"ALTER TABLE jobs ADD COLUMN {field} {additions[field]}")
                if field=='recorded_cost':
                    db.execute("UPDATE jobs SET recorded_cost=cost")
            db.commit()
        yield db


async def owner(authorization: str = Header(default='')):
    if not authorization.startswith('Bearer '):
        raise HTTPException(401)
    async with httpx.AsyncClient() as client:
        r = await client.get('https://bwexpvzstgkllkjaitzy.supabase.co/auth/v1/user',
                             headers={'apikey': os.environ['SUPABASE_KEY'], 'Authorization': authorization})
        if r.status_code != 200 or not r.json().get('id'):
            raise HTTPException(401)
        settings = await client.get('https://bwexpvzstgkllkjaitzy.supabase.co/auth/v1/settings',
                                    headers={'apikey':os.environ['SUPABASE_KEY']})
    policy = settings.json() if settings.status_code == 200 else {}
    providers = policy.get('external') or {}
    if policy.get('disable_signup') is not True or providers.get('email') is not True or any(
            active for key,active in providers.items() if key!='email'):
        raise HTTPException(403)
    account = r.json()
    if not account.get('email') or not account.get('email_confirmed_at') or account.get('is_anonymous'):
        raise HTTPException(401)
    allowed = {s.strip().lower() for s in os.getenv('STUDIO_ADMIN_EMAILS','').split(',') if s.strip()}
    if allowed and account['email'].lower() not in allowed:
        raise HTTPException(403)
    return r.json()['id']


def enabled():
    return os.getenv('PB_ACCEPT_JOBS') == '1' and (
        os.getenv('PB_DEVICE','cpu') == 'cpu' or os.getenv('PB_ALLOW_GPU') == '1')


def accepting():
    if not enabled():
        return False
    if os.getenv('PB_REQUIRE_HEARTBEAT') != '1':
        return True
    try:
        age = time.time() - (root()/'consumer.ready').stat().st_mtime
    except FileNotFoundError:
        return False
    return 0 <= age < 15


@app.get('/jobs')
def history(user=Depends(owner)):
    with database() as db:
        rows = db.execute("""SELECT id,number,colour,state,progress,seconds,cost,recorded_cost,attempt,started
            FROM jobs WHERE owner=? ORDER BY rowid DESC LIMIT 30""",(user,)).fetchall()
    return {'blackGold':black_enabled(), 'maroon':maroon_enabled(), 'enabled':accepting(), 'blockBytes':BLOCK, 'maxBytes':int(os.getenv('PB_MAX_BYTES',2**31)), 'jobs':[dict(row) for row in rows]}


@app.middleware("http")
async def private_response(request, call_next):
    try:
        response = await call_next(request)
    except OSError as error:
        if error.errno not in (errno.ENOSPC,errno.EDQUOT):
            raise
        response = JSONResponse({'detail':'Private storage full'},status_code=507)
    response.headers['Cache-Control'] = 'private, no-store'
    return response


BLOCK = 16 * 1024**2


def check_space(folder, remaining):
    """Leave space for SQLite and progress updates. This is not a reservation."""
    reserve = int(os.getenv('PB_UPLOAD_RESERVE_BYTES',64*1024**2))
    if reserve<0 or shutil.disk_usage(folder).free<remaining+reserve:
        raise HTTPException(507,'Insufficient private storage')


def maroon_enabled():
    return bool(os.getenv('PB_YOLOX') and os.getenv('PB_OCR') and os.getenv('PB_MAROON') == '1')


def black_enabled():
    return bool(os.getenv('PB_OCR') and os.getenv('PB_BLACK_GOLD') == '1')


def check_colour(colour, number):
    if colour == 'black' and len(number)==2 and black_enabled():
        return
    if colour == 'white':
        return
    if colour != 'maroon' or not (len(number)==2 or number in ('0','6','8','9')) or not maroon_enabled():
        raise HTTPException(422, 'Unsupported jersey colour or number')


def append_block(user, digest, number, reel, size, offset, data, colour='white'):
    """Single-host protocol. Empty requests probe or finalize after a lost response."""
    import fcntl
    import hashlib
    from combine import source_key
    identity = (user,digest,number,reel,size)
    if colour != 'white':
        identity += (colour,)
    key = hashlib.sha256(repr(identity).encode()).hexdigest()[:32]
    folder = root()/key
    folder.mkdir(mode=0o700, exist_ok=True)
    with (folder/'upload.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with database() as db:
            existing = db.execute('SELECT owner FROM jobs WHERE id=?',(key,)).fetchone()
        if existing:
            if existing['owner'] != user:
                raise HTTPException(404)
            return dict(id=key, offset=size)
        video = folder/'source.mp4'
        current = video.stat().st_size if video.exists() else 0
        if current != size and current % BLOCK:
            # A killed writer can leave an incomplete block.
            current -= current % BLOCK
            with video.open('r+b') as out:
                out.truncate(current)
        check_space(folder,size-current)
        if data and offset == current:
            if len(data) != min(BLOCK,size-current) or (not offset and data[4:8]!=b'ftyp'):
                raise HTTPException(400)
            with video.open('ab') as out:
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
            current += len(data)
        if current != size:
            return dict(offset=current)
        if source_key(video) != digest:
            video.unlink()
            raise HTTPException(422)
        if not accepting():
            raise HTTPException(503)
        with database() as db:
            db.execute("INSERT INTO jobs(id,owner,number,reel,colour,state) VALUES(?,?,?,?,?,'queued')",
                       (key,user,number,reel,colour))
        return dict(id=key, offset=size)


@app.post('/jobs/upload')
async def upload(request: Request, digest: str = Query(pattern='^[a-f0-9]{64}$'),
                 number: str = Query(pattern='^[0-9]{1,2}$'), reel: bool = True,
                 size: int = Query(ge=12), offset: int = Query(ge=0), colour: str = 'white', user=Depends(owner)):
    check_colour(colour, number)
    from starlette.concurrency import run_in_threadpool
    if not accepting():
        raise HTTPException(503)
    if size > int(os.getenv('PB_MAX_BYTES', 2**31)):
        raise HTTPException(413)
    from starlette.requests import ClientDisconnect
    data = bytearray()
    try:
        async for part in request.stream():
            if len(data)+len(part)>BLOCK:
                raise HTTPException(413)
            data.extend(part)
    except ClientDisconnect:
        raise HTTPException(499) from None
    return await run_in_threadpool(append_block,user,digest,number,reel,size,offset,data,colour)


@app.post('/jobs', status_code=202)
async def submit(request: Request, number: str = Query(pattern='^[0-9]{1,2}$'),
                 reel: bool = True, colour: str = 'white', user=Depends(owner)):
    check_colour(colour, number)
    if not accepting():
        raise HTTPException(503)
    key = uuid.uuid4().hex
    path = root()/key
    path.mkdir(mode=0o700)
    video = path/'source.mp4'
    try:
        with video.open('xb') as out:
            async for block in request.stream():
                if out.tell()+len(block) > int(os.getenv('PB_MAX_BYTES', 2**31)):
                    raise HTTPException(413)
                check_space(path,len(block))
                out.write(block)
        with video.open('rb') as src:
            if src.read(12)[4:8] != b'ftyp':
                raise HTTPException(415)
        if not accepting():
            raise HTTPException(503)
        with database() as db:
            db.execute("INSERT INTO jobs(id,owner,number,reel,colour,state) VALUES(?,?,?,?,?,'queued')",
                       (key,user,number,reel,colour))
    except BaseException:
        video.unlink(missing_ok=True)
        path.rmdir()
        raise
    return {'id':key}


def lookup(key, user):
    with database() as db:
        row = db.execute('SELECT * FROM jobs WHERE id=? AND owner=?',(key,user)).fetchone()
    if not row:
        raise HTTPException(404)
    return dict(row)


@app.get('/jobs/{key}')
def status(key: str, user=Depends(owner)):
    row = lookup(key,user)
    del row['owner']
    row['reel_available'] = (row['state']=='done' and
                             (root()/key/str(row['attempt'])/'review.mp4').is_file())
    return row


@app.post('/jobs/{key}/{action}')
def change(key: str, action: str, user=Depends(owner)):
    if action == 'retry' and not accepting():
        raise HTTPException(503)
    transition = {'cancel':("state='cancelled'", "state IN ('running','queued')"),
                  'retry':("state='queued',progress=0,error=NULL", "state IN ('failed','cancelled')")}
    if action not in transition:
        raise HTTPException(404)
    update, condition = transition[action]
    with database() as db:
        if not db.execute(f'UPDATE jobs SET {update} WHERE id=? AND owner=? AND {condition}',
                          (key,user)).rowcount:
            raise HTTPException(409)
    return status(key,user)


@app.get('/jobs/{key}/{name}')
def artifact(key: str, name: str, user=Depends(owner)):
    row = lookup(key,user)
    if row['state']!='done' or name not in ('studio.json','review.mp4','sources.json'):
        raise HTTPException(404)
    path = root()/key/str(row['attempt'])/name
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, headers={'Cache-Control':'private, no-store'})
