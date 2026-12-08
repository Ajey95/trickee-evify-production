"""Explicit build-time acquisition only; verified immutable public input."""
import hashlib
from pathlib import Path
import sys
from urllib.request import urlopen

URL='https://github.com/evansiroky/timezone-boundary-builder/releases/download/2026f/timezones-with-oceans-1970.shapefile.zip'
SHA='1e9829c867229c1cbc9ebd20a3d77211e63e54e20376583b056f642802dcc3d3'


def acquire(path):
    size=0;h=hashlib.sha256()
    with urlopen(URL,timeout=60) as response,path.open('xb') as output:
        for block in iter(lambda:response.read(1024*1024),b''):
            size+=len(block)
            if size>77208520: raise ValueError('timezone_source_size_invalid')
            h.update(block);output.write(block)
    if size!=77208520 or h.hexdigest()!=SHA:
        path.unlink();raise ValueError('timezone_source_hash_invalid')

if __name__=='__main__': acquire(Path(sys.argv[1]))
