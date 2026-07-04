"""M4 test: capture live frames, auto-detect the working key, show decrypted output.

Run:  python scripts/detect_key.py                 # capture 256 frames, auto-detect
      python scripts/detect_key.py --count 512
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import PRINTED_HEADSET_SERIAL
from emotiv_reader.crypto import Decryptor
from emotiv_reader.detect import detect_scheme
from emotiv_reader.hid_device import DongleNotFound, EmotivDongle, find_data_interface


def capture(count: int, timeout: int) -> tuple[str, list[bytes]]:
    info = find_data_interface()
    with EmotivDongle(info["path"]) as dev:
        serial = dev.serial
        frames, empties = [], 0
        while len(frames) < count:
            f = dev.read(timeout)
            if not f:
                empties += 1
                if empties > 5:
                    break
                continue
            if len(f) == 32:
                frames.append(f)
    return serial, frames


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=256)
    ap.add_argument("--timeout", type=int, default=2000)
    args = ap.parse_args()

    try:
        serial, frames = capture(args.count, args.timeout)
    except DongleNotFound as e:
        print(e)
        return 1

    print(f"Dongle serial : {serial!r}")
    print(f"Captured      : {len(frames)} frames\n")
    if len(frames) < 8:
        print("Not enough frames — is the headset powered on and paired?")
        return 1

    serials = [serial]
    if PRINTED_HEADSET_SERIAL and PRINTED_HEADSET_SERIAL not in serials:
        serials.append(PRINTED_HEADSET_SERIAL)

    results = detect_scheme(frames, serials)
    print(f"{'serial':18} {'edition':9} {'ctr_col':>7} {'step':>4} {'step_frac':>9} {'const':>5}")
    for r in results:
        print(f"{r.serial:18} {r.edition:9} {r.counter_col:7d} {r.step:4d} "
              f"{r.step_frac:9.3f} {r.const_cols:5d}")

    best = results[0]
    print()
    if best.confident:
        print(f"MATCH: serial={best.serial!r} edition={best.edition!r} "
              f"counter at byte {best.counter_col} (step {best.step}), "
              f"step_frac={best.step_frac:.3f}")
        print("\nFirst 12 decrypted frames (counter byte highlighted with []):")
        dec = Decryptor(best.key)
        for f in frames[:12]:
            p = dec.decrypt(f)
            parts = [f"[{b:3d}]" if i == best.counter_col else f"{b:02x}"
                     for i, b in enumerate(p)]
            print("  " + " ".join(parts))
    else:
        print(f"NO CONFIDENT MATCH (best step_frac={best.step_frac:.3f}).")
        print("The EPOC X likely uses a different key or frame format than EPOC/EPOC+.")
        print("Raw frames captured for offline analysis; see notes.")
    return 0 if best.confident else 2


if __name__ == "__main__":
    raise SystemExit(main())
