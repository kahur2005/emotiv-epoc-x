"""M7 — CSV logging.

CsvLogger subscribes to a Reader and writes one timestamped row per sample in a background
thread: ISO + unix time, counter, battery, gyro/marker, and the 14 channels. Buffered with
periodic flush; on stop it drains any queued samples and closes the file cleanly.
"""
from __future__ import annotations

import csv
import queue
import threading
import time
from datetime import datetime, timezone

import config
from emotiv_reader.packet import Sample
from emotiv_reader.reader import Reader

_META_COLUMNS = ["iso_time", "unix_time", "counter", "battery",
                 "is_battery", "gyro_x", "gyro_y", "marker"]


class CsvLogger:
    COLUMNS = _META_COLUMNS + list(config.CHANNELS)

    def __init__(self, reader: Reader, path: str, flush_every: int = 64):
        self._queue: queue.Queue[Sample] = reader.subscribe()
        self.path = path
        self.flush_every = flush_every
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._fh = None
        self._writer = None
        self.rows_written = 0

    def _row(self, s: Sample) -> list:
        now = time.time()
        iso = datetime.now(timezone.utc).isoformat()
        return [iso, f"{now:.6f}", s.counter, s.battery,
                int(s.is_battery_frame), s.gyro_x, s.gyro_y, s.marker] + s.values()

    def _run(self) -> None:
        since_flush = 0
        while not (self._stop.is_set() and self._queue.empty()):
            try:
                s = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            self._writer.writerow(self._row(s))
            self.rows_written += 1
            since_flush += 1
            if since_flush >= self.flush_every:
                self._fh.flush()
                since_flush = 0
        self._fh.flush()

    def start(self) -> "CsvLogger":
        self._fh = open(self.path, "w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._fh)
        self._writer.writerow(self.COLUMNS)
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="csv-logger", daemon=True)
        self._thread.start()
        return self

    def stop(self, timeout: float = 3.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
            self._thread = None
        if self._fh:
            self._fh.close()
            self._fh = None

    def __enter__(self) -> "CsvLogger":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()
