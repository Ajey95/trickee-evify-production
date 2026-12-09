"""Prepare long-lived immutable serving objects before accepting decisions."""

import gc
from threading import Lock

_ready = False
_lock = Lock()


def prepare_memory():
    global _ready
    with _lock:
        # A new lifespan must retire unreachable contexts before traffic, even
        # when this process has already prepared its stable model/index heap.
        gc.collect()
        if not _ready:
            # Torch/index/schema objects are long-lived. A traced generation2
            # scan paused concurrent decisions for 321ms; collect/freeze this
            # stable heap during readiness, while request objects remain GC-managed.
            gc.freeze()
            _ready = True
