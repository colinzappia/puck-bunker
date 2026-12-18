from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
from unittest import TestCase
from unittest.mock import patch

from local_review import server


class LocalReview(TestCase):
    def test_private_single_upload(self):
        with TemporaryDirectory() as d:
            folder=Path(d)/'private'
            http,url=server(folder,dict(number='19'),limit=10)
            self.assertEqual(http.server_address[0],'127.0.0.1')
            thread=threading.Thread(target=http.serve_forever)
            thread.start()
            def request(path,data=None,token=True,**extra):
                headers={'X-File-Name':'game.mp4'}
                if token:
                    headers['Authorization']='Bearer '+url.split('#')[1]
                conn=HTTPConnection(*http.server_address,timeout=4)
                conn.request('GET' if data is None else 'POST',path,data,{**headers,**extra})
                response=conn.getresponse()
                result=response.status,response.read()
                conn.close()
                return result
            def process(source,output,**kwargs):
                self.assertEqual(source.read_bytes(),b'game')
                output.mkdir()
                (output/'studio.json').write_text('{}')
                return dict(points=[],review_groups=[])
            try:
                self.assertEqual(request('/status',token=False)[0],403)
                self.assertEqual(request('/status',Host='test.invalid')[0],403)
                self.assertEqual(request('/game',b'a',Origin='https://test.invalid')[0],403)
                self.assertEqual(request('/game',b'a',**{'X-File-Name':'..%2Fs.mp4'})[0],400)
                self.assertEqual(request('/game',b'a'*11)[0],400)
                self.assertEqual(request('/studio.json')[0],404)
                with patch('local_review.review_game',side_effect=process):
                    self.assertEqual(request('/game',b'game')[0],202)
                    for _ in range(80):
                        status=json.loads(request('/status')[1])['status']
                        if status=='complete':
                            break
                        time.sleep(.02)
                    self.assertEqual(status,'complete')
                self.assertEqual(request('/game',b'game')[0],409)
                self.assertEqual(request('/studio.json'),(200,b'{}'))
                self.assertEqual(request('/studio.json',token=False)[0],403)
                self.assertEqual(request('/game.mp4')[0],404)
                self.assertEqual(request('/review.mp4')[0],404)
            finally:
                http.shutdown()
                thread.join()
                http.server_close()
