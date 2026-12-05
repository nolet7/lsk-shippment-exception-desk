"""Bounded, process-local status board keyed by the full shipment revision."""
from collections import OrderedDict
from threading import Lock

_lock = Lock()
_runs = OrderedDict()


def begin(revision, domains):
    run = dict.fromkeys(domains, "Selected")
    with _lock:
        _runs[revision] = run
        _runs.move_to_end(revision)
        if len(_runs) > 256:
            _runs.popitem(last=False)
    return run


def mark(run, domain, state):
    with _lock:
        run[domain] = state


def latest(revision):
    with _lock:
        return dict(_runs.get(revision, {}))
