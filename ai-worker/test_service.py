import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

from service import app, owner, root
from worker import claim, process
from rink import trajectory


class Engine(unittest.TestCase):
    @patch('service.BLOCK',16)
    @patch.dict(os.environ,PB_UPLOAD_RESERVE_BYTES='100')
    def test_space_check_preserves_partial_upload_and_completed_probe(self):
        from types import SimpleNamespace
        from combine import source_key
        app.dependency_overrides[owner] = lambda:'A'
        data = b'1234ftyp'+bytes(20)
        src = root()/'fixture.mp4'
        src.write_bytes(data)
        url = '/jobs/upload?number=19&size=28&digest='+source_key(src)+'&offset='
        def send(offset,body=b''):
            return self.client.post(url+str(offset),content=body)
        with patch('service.shutil.disk_usage',return_value=SimpleNamespace(free=127)):
            self.assertEqual(send(0).status_code,507)
            self.assertEqual(self.client.post('/jobs?number=19',content=data).status_code,507)
        self.assertEqual(send(0,data[:16]).json(),{'offset':16})
        with patch('service.shutil.disk_usage',return_value=SimpleNamespace(free=111)):
            self.assertEqual(send(16,data[16:]).status_code,507)
            self.assertIsNone(claim())
        self.assertEqual(send(0).json(),{'offset':16})
        job = send(16,data[16:]).json()
        with patch('service.shutil.disk_usage',return_value=SimpleNamespace(free=0)):
            self.assertEqual(send(0).json(),job)
            self.assertEqual(self.client.get('/jobs/'+job['id']).status_code,200)
        self.assertEqual(claim()['id'],job['id'])
        self.assertIsNone(claim())

    @patch('service.BLOCK', 16)
    def test_resume(self):
        from combine import source_key
        src = root()/'fixture.mp4'
        data = b'1234ftyp'+bytes(20)
        src.write_bytes(data)
        url = '/jobs/upload?number=12&size=28&digest='+source_key(src)+'&offset='
        send = lambda offset, body=b'': self.client.post(url+str(offset),content=body)
        self.assertEqual(send(0).status_code,401)
        app.dependency_overrides[owner] = lambda:'A'
        self.assertEqual(send(0,data).status_code,413)
        self.assertEqual(send(0,data[:16]).json(),{'offset':16})
        self.assertEqual(send(0,data[:16]).json(),{'offset':16})
        app.dependency_overrides[owner] = lambda:'B'
        self.assertEqual(send(0).json(),{'offset':0})
        app.dependency_overrides[owner] = lambda:'A'
        self.assertEqual(send(16,b'x'*12).status_code,422)
        self.assertIsNone(claim())
        self.assertEqual(send(0).json(),{'offset':0})
        send(0,data[:16])
        row = send(16,data[16:]).json()
        self.assertEqual(send(0).json(),row)
        self.assertEqual(claim()['id'],row['id'])
        self.assertIsNone(claim())

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.dict(os.environ,PB_ACCEPT_JOBS='1',PB_PRIVATE=tmp.name,PB_USD_HOUR='1'))
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.clear)

    def test_recorded_cost_migration(self):
        import sqlite3
        from contextlib import closing
        from service import database
        with closing(sqlite3.connect(root()/'jobs.db')) as db, db:
            db.execute('CREATE TABLE jobs(id TEXT PRIMARY KEY, cost REAL)')
            db.execute("INSERT INTO jobs VALUES ('old',.42)")
        for _ in range(2):
            with database() as db:
                row = db.execute("SELECT * FROM jobs WHERE id='old'").fetchone()
                self.assertEqual(row['colour'],'white')
                self.assertEqual(row['recorded_cost'],.42)

    def test_team_binding(self):
        app.dependency_overrides[owner] = lambda:'A'
        src = root()/'fixture.mp4'
        data = b'1234ftyp'+bytes(20)
        src.write_bytes(data)
        from combine import source_key
        url = '/jobs/upload?size=28&offset=0&digest='+source_key(src)
        submit = lambda query: self.client.post(url+query,content=data)
        with patch.dict(os.environ,PB_MAROON='0'):
            self.assertEqual(submit('&number=9&colour=maroon').status_code,422)
        with patch.dict(os.environ,PB_MAROON='1',PB_YOLOX='model',PB_OCR='ocr'):
            self.assertEqual(submit('&number=1&colour=maroon').status_code,422)
            self.assertEqual(submit('&number=9&colour=blue').status_code,422)
            a = submit('&number=9').json()['id']
            self.assertEqual(a,submit('&number=9&colour=white').json()['id'])
            b = submit('&number=9&colour=maroon').json()['id']
            self.assertNotEqual(a,b)
            self.assertEqual(claim()['colour'],'white')
            self.assertEqual(claim()['colour'],'maroon')
            self.assertEqual(self.client.get('/jobs').json()['jobs'][0]['colour'],'maroon')
            self.assertEqual(submit('&number=19&colour=maroon').status_code,200)

    def test_reel_context(self):
        from reel import review_ranges
        result = dict(method='broadcast_maroon_v1', frames=100, fps=30, cut_frames=[60],
                      points=[dict(frame=f) for f in [1,10,37]])
        self.assertEqual(review_ranges(result),[[0,60]])
        result['points'] = [dict(frame=65)]
        self.assertEqual(review_ranges(result),[[60,96]])

    def test_adjacent_camera_shots(self):
        from reel import review_ranges, reel_segments
        from combine import opportunities
        result = dict(method='broadcast_white_v2',frames=20,fps=10,cut_frames=[10],
                      points=[dict(frame=f) for f in [8,11]])
        self.assertEqual(review_ranges(result),[[0,10],[10,20]])
        windows = [dict(start_frame=i,end_frame=i,samples=1) for i in (8,11)]
        self.assertEqual(len(opportunities(windows,10,[10])),2)
        with self.assertRaises(ValueError):
            opportunities([dict(start_frame=8,end_frame=11,samples=4)],10,[10])
        frames = [dict(reel_frame=i,source_frame=f,marked=f in (8,11,30))
                  for i,f in enumerate([8,9,10,11,30])]
        sections = reel_segments(frames,[10],10)
        self.assertEqual([s['marked_frames'] for s in sections],[1,1,1])
        self.assertEqual(sections[1]['source_start_s'],1)
        self.assertEqual(sections[1]['reel_stop_s'],.4)
        self.assertEqual(sections[2]['source_stop'],31)

    def test_private_job(self):
        self.assertEqual(self.client.get('/jobs/x').status_code,401)
        app.dependency_overrides[owner] = lambda:'A'
        self.assertEqual(self.client.post('/jobs?number=19',content=b'bad').status_code,415)
        src = root()/'fixture.mp4'
        writer = cv2.VideoWriter(str(src),cv2.VideoWriter_fourcc(*'mp4v'),10,(160,120))
        for i in range(10):
            writer.write(np.full((120,160,3),i*20,np.uint8))
        writer.release()
        key = self.client.post('/jobs?number=19',content=src.read_bytes()).json()['id']
        url = '/jobs/'+key
        self.assertEqual(self.client.post(url+'/cancel').json()['state'],'cancelled')
        self.assertIsNone(claim())
        self.client.post(url+'/retry')
        process(claim(),[sys.executable,'-c','raise SystemExit(1)'])
        self.assertEqual(self.client.get(url).json()['state'],'failed')
        self.client.post(url+'/retry')
        row = claim()
        self.assertIsNone(claim())
        folder = root()/key/'2'
        # Separate subprocess executes the real renderer with fixture detections.
        code = """
from pipeline import *
from unittest.mock import patch
folder=Path(sys.argv[1])
os.environ['PB_YOLO']=str(folder.parent/'source.mp4')
result=dict(video='source.mp4',size=(folder.parent/'source.mp4').stat().st_size,
 width=160,height=120,frames=10,stride=1,fps=10,method='white_blue_v1',number='19',
 points=[dict(frame=i,box=[.1,.1,.4,.7]) for i in [1,2,6]])
with patch('pipeline.review_game',return_value=result):
    pipeline(folder,'19',True)
"""
        process(row,[sys.executable,'-c',code,str(folder)])
        status = self.client.get(url).json()
        self.assertEqual(status['state'],'done',(folder/'worker.log').read_text())
        self.assertGreater(status['cost'],0)
        self.assertAlmostEqual(status['cost'],status['seconds']/3600)
        self.assertEqual(status['recorded_cost'],status['cost'])
        self.assertEqual(self.client.get(url+'/review.mp4').content[4:8],b'ftyp')
        mapping = self.client.get(url+'/sources.json').json()['frames']
        self.assertEqual([m['source_frame'] for m in mapping],[1,2,6])
        app.dependency_overrides[owner] = lambda:'B'
        self.assertEqual(self.client.get(url+'/review.mp4').status_code,404)
        self.assertEqual(self.client.get(url).status_code,404)

    def test_zones(self):
        landmarks = [((x,y),(60*x,30*y)) for x in (0,.5,1) for y in (0,1)]
        points = [dict(frame=i,track_id=1,x=x,box=[0,0,1,.5])
                  for i,x in enumerate([.3,.4,.5,.8])]
        rows = list(trajectory(dict(points=points),{str(i):landmarks for i in (0,1,3)},(20,40)))
        self.assertTrue(rows[1]['zone_transition'])
        self.assertAlmostEqual(rows[1]['displacement_m'],6)
        self.assertNotIn('displacement_m',rows[2])

    def test_team_and_context(self):
        from identity import classify
        from rink import knee_angles, context
        self.assertEqual(classify((.4,.1,.2)), 'white_blue')
        self.assertEqual(classify((.03,.01,.7)), 'dark')
        self.assertEqual(classify((.3,.01,.3)), 'unknown')
        landmarks = [((x,y),(60*x,30*y)) for x in (0,.5,1) for y in (0,1)]
        row = context(landmarks,(.5,.5),[(.6,.5)],[(.5,.55,.9),(.4,.4,.6)])
        self.assertAlmostEqual(row['nearest_detected_opponent_m'],6)
        self.assertNotIn('puck_distance_m',row)
        self.assertEqual(context([], (.5,.5),[],[]),{})
        pose = [[0,0,0]]*17
        pose[11],pose[13],pose[15] = (0,1,.9),(0,0,.9),(1,0,.9)
        self.assertEqual(knee_angles(pose),{'left':90})

    def test_running_cancel(self):
        app.dependency_overrides[owner] = lambda:'A'
        key = self.client.post('/jobs?number=19',content=b'0000ftypXXXX').json()['id']
        row = claim()
        url = '/jobs/'+key
        self.client.post(url+'/cancel')
        with patch('worker.subprocess.Popen') as launch:
            process(row)
            launch.assert_not_called()
        saved = self.client.get(url).json()
        self.assertEqual(saved['seconds'],0)
        self.assertEqual(saved['cost'],0)
        self.assertIsNone(saved['started'])
        self.assertEqual(self.client.get(url).json()['state'],'cancelled')
        self.assertEqual(self.client.post(url+'/retry').json()['state'],'queued')

    def test_retry_before_worker_launch(self):
        app.dependency_overrides[owner] = lambda:'A'
        key = self.client.post('/jobs?number=19',content=b'0000ftypXXXX').json()['id']
        job = claim()
        url = '/jobs/'+key
        self.client.post(url+'/cancel')
        self.assertEqual(self.client.post(url+'/retry').json()['state'],'queued')
        self.assertIsNotNone(self.client.get('/jobs').json()['jobs'][0]['started'])
        self.assertIsNone(claim())
        with patch('worker.subprocess.Popen') as launch:
            process(job)
            launch.assert_not_called()
        retry = claim()
        self.assertEqual(retry['attempt'],2)
        process(retry,[sys.executable,'-c','pass'])
        saved = self.client.get(url).json()
        self.assertGreater(saved['seconds'],0)
        self.assertAlmostEqual(saved['cost'],saved['seconds']/3600)

    def test_cancel_during_processing(self):
        app.dependency_overrides[owner] = lambda:'A'
        key = self.client.post('/jobs?number=19',content=b'0000ftypXXXX').json()['id']
        url = '/jobs/'+key
        job = claim()
        def cancel():
            self.assertEqual(self.client.post(url+'/cancel').json()['state'],'cancelled')
        with patch('worker.heartbeat',side_effect=cancel) as beat:
            process(job,[sys.executable,'-c','import time;time.sleep(10)'])
            beat.assert_called_once()
        saved = self.client.get(url).json()
        self.assertEqual(saved['state'],'cancelled')
        self.assertIsNone(saved['started'])
        self.assertGreater(saved['seconds'],0)
        self.assertAlmostEqual(saved['cost'],saved['seconds']/3600)
        self.assertEqual(self.client.get(url+'/studio.json').status_code,404)

    def test_recovery(self):
        from worker import recover_interrupted, hourly_rate
        app.dependency_overrides[owner] = lambda:'A'
        key = self.client.post('/jobs?number=19',content=b'0000ftypXXXX').json()['id']
        url = '/jobs/'+key
        self.assertEqual(claim()['attempt'],1)
        from service import database
        with database() as db:
            db.execute("UPDATE jobs SET recorded_cost=.25,seconds=900 WHERE id=?",(key,))
        recover_interrupted()
        row = self.client.get(url).json()
        self.assertEqual(row['state'],'failed')
        self.assertIsNone(row['cost'])
        self.assertEqual(row['recorded_cost'],.25)
        self.assertFalse(row['reel_available'])
        self.client.post(url+'/retry')
        job = claim()
        self.assertEqual(job['attempt'],2)
        process(job,[sys.executable,'-c','pass'])
        self.assertIsNone(self.client.get(url).json()['cost'])
        saved = self.client.get('/jobs').json()['jobs'][0]
        self.assertGreater(saved['recorded_cost'],.25)
        self.assertAlmostEqual(saved['recorded_cost'],saved['seconds']/3600)
        with patch.dict(os.environ,PB_USD_HOUR='nan'):
            with self.assertRaises(ValueError):
                hourly_rate()


    def test_closed_tenant(self):
        from unittest.mock import AsyncMock
        import httpx
        admin=dict(id='admin',email='admin@example.test',email_confirmed_at='verified')
        headers={'Authorization':'Bearer fixture'}
        with patch.dict(os.environ,SUPABASE_KEY='test',STUDIO_ADMIN_EMAILS=''), patch(
                'service.httpx.AsyncClient.get',new_callable=AsyncMock) as get:
            for closed,account,status in [(False,admin,403),(True,dict(admin,is_anonymous=True),401),
                    (True,dict(admin,email_confirmed_at=None),401),(True,admin,200)]:
                get.side_effect=[httpx.Response(200,json=account),
                    httpx.Response(200,json=dict(disable_signup=closed,external=dict(email=True)))]
                self.assertEqual(self.client.get('/jobs',headers=headers).status_code,status)

    def test_history_and_pause(self):
        app.dependency_overrides[owner]=lambda:'A'
        key=self.client.post('/jobs?number=12',content=b'0000ftyp0000').json()['id']
        self.assertEqual([r['id'] for r in self.client.get('/jobs').json()['jobs']],[key])
        app.dependency_overrides[owner]=lambda:'B'
        self.assertEqual(self.client.get('/jobs').json()['jobs'],[])
        with patch.dict(os.environ,PB_DEVICE='cuda',PB_ALLOW_GPU='0'):
            self.assertIsNone(claim())
            self.assertEqual(self.client.post('/jobs?number=12',content=b'0000ftyp').status_code,503)

    def test_private_origin_and_worker_readiness(self):
        from worker import heartbeat
        headers = {'Origin':'https://www.puckbunker.com',
                   'Access-Control-Request-Method':'POST',
                   'Access-Control-Request-Headers':'authorization,content-type'}
        preflight = self.client.options('/jobs',headers=headers)
        self.assertEqual(preflight.headers['access-control-allow-origin'],headers['Origin'])
        headers['Origin']='https://other.example'
        self.assertEqual(self.client.options('/jobs',headers=headers).status_code,400)
        app.dependency_overrides[owner]=lambda:'test'
        with patch.dict(os.environ,PB_REQUIRE_HEARTBEAT='1'):
            self.assertFalse(self.client.get('/jobs').json()['enabled'])
            self.assertEqual(self.client.post('/jobs?number=12',content=b'0000ftyp').status_code,503)
            heartbeat()
            self.assertTrue(self.client.get('/jobs').json()['enabled'])
            os.utime(root()/'consumer.ready',(1,1))
            self.assertFalse(self.client.get('/jobs').json()['enabled'])
