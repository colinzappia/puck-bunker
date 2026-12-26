"""Local integration test with a private MP4. No remote service or inference."""
from pathlib import Path
import tempfile
import sys
import os
from fastapi.testclient import TestClient
from combine import source_key
from service import BLOCK, app, owner, root
from worker import claim


def verify(video):
    size = video.stat().st_size
    digest = source_key(video)
    with tempfile.TemporaryDirectory() as storage, video.open('rb') as src:
        os.environ.update(PB_PRIVATE=storage, PB_ACCEPT_JOBS='1', PB_DEVICE='cpu',
                          PB_REQUIRE_HEARTBEAT='0', PB_MAX_BYTES=str(size))
        app.dependency_overrides[owner] = lambda: 'local-test'
        with TestClient(app) as client:
            def send(offset, body=b''):
                r = client.post('/jobs/upload', params=dict(number='12', digest=digest,
                                size=size, offset=offset), content=body)
                r.raise_for_status()
                return r.json()

            assert send(0) == dict(offset=0)
            while block := src.read(BLOCK):
                row = send(src.tell()-len(block),block)
                assert row['offset'] == src.tell()
                if src.tell() == BLOCK and size > BLOCK:
                    assert claim() is None
                    assert send(0) == send(0,block) == row
            assert send(0) == row
            assert claim()['id'] == row['id'] and claim() is None
            assert source_key(root()/row['id']/'source.mp4') == digest
            print(size,'bytes verified, one queued job')


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
