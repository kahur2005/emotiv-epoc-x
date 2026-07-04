"""M4 (decrypt) + M5 (parse).

decrypt_frame(): AES-128-ECB decrypt one 32-byte report.
parse_frame():   decode a decrypted 32-byte frame into a Sample (counter + 14 channels).

The byte layout is provisional (EPOC+ 16-bit convention) and lives in config.py so it can
be tuned once the EPOC X key is recovered — see NOTES_epocx_decryption.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import config
from emotiv_reader.crypto import Decryptor


def decrypt_frame(frame: bytes, decryptor: Decryptor) -> bytes:
    """AES-128-ECB decrypt one report."""
    return decryptor.decrypt(frame)


@dataclass
class Sample:
    counter: int
    channels: dict[str, int]          # {channel_name: raw 16-bit value}
    gyro_x: int = 0
    gyro_y: int = 0
    marker: int = 0
    is_battery_frame: bool = False
    battery: int = 0
    raw: bytes = field(default=b"", repr=False)

    def values(self) -> list[int]:
        """Channel values in canonical config.CHANNELS order."""
        return [self.channels[name] for name in config.CHANNELS]


def _word(frame: bytes, start: int) -> int:
    return int.from_bytes(
        frame[start:start + config.CHANNEL_WORD_BYTES], config.CHANNEL_ENDIAN
    )


def parse_frame(frame: bytes) -> Sample:
    """Decode a decrypted 32-byte frame into a Sample."""
    if len(frame) != config.REPORT_SIZE:
        raise ValueError(f"expected {config.REPORT_SIZE}-byte frame, got {len(frame)}")

    counter = frame[config.COUNTER_BYTE]
    is_batt = counter >= config.BATTERY_COUNTER_FLAG

    channels = {name: _word(frame, off) for name, off in config.CHANNEL_OFFSETS.items()}

    return Sample(
        counter=counter if not is_batt else counter - config.BATTERY_COUNTER_FLAG,
        channels=channels,
        gyro_x=frame[config.GYRO_X_BYTE],
        gyro_y=frame[config.GYRO_Y_BYTE],
        marker=frame[config.MARKER_BYTE],
        is_battery_frame=is_batt,
        battery=frame[config.GYRO_X_BYTE] if is_batt else 0,
        raw=frame,
    )


def build_frame(counter: int, channel_values: dict[str, int],
                gyro_x: int = 0, gyro_y: int = 0, marker: int = 0) -> bytes:
    """Inverse of parse_frame — build a decrypted-layout frame (for tests / replay source)."""
    buf = bytearray(config.REPORT_SIZE)
    buf[config.COUNTER_BYTE] = counter & 0xFF
    for name, off in config.CHANNEL_OFFSETS.items():
        val = channel_values.get(name, 0) & 0xFFFF
        buf[off:off + config.CHANNEL_WORD_BYTES] = val.to_bytes(
            config.CHANNEL_WORD_BYTES, config.CHANNEL_ENDIAN
        )
    buf[config.GYRO_X_BYTE] = gyro_x & 0xFF
    buf[config.GYRO_Y_BYTE] = gyro_y & 0xFF
    buf[config.MARKER_BYTE] = marker & 0xFF
    return bytes(buf)
