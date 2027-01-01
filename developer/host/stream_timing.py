"""Opt-in timing for the diagnostic client's single-threaded Ring reader.

No USB setup, frame storage or automatic retries. Attach before constructing
the frame iterator and exit after stop. Use a fresh instance for each run.
"""
from collections import Counter, deque
from contextlib import contextmanager, ExitStack
from time import monotonic_ns
from unittest.mock import patch


class StreamTiming:
    def __init__(self, clock=monotonic_ns):
        self.clock = clock
        self.origin = self.clock()
        self.count = Counter()
        self.worst = Counter()
        self.slow = deque(maxlen=32)
        self.recent = deque(maxlen=96)
        self.before_gap = []
        self.previous = None
        self.last_frame = None

    def _us(self):
        return (self.clock() - self.origin) // 1000

    def _record(self, kind, start, duration):
        item = (kind, self.previous, start, duration)
        self.count[kind] += 1
        self.worst[kind] = max(self.worst[kind], duration)
        self.recent.append(item)
        if duration >= 40_000:
            self.slow.append(item)

    def _timed(self, kind, fn):
        def run(*args, **kwargs):
            start = self._us()
            try:
                return fn(*args, **kwargs)
            finally:
                self._record(kind, start, self._us() - start)
        return run

    @contextmanager
    def watch(self, camera):
        """Instrument this client only. Do not double-count 512-byte header reads."""
        ring = camera.source.ring
        reader = ring.tr.read
        payload = self._timed("payload", reader)

        def read(addr, n, *args, **kwargs):
            call = reader if addr == ring.addr else payload
            return call(addr, n, *args, **kwargs)

        with ExitStack() as stack:
            for obj, name, kind in ((camera, "sample", "ram"), (camera, "heartbeat", "heartbeat"),
                                    (ring, "hdr", "header")):
                stack.enter_context(patch.object(obj, name, self._timed(kind, getattr(obj, name))))
            stack.enter_context(patch.object(ring.tr, "read", read))
            yield self

    def next_frame(self, frames):
        """Measure the consumer interval separately from the wait inside the reader."""
        start = self._us()
        if self.last_frame is not None:
            self._record("consumer", self.last_frame, start - self.last_frame)
        try:
            frame = next(frames)
        finally:
            end = self._us()
            self._record("reader", start, end - start)
        self.last_frame = end
        seq = int(frame.seq)
        self.recent.append(("frame", seq, end, 0))
        if self.previous is not None and seq != self.previous + 1 and not self.before_gap:
            self.before_gap = list(self.recent)
        self.previous = seq
        return frame

    def report(self):
        return dict(count=dict(self.count), max_us=dict(self.worst), slow=list(self.slow),
                    before_gap=self.before_gap, tail=list(self.recent))


class GapWindow:
    """Optional, bounded observation after a forward jump in a short session.

    Call after transport, frame integrity and camera checks, which take priority.
    Once a gap occurs continuity stays failed, even if delivery resumes.
    """
    def __init__(self):
        self.previous = None
        self.gap = None
        self.following = 0

    def observe(self, seq, ms):
        """Return True when the reader should stop. Check expired() between calls too."""
        if self.previous is not None and seq != self.previous + 1:
            if seq <= self.previous or self.gap is not None:
                raise ValueError("Non-increasing sequence or second gap")
            self.gap = (self.previous, seq, ms)
        elif self.gap is not None:
            self.following += 1
        self.previous = seq
        return self.expired(ms)

    def expired(self, ms):
        return self.gap is not None and (self.following >= 3 or ms - self.gap[2] >= 500)
