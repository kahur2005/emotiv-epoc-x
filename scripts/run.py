"""Wire the full pipeline: source -> reader -> {CSV, dashboard, LSL}.

Examples:
  python scripts/run.py --source synthetic --dashboard
  python scripts/run.py --source synthetic --csv out.csv --seconds 10
  python scripts/run.py --source synthetic --dashboard --csv out.csv --lsl
  python scripts/run.py --source csv --csv-in out.csv --dashboard
  python scripts/run.py --source hid --dashboard          # real dongle (needs a recovered key)
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from emotiv_reader.csv_logger import CsvLogger
from emotiv_reader.reader import Reader


def make_source(args):
    if args.source == "synthetic":
        from emotiv_reader.sources.replay_source import SyntheticSource
        return SyntheticSource()
    if args.source == "csv":
        if not args.csv_in:
            raise SystemExit("--source csv requires --csv-in PATH")
        from emotiv_reader.sources.replay_source import CsvReplaySource
        return CsvReplaySource(args.csv_in)
    if args.source == "hid":
        from emotiv_reader.sources.hid_source import HidSource
        return HidSource()      # supply a Decryptor here once the EPOC X key is recovered
    raise SystemExit(f"unknown source {args.source!r}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Emotiv EPOC X raw-EEG pipeline")
    ap.add_argument("--source", default="synthetic", choices=["synthetic", "csv", "hid"])
    ap.add_argument("--csv-in", help="input CSV for --source csv")
    ap.add_argument("--csv", help="output CSV path to log to")
    ap.add_argument("--dashboard", action="store_true", help="show the live dashboard")
    ap.add_argument("--lsl", action="store_true", help="publish an LSL outlet")
    ap.add_argument("--seconds", type=float, default=10.0,
                    help="run duration when NOT using the dashboard")
    args = ap.parse_args()

    reader = Reader(make_source(args), use_lsl=args.lsl)

    logger = None
    if args.csv:
        logger = CsvLogger(reader, args.csv).start()

    if args.dashboard:
        from emotiv_reader.dashboard import run_dashboard
        code = run_dashboard(reader)   # blocks until window closed; starts the reader
        if logger:
            logger.stop()
            print(f"saved {logger.rows_written} rows to {args.csv}")
        return code

    # headless run
    reader.start()
    try:
        time.sleep(args.seconds)
    finally:
        reader.stop()
        if logger:
            logger.stop()
            print(f"saved {logger.rows_written} rows to {args.csv}")
    print(f"done: {reader.sample_count} samples, ~{reader.measured_rate:.1f}/s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
