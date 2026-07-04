"""M4 forensics: characterize the RAW (still-encrypted) stream to guide key recovery.

Captures many frames and reports, per byte position: distinct-value count and whether
it behaves like a cleartext counter; plus 16-byte ECB block-repetition stats. This tells
us if any header is unencrypted and whether the cipher is ECB with a 16-byte block.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from emotiv_reader.hid_device import DongleNotFound, EmotivDongle, find_data_interface


def capture(count, timeout):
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


def counter_frac(col):
    d = np.diff(col.astype(int))
    best = 0.0
    for step in (1, 2):
        m = (d == step) | (d == step - 128) | (d == step - 256)
        best = max(best, float(np.mean(m)) if d.size else 0.0)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=1024)
    ap.add_argument("--timeout", type=int, default=2000)
    args = ap.parse_args()

    try:
        serial, frames = capture(args.count, args.timeout)
    except DongleNotFound as e:
        print(e); return 1
    print(f"serial={serial!r}  frames={len(frames)}\n")
    if len(frames) < 16:
        print("not enough frames"); return 1

    mat = np.array([list(f) for f in frames], dtype=int)  # [n,32]

    print("per-byte-position stats on RAW stream:")
    print(f"{'pos':>3} {'distinct':>8} {'min':>4} {'max':>4} {'ctr_frac':>8}")
    for j in range(32):
        col = mat[:, j]
        print(f"{j:3d} {len(set(col.tolist())):8d} {col.min():4d} {col.max():4d} {counter_frac(col):8.3f}")

    # 16-byte block repetition (ECB signature)
    def block_stats(offset):
        blocks = [bytes(f[offset:offset + 16]) for f in frames]
        c = Counter(blocks)
        uniq = len(c)
        top = c.most_common(3)
        return uniq, top

    print("\n16-byte block repetition (fewer unique = ECB with constant plaintext blocks):")
    for off in (0, 16):
        uniq, top = block_stats(off)
        print(f"  offset {off:2d}: {uniq} unique / {len(frames)} frames; "
              f"top block seen {top[0][1]}x")

    # whole-frame duplicates
    fc = Counter(bytes(f) for f in frames)
    print(f"\nwhole 32-byte frame: {len(fc)} unique / {len(frames)}; "
          f"most common seen {fc.most_common(1)[0][1]}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
