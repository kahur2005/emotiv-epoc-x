"""M5 tests: frame parsing round-trips and channel mapping. Runnable via pytest or directly."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from emotiv_reader.packet import Sample, build_frame, parse_frame


def test_roundtrip_all_channels():
    vals = {name: (i * 37 + 100) & 0xFFFF for i, name in enumerate(config.CHANNELS)}
    frame = build_frame(counter=42, channel_values=vals, gyro_x=5, gyro_y=250, marker=9)
    s = parse_frame(frame)
    assert s.counter == 42
    assert not s.is_battery_frame
    assert s.channels == vals
    assert s.values() == [vals[n] for n in config.CHANNELS]
    assert (s.gyro_x, s.gyro_y, s.marker) == (5, 250, 9)


def test_channel_offsets_contiguous_and_in_range():
    offs = list(config.CHANNEL_OFFSETS.values())
    assert offs == sorted(offs)
    assert min(offs) == config.CHANNEL_BASE_OFFSET
    assert max(offs) + config.CHANNEL_WORD_BYTES <= config.REPORT_SIZE
    assert len(config.CHANNEL_OFFSETS) == 14


def test_battery_frame_flag():
    frame = build_frame(counter=config.BATTERY_COUNTER_FLAG + 3, channel_values={}, gyro_x=77)
    s = parse_frame(frame)
    assert s.is_battery_frame
    assert s.counter == 3
    assert s.battery == 77


def test_big_endian_word():
    # AF3 is the first channel; write 0x1234 and confirm big-endian decode.
    frame = build_frame(counter=0, channel_values={"AF3": 0x1234})
    s = parse_frame(frame)
    assert s.channels["AF3"] == 0x1234
    off = config.CHANNEL_OFFSETS["AF3"]
    assert frame[off] == 0x12 and frame[off + 1] == 0x34


def test_wrong_size_rejected():
    try:
        parse_frame(b"\x00" * 31)
    except ValueError:
        return
    raise AssertionError("expected ValueError for wrong-size frame")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"  [ok] {name}")
    print("all packet tests passed")
