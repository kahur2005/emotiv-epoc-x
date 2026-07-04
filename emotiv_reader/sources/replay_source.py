"""Synthetic + CSV replay sources — let the whole pipeline run without hardware/decryption.

SyntheticSource generates band-limited EEG-like signals (per-channel sines + noise + periodic
eye-blink transients on frontal channels), routed through build_frame()->parse_frame() so it
exercises the real Module-5 parser. CsvReplaySource re-streams a previously logged CSV.
"""
from __future__ import annotations

import math
import time

import numpy as np

import config
from emotiv_reader.packet import Sample, build_frame, parse_frame
from emotiv_reader.sources import Source

_BASELINE = 8192          # mid-scale for a 16-bit word
_BLINK_CHANNELS = ("AF3", "AF4", "F7", "F8")


class SyntheticSource(Source):
    name = "synthetic"

    def __init__(self, sample_rate: int = config.SAMPLE_RATE, duration: float | None = None,
                 seed: int = 0):
        self.rate = sample_rate
        self.duration = duration
        self.rng = np.random.default_rng(seed)
        self._n = 0
        self._t0 = None
        # per-channel base frequency (Hz) spread across the alpha/beta range
        self._freqs = {name: 8.0 + 1.3 * i for i, name in enumerate(config.CHANNELS)}

    def open(self) -> "SyntheticSource":
        self._t0 = time.perf_counter()
        self._n = 0
        return self

    def _channel_value(self, name: str, t: float, blink: float) -> int:
        f = self._freqs[name]
        v = _BASELINE
        v += 120.0 * math.sin(2 * math.pi * f * t)          # dominant rhythm
        v += 40.0 * math.sin(2 * math.pi * (f * 2.1) * t)   # harmonic
        v += float(self.rng.normal(0, 15))                  # noise
        if name in _BLINK_CHANNELS:
            v += blink
        return int(max(0, min(0xFFFF, round(v))))

    def read_sample(self) -> Sample | None:
        if self.duration is not None and self._n / self.rate >= self.duration:
            return None
        # pace to real time
        target = self._t0 + self._n / self.rate
        now = time.perf_counter()
        if target > now:
            time.sleep(target - now)

        t = self._n / self.rate
        # eye blink ~ every 3 s, lasting ~5 samples
        phase = self._n % (self.rate * 3)
        blink = 800.0 * math.exp(-((phase) ** 2) / (2 * 3.0 ** 2)) if phase < 15 else 0.0

        vals = {name: self._channel_value(name, t, blink) for name in config.CHANNELS}
        counter = self._n % 128
        frame = build_frame(counter, vals, gyro_x=128, gyro_y=128, marker=0)
        self._n += 1
        return parse_frame(frame)


class CsvReplaySource(Source):
    name = "csv-replay"

    def __init__(self, csv_path: str, sample_rate: int = config.SAMPLE_RATE, loop: bool = True):
        import pandas as pd
        self.df = pd.read_csv(csv_path)
        self.rate = sample_rate
        self.loop = loop
        self._i = 0
        self._n = 0
        self._t0 = None

    def open(self) -> "CsvReplaySource":
        self._t0 = time.perf_counter()
        self._i = 0
        self._n = 0
        return self

    def read_sample(self) -> Sample | None:
        if self._i >= len(self.df):
            if not self.loop:
                return None
            self._i = 0
        target = self._t0 + self._n / self.rate
        now = time.perf_counter()
        if target > now:
            time.sleep(target - now)
        row = self.df.iloc[self._i]
        vals = {name: int(row[name]) & 0xFFFF for name in config.CHANNELS if name in row}
        counter = int(row["counter"]) if "counter" in row else (self._n % 128)
        frame = build_frame(counter, vals)
        self._i += 1
        self._n += 1
        return parse_frame(frame)
