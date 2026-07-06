"""Wire the full pipeline: source -> reader -> {CSV, dashboard, LSL}.

Examples:
  python scripts/run.py --source synthetic --dashboard
  python scripts/run.py --source synthetic --csv out.csv --seconds 10
  python scripts/run.py --source synthetic --dashboard --csv out.csv --lsl
  python scripts/run.py --source csv --csv-in out.csv --dashboard
  python scripts/run.py --source hid --dashboard          # real dongle (needs a recovered key)
"""
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from emotiv_reader.csv_logger import CsvLogger
from emotiv_reader.reader import Reader

KEY_FILE = Path(__file__).resolve().parent.parent / "recovered_key.hex"


def load_recovered_key() -> bytes | None:
    """Auto-load the AES key for the hid source, in priority order:
    1. EMOTIV_KEY env var (32 hex chars),
    2. recovered_key.hex (first valid 32-hex-char line — written by hook_cortex_key.py
       / try_recovered_key.py).
    Returns None if no key is available (stream will be undecrypted noise).
    """
    env = os.environ.get("EMOTIV_KEY", "").strip()
    if len(env) == 32:
        try:
            return bytes.fromhex(env)
        except ValueError:
            print(f"[run] EMOTIV_KEY is not valid hex: {env!r}; ignoring.")
    if KEY_FILE.exists():
        for line in KEY_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if len(line) == 32:
                try:
                    return bytes.fromhex(line)
                except ValueError:
                    continue
    return None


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
        from emotiv_reader.crypto import Decryptor
        from emotiv_reader.sources.hid_source import HidSource
        key = load_recovered_key()
        if key is None:
            print("[run] No decryption key found (EMOTIV_KEY / recovered_key.hex). "
                  "Streaming RAW/undecrypted frames — values will be noise.")
            print("[run] Recover a key first:  python scripts/hook_cortex_key.py")
            return HidSource()
        print(f"[run] Using recovered AES key {key.hex()} — decrypting live stream.")
        return HidSource(Decryptor(key))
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
