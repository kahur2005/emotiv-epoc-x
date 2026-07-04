"""M4 lead test: try the 16-byte HID feature payload (and transforms) as the AES key."""
import sys
from pathlib import Path

import hid

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from emotiv_reader.detect import score_key
from emotiv_reader.hid_device import find_data_interface


def main():
    info = find_data_interface()
    d = hid.device()
    d.open_path(info["path"])
    d.set_nonblocking(False)

    feat = bytes(d.get_feature_report(0, 64))
    print(f"feature[0] raw ({len(feat)} B): {feat.hex(' ')}")
    payload = feat[1:17]          # strip report-id byte -> 16-byte payload
    print(f"16-byte payload        : {payload.hex(' ')}\n")

    frames = []
    while len(frames) < 512:
        f = d.read(33, 2000)
        if not f:
            break
        fb = bytes(f)
        if len(fb) == 33:
            fb = fb[1:]
        if len(fb) == 32:
            frames.append(fb)
    d.close()
    print(f"captured {len(frames)} frames\n")
    if len(frames) < 16:
        print("not enough frames"); return 1

    candidates = {
        "payload": payload,
        "payload_reversed": payload[::-1],
        "payload_last16_of_feat": feat[-16:],
        "payload_bytes2_18": feat[2:18] if len(feat) >= 18 else payload,
    }
    print(f"{'candidate':24} {'ctr_col':>7} {'step':>4} {'step_frac':>9} {'const':>5}")
    best = None
    for name, key in candidates.items():
        if len(key) != 16:
            continue
        col, step, frac, const = score_key(frames, key)
        print(f"{name:24} {col:7d} {step:4d} {frac:9.3f} {const:5d}")
        if best is None or frac > best[1]:
            best = (name, frac, key)
    print()
    if best and best[1] >= 0.80:
        print(f"LIKELY KEY via '{best[0]}' (step_frac={best[1]:.3f}): {best[2].hex(' ')}")
    else:
        print(f"No confident match (best {best[1]:.3f} via {best[0]}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
