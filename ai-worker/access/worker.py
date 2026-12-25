"""Fetch the private pilot clips with an ephemeral in-memory signing key."""
import base64
import json
import os
from pathlib import Path
import ssl
import sys
import time
import urllib.request
from urllib.error import HTTPError
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

URL = "https://bwexpvzstgkllkjaitzy.supabase.co/functions/v1/pb-pilot-reader"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download(key, clip, destination, opener):
    stamp = str(int(time.time()))
    message = f"pb-pilot-reader/v1\n{clip}\n{stamp}".encode()
    signature = base64.b64encode(key.sign(message)).decode()
    request = urllib.request.Request(URL, method="POST", data=b"", headers={
        "X-Clip":clip,"X-Time":stamp,"X-Signature":signature})
    path = destination / (clip+".mp4")
    with opener.open(request, timeout=90) as response:
        if response.status != 200 or response.headers.get_content_type() != 'video/mp4':
            raise ValueError("Unexpected response")
        tmp = path.with_suffix(".part")
        try:
            with tmp.open("xb") as file:
                while chunk := response.read(262144):
                    if file.tell()+len(chunk)>64*1024*1024:
                        raise ValueError("Unexpected size")
                    if file.tell()==0 and chunk[4:8]!=b'ftyp':
                        raise ValueError("Invalid MP4")
                    file.write(chunk)
            if tmp.stat().st_size < 1024:
                raise ValueError("Empty clip")
            tmp.rename(path)
        finally:
            tmp.unlink(missing_ok=True)
    print(clip, path.stat().st_size, flush=True)


def main(folder):
    os.umask(0o077)
    folder = Path(folder).resolve()
    if folder.is_relative_to(Path(__file__).resolve().parents[2]):
        sys.exit("Use a new private folder outside the checkout")
    folder.mkdir(mode=0o700, exist_ok=False)
    key = Ed25519PrivateKey.generate()
    expires = int(time.time()) + 720
    print(json.dumps(dict(publicKey=base64.b64encode(key.public_key().public_bytes_raw()).decode(),
                          expires=expires)), flush=True)
    input("Deploy the short-lived public configuration and press Enter. ")
    opener = urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    for i in range(1,12):
        for attempt in range(3):
            if time.time()>=expires: sys.exit("Window closed")
            try:
                download(key, f"{i:03d}", folder, opener)
                break
            except HTTPError as e:
                print("HTTP", e.code, flush=True)
                if e.code<500 or attempt==2: sys.exit(1)
            except (OSError,ValueError) as e:
                print(type(e).__name__, flush=True)
                if attempt==2: sys.exit(1)
            time.sleep(2**attempt)

if __name__=="__main__":
    main(sys.argv[1])
