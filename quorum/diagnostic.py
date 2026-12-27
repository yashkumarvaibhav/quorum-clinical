"""Operator diagnostics. Never include caller-supplied field names or values."""

import sys
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Event, Thread


class InputIssue(ValueError):
    pass


def location(source, line, column, action):
    return f"{source}.csv, line {line}, column {column}: {action}"


def progress(message):
    print(message, file=sys.stderr, flush=True)


class Reporter:
    def __init__(self):
        self.seen = set()
        self.literal = set()
        self.matches = set()

    def warn(self, source, line, column, action):
        group = (source, column, action)
        if group not in self.seen:
            self.seen.add(group)
            progress(location(source, line, column, action))


reporter = ContextVar("reporter", default=None)


@contextmanager
def heartbeat():
    """Keep long server calls visible without printing connection details."""
    done = Event()

    def tick():
        elapsed = 0
        while not done.wait(10):
            elapsed += 10
            progress(f"  Load still running ({elapsed}s elapsed)")

    worker = Thread(target=tick, daemon=True)
    worker.start()
    try:
        yield
    finally:
        done.set()
        worker.join()
