"""Test only in-memory responses, including corrupt and interrupted transfers."""
import io
import tempfile
from pathlib import Path
from unittest import TestCase
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from email.message import Message
from types import SimpleNamespace
from worker import download


class Transfer(TestCase):
    def test_private_download(self):
        key = Ed25519PrivateKey.generate()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for content in (b"bad file", b"0000ftyp", b"0000ftyp"+bytes(2048)):
                body=io.BytesIO(content)
                body.status=200
                body.headers=Message()
                body.headers['Content-Type']='video/mp4'
                opener=SimpleNamespace(open=lambda request,timeout:body)
                if len(content)<1024:
                    with self.assertRaises(ValueError):
                        download(key,"001",root,opener)
                    self.assertEqual(list(root.iterdir()),[])
                else:
                    download(key,"001",root,opener)
                    self.assertEqual((root/"001.mp4").read_bytes(),content)
