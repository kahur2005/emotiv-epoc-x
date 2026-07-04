"""M2 test / validation aid: open the dongle and hex-dump raw 32-byte reports.

Run:  python scripts/dump_raw.py            # 20 reports
      python scripts/dump_raw.py --count 200
(Decryption is added in Module 4; this shows the raw encrypted stream + timing.)
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from emotiv_reader.hid_device import DongleNotFound, EmotivDongle, find_data_interface


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=20, help="reports to read")
    ap.add_argument("--timeout", type=int, default=2000, help="per-read timeout (ms)")
    args = ap.parse_args()

    try:
        info = find_data_interface()
    except DongleNotFound as e:
        print(e)
        return 1

    print(f"Interface : {info.get('product_string')!r} (iface {info.get('interface_number')})")
    with EmotivDongle(info["path"]) as dev:
        print(f"Serial    : {dev.serial!r}")
        print(f"Reading {args.count} reports...\n")
        got = 0
        empties = 0
        t0 = time.perf_counter()
        while got < args.count:
            frame = dev.read(args.timeout)
            if not frame:
                empties += 1
                if empties > 5:
                    print("No data — is the headset on and paired to this dongle?")
                    break
                continue
            print(f"[{got:03d}] len={len(frame):2d}  " + frame.hex(" "))
            got += 1
        dt = time.perf_counter() - t0
        if got:
            print(f"\n{got} reports in {dt:.2f}s  ->  ~{got/dt:.1f} reports/s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
