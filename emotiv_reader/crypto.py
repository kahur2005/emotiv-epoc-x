"""M3 — AES key derivation + decryption for Emotiv frames.

The 16-byte AES-128 key is built from the last four serial characters interleaved
with fixed constants. Two documented layouts exist (consumer vs research); which one
a given device uses is confirmed empirically in Module 4. Frames are AES-128-ECB.

Layouts follow the canonical openyou/emokit implementation (not the simplified
`A..L` variant seen in some blog posts, which does not decrypt real hardware).
"""
from __future__ import annotations

from Crypto.Cipher import AES

# Fixed constant bytes used in the key schedule.
_H, _T, _B, _P = 0x48, 0x54, 0x42, 0x50  # 'H','T','B','P'

EDITIONS = ("consumer", "research")


def build_key(serial: str, edition: str = "consumer") -> bytes:
    """Derive the 16-byte AES key from the device serial.

    Uses the last four characters (serial[-1..-4]); works for the 16-char dongle
    serial and shorter printed serials alike.
    """
    if edition not in EDITIONS:
        raise ValueError(f"edition must be one of {EDITIONS}, got {edition!r}")
    if len(serial) < 4:
        raise ValueError(f"serial too short for key derivation: {serial!r}")

    s1, s2, s3, s4 = (ord(serial[-1]), ord(serial[-2]), ord(serial[-3]), ord(serial[-4]))

    if edition == "consumer":
        key = [s1, 0x00, s2, _H, s3, 0x00, s4, _T,
               s1, 0x10, s2, _B, s3, 0x00, s4, _P]
    else:  # research
        key = [s1, 0x00, s2, _T, s3, 0x10, s4, _B,
               s1, 0x00, s2, _H, s3, 0x00, s4, _P]
    return bytes(key)


def candidate_keys(serial: str):
    """Yield (edition, key) for every layout, for auto-detection in Module 4."""
    for edition in EDITIONS:
        yield edition, build_key(serial, edition)


class Decryptor:
    """Wraps an AES-128-ECB cipher for a fixed key. Decrypts 16- or 32-byte frames."""

    def __init__(self, key: bytes):
        if len(key) != 16:
            raise ValueError(f"AES-128 key must be 16 bytes, got {len(key)}")
        self.key = key

    def decrypt(self, frame: bytes) -> bytes:
        """ECB-decrypt a whole frame (length must be a multiple of 16)."""
        if len(frame) % 16 != 0:
            raise ValueError(f"frame length {len(frame)} is not a multiple of 16")
        # New cipher per call: ECB is stateless, and this keeps the object reusable.
        return AES.new(self.key, AES.MODE_ECB).decrypt(frame)

    @classmethod
    def from_serial(cls, serial: str, edition: str = "consumer") -> "Decryptor":
        return cls(build_key(serial, edition))
