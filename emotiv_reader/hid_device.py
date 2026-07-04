"""M2 — HID detection and connection for the Emotiv EPOC X dongle.

Enumerates the dongle (VID 0x1234 / PID 0xED02), selects the "EEG Signals" data
interface, opens it, and exposes the 16-char HID serial plus a blocking read of
32-byte encrypted reports. Decryption/parsing happen in later modules.
"""
from __future__ import annotations

import hid

from config import (
    DATA_PRODUCT_STRING,
    DATA_USAGE_PAGE,
    PRODUCT_ID,
    REPORT_SIZE,
    VENDOR_ID,
)


class DongleNotFound(RuntimeError):
    pass


def list_interfaces(vid: int = VENDOR_ID, pid: int = PRODUCT_ID) -> list[dict]:
    """All HID interfaces exposed by the dongle."""
    return [
        d for d in hid.enumerate()
        if d["vendor_id"] == vid and d["product_id"] == pid
    ]


def find_data_interface(vid: int = VENDOR_ID, pid: int = PRODUCT_ID) -> dict:
    """Pick the EEG data interface ("EEG Signals"), not the control interface."""
    interfaces = list_interfaces(vid, pid)
    if not interfaces:
        raise DongleNotFound(
            f"No Emotiv dongle (VID {vid:#06x}/PID {pid:#06x}). "
            "Plug in the USB dongle and close the official Emotiv app."
        )
    # Prefer an exact product-string match, then usage_page, else first interface.
    for d in interfaces:
        if d.get("product_string") == DATA_PRODUCT_STRING:
            return d
    for d in interfaces:
        if d.get("usage_page") == DATA_USAGE_PAGE:
            return d
    return interfaces[0]


class EmotivDongle:
    """Context-managed handle to the dongle's EEG data interface."""

    def __init__(self, path: bytes | None = None):
        self._info = None
        if path is None:
            self._info = find_data_interface()
            path = self._info["path"]
        self.path = path
        self._dev = hid.device()

    # -- lifecycle --
    def open(self) -> "EmotivDongle":
        self._dev.open_path(self.path)
        self._dev.set_nonblocking(False)
        return self

    def close(self) -> None:
        try:
            self._dev.close()
        except Exception:  # noqa: BLE001
            pass

    def __enter__(self) -> "EmotivDongle":
        return self.open()

    def __exit__(self, *exc) -> None:
        self.close()

    # -- info --
    @property
    def serial(self) -> str:
        try:
            s = self._dev.get_serial_number_string()
            if s:
                return s
        except Exception:  # noqa: BLE001
            pass
        return (self._info or {}).get("serial_number", "") or ""

    # -- io --
    def read(self, timeout_ms: int = 1000) -> bytes:
        """Return one report. hidapi may prepend a report-id byte; normalize to 32 bytes."""
        data = self._dev.read(REPORT_SIZE + 1, timeout_ms)
        if not data:
            return b""
        buf = bytes(data)
        if len(buf) == REPORT_SIZE + 1:   # leading report id -> drop it
            buf = buf[1:]
        return buf
