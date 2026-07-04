"""M6 test: stream from a source through the Reader and report measured rate.

Run:  python scripts/stream_test.py                 # synthetic, 3 s
      python scripts/stream_test.py --seconds 5
      python scripts/stream_test.py --source hid     # real dongle (needs a valid key)
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from emotiv_reader.reader import Reader


def make_source(kind: str):
    if kind == "synthetic":
        from emotiv_reader.sources.replay_source import SyntheticSource
        return SyntheticSource()
    if kind == "hid":
        from emotiv_reader.sources.hid_source import HidSource
        return HidSource()          # no key yet -> values are noise
    raise SystemExit(f"unknown source {kind!r}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="synthetic", choices=["synthetic", "hid"])
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--lsl", action="store_true")
    args = ap.parse_args()

    reader = Reader(make_source(args.source), use_lsl=args.lsl)
    q = reader.subscribe()
    reader.start()

    first = None
    got = 0
    t_end = time.perf_counter() + args.seconds
    while time.perf_counter() < t_end:
        try:
            s = q.get(timeout=0.5)
        except Exception:  # noqa: BLE001
            continue
        got += 1
        if first is None:
            first = s
    reader.stop()

    print(f"source        : {args.source}")
    print(f"consumed      : {got} samples in ~{args.seconds:.0f}s "
          f"(~{got/args.seconds:.1f}/s; reader measured {reader.measured_rate:.1f}/s)")
    if first is not None:
        vals = first.values()
        print(f"channels ({len(vals)}): " +
              ", ".join(f"{n}={v}" for n, v in zip(config.CHANNELS, vals)))
    print("LSL outlet    :", "on" if args.lsl else "off")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
