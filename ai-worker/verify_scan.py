"""Exercise the entire decoder and checkpoint timeline without running models."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from broadcast import scan


def verify(source):
    samples = 0

    def observe(*args):
        nonlocal samples
        samples += 1
        return []

    with tempfile.TemporaryDirectory() as tmp, patch('broadcast.Detector'), \
            patch('broadcast.Numbers'), patch('broadcast.observe',observe), \
            patch('broadcast.camera',lambda *_: [0,0]):
        cache = Path(tmp)
        original = scan(source,None,None,cache=cache)
        assert samples == len(original['rows']) > 0
        print(original['frames'],'frames,',samples,'samples,',len(list(cache.glob('*.json'))),'blocks')
        samples = 0
        assert scan(source,None,None,cache=cache) == original
        assert samples == 0
        print('All blocks reused. No player inference performed.')


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
