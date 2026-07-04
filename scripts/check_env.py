"""M1 environment check: verify deps import and the Emotiv dongle (VID 0x124B) is visible.

Run:  python scripts/check_env.py
"""
import importlib
import sys

EMOTIV_VID = 0x1234   # EPOC X dongle (older EPOC/EPOC+ used 0x124B)

REQUIRED = ["hid", "Crypto", "numpy", "pandas", "pyqtgraph", "PyQt6"]
OPTIONAL = ["pylsl"]


def check_imports():
    ok = True
    for mod in REQUIRED:
        try:
            importlib.import_module(mod)
            print(f"  [ok]   {mod}")
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"  [FAIL] {mod}: {e}")
    for mod in OPTIONAL:
        try:
            importlib.import_module(mod)
            print(f"  [ok]   {mod} (optional)")
        except Exception:  # noqa: BLE001
            print(f"  [--]   {mod} (optional, not installed)")
    return ok


def check_device():
    import hid

    devices = [d for d in hid.enumerate() if d["vendor_id"] == EMOTIV_VID]
    if not devices:
        print(f"  No device with VID {EMOTIV_VID:#06x} found.")
        print("  Plug in the EPOC X USB dongle and close the official Emotiv app.")
        return False
    for d in devices:
        print(
            f"  Found VID={d['vendor_id']:#06x} PID={d['product_id']:#06x} "
            f"iface={d.get('interface_number')} "
            f"product={d.get('product_string')!r} serial={d.get('serial_number')!r}"
        )
    return True


if __name__ == "__main__":
    print("== dependency imports ==")
    imports_ok = check_imports()
    print("\n== Emotiv dongle detection ==")
    device_ok = check_device()
    print()
    if imports_ok and device_ok:
        print("Environment OK.")
    elif imports_ok:
        print("Deps OK; device not detected (fine if hardware not connected yet).")
        sys.exit(0)
    else:
        print("Missing dependencies. Run: pip install -r requirements.txt")
        sys.exit(1)
