"""Validate a raw 16-byte AES key (e.g. from hook_cortex_key.py) against the live stream.

Captures frames from the dongle and scores each candidate key in recovered_key.hex (or a
key passed on the command line) with the same counter-oracle used for serial keys. A
confident match means that key correctly decrypts the EPOC X stream — plug it into the
runner (it is loaded automatically from recovered_key.hex).

Run:
  python scripts/try_recovered_key.py                       # score every key in recovered_key.hex
  python scripts/try_recovered_key.py --key <32-hex-chars>  # score one key
  python scripts/try_recovered_key.py --count 512
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from emotiv_reader.crypto import Decryptor
from emotiv_reader.detect import score_key
from emotiv_reader.hid_device import DongleNotFound, EmotivDongle, find_data_interface

KEY_FILE = Path(__file__).resolve().parent.parent / "recovered_key.hex"


def load_candidate_keys(cli_key: str | None) -> list[bytes]:
    if cli_key:
        return [bytes.fromhex(cli_key.strip())]
    if not KEY_FILE.exists():
        print(f"No {KEY_FILE.name} found. Run scripts/hook_cortex_key.py first, "
              "or pass --key <hex>.")
        return []
    keys = []
    for line in KEY_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if len(line) == 32:
            try:
                keys.append(bytes.fromhex(line))
            except ValueError:
                pass
    return keys


def capture(count: int, timeout: int) -> list[bytes]:
    info = find_data_interface()
    with EmotivDongle(info["path"]) as dev:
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
    return frames


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", help="single 32-hex-char AES-128 key to test")
    ap.add_argument("--count", type=int, default=256)
    ap.add_argument("--timeout", type=int, default=2000)
    args = ap.parse_args()

    candidates = load_candidate_keys(args.key)
    if not candidates:
        return 1

    try:
        frames = capture(args.count, args.timeout)
    except DongleNotFound as e:
        print(e)
        return 1
    if len(frames) < 8:
        print("Not enough frames — is the headset powered on and paired?")
        return 1
    print(f"Captured {len(frames)} frames; scoring {len(candidates)} key(s)\n")

    best_key, best_frac = None, 0.0
    for key in candidates:
        col, step, frac, const = score_key(frames, key)
        flag = "  <-- MATCH" if frac >= 0.80 else ""
        print(f"key={key.hex()}  ctr_col={col:2d} step={step} step_frac={frac:.3f} "
              f"const={const}{flag}")
        if frac > best_frac:
            best_key, best_frac = key, frac

    print()
    if best_key is not None and best_frac >= 0.80:
        print(f"CONFIDENT KEY: {best_key.hex()}  (step_frac={best_frac:.3f})")
        # Persist the winning key first so the runner auto-loads it.
        KEY_FILE.write_text(best_key.hex() + "\n", encoding="utf-8")
        print(f"Wrote winning key to {KEY_FILE.name}. Now run:")
        print("  python scripts/run.py --source hid --dashboard --csv session.csv")
        # Show a few decrypted frames as a sanity check.
        dec = Decryptor(best_key)
        print("\nFirst 8 decrypted frames:")
        for f in frames[:8]:
            print("  " + dec.decrypt(f).hex(" "))
        return 0
    print(f"No confident match (best step_frac={best_frac:.3f}). "
          "The captured key may be for a different cipher, or the frame layout differs.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
