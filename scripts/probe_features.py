"""M4 lead: dump HID feature reports from both dongle interfaces.

Classic Emotiv firmware exposes the key-relevant serial via a feature report, which
can differ from the HID descriptor serial. Also dumps the report descriptors.
"""
import sys
from pathlib import Path

import hid

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from emotiv_reader.hid_device import list_interfaces


def printable(b: bytes) -> str:
    return "".join(chr(x) if 32 <= x < 127 else "." for x in b)


def main():
    interfaces = list_interfaces()
    if not interfaces:
        print("No dongle found."); return 1
    for info in interfaces:
        print("=" * 70)
        print(f"iface {info.get('interface_number')}  product={info.get('product_string')!r}")
        d = hid.device()
        try:
            d.open_path(info["path"])
        except Exception as e:  # noqa: BLE001
            print(f"  open failed: {e}"); continue
        try:
            try:
                desc = d.get_report_descriptor()
                print(f"  report descriptor ({len(desc)} B): {bytes(desc).hex(' ')}")
            except Exception as e:  # noqa: BLE001
                print(f"  report descriptor: <unavailable: {e}>")
            for rid in range(0, 6):
                for length in (64, 32, 17):
                    try:
                        r = d.get_feature_report(rid, length)
                    except Exception:  # noqa: BLE001
                        r = None
                    if r:
                        rb = bytes(r)
                        if any(rb):
                            print(f"  feature[id={rid}, len={length}] = "
                                  f"{rb.hex(' ')}  | {printable(rb)}")
                        break
        finally:
            d.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
