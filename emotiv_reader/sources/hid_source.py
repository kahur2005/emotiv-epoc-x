"""Real-device source: HID dongle -> decrypt -> parse.

Requires a working Decryptor. The EPOC X key is not yet recovered (see
NOTES_epocx_decryption.md), so this yields meaningful Samples only once a valid
key/derivation is supplied. Structurally identical to the replay sources otherwise.
"""
from __future__ import annotations

from emotiv_reader.crypto import Decryptor
from emotiv_reader.hid_device import EmotivDongle
from emotiv_reader.packet import Sample, parse_frame
from emotiv_reader.sources import Source


class HidSource(Source):
    name = "hid"

    def __init__(self, decryptor: Decryptor | None = None, timeout_ms: int = 2000):
        self.decryptor = decryptor
        self.timeout_ms = timeout_ms
        self._dev: EmotivDongle | None = None

    def open(self) -> "HidSource":
        self._dev = EmotivDongle().open()
        return self

    @property
    def serial(self) -> str:
        return self._dev.serial if self._dev else ""

    def read_sample(self) -> Sample | None:
        frame = self._dev.read(self.timeout_ms)
        if not frame:
            return None
        if self.decryptor is not None:
            frame = self.decryptor.decrypt(frame)
        # Without a valid key the parsed values are noise, but the pipeline still runs.
        return parse_frame(frame)

    def close(self) -> None:
        if self._dev:
            self._dev.close()
            self._dev = None
