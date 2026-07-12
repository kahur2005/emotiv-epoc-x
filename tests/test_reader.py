"""M6 tests: reader thread streams synthetic samples at ~SAMPLE_RATE to subscribers."""
import sys
import time
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from emotiv_reader.reader import Reader
from emotiv_reader.sources.replay_source import SyntheticSource


def test_stream_rate_and_shape():
    reader = Reader(SyntheticSource())
    q = reader.subscribe()
    reader.start()
    samples = []
    t_end = time.perf_counter() + 2.0
    while time.perf_counter() < t_end:
        try:
            samples.append(q.get(timeout=0.5))
        except Exception:  # noqa: BLE001
            pass
    reader.stop()

    assert len(samples) > 0
    rate = len(samples) / 2.0
    assert 100 <= rate <= 160, f"rate {rate:.1f} not near {config.SAMPLE_RATE} Hz"
    s = samples[0]
    assert len(s.values()) == 14
    assert all(0 <= v <= 0xFFFF for v in s.values())
    assert 0 <= s.counter < 128


def test_multiple_subscribers_independent():
    reader = Reader(SyntheticSource())
    q1 = reader.subscribe()
    q2 = reader.subscribe()
    reader.start()
    time.sleep(1.0)
    reader.stop()
    assert not q1.empty() and not q2.empty()


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"  [ok] {name}")
    print("all reader tests passed")
