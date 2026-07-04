"""M6 — real-time streaming loop.

Reader runs a background thread that pulls Samples from a Source and fans them out to any
number of subscriber queues (so the CSV logger and dashboard consume independently). It can
also publish to an LSL outlet. Subscribers use drop-oldest queues so a slow consumer can't
stall acquisition.
"""
from __future__ import annotations

import queue
import threading
import time

import config
from emotiv_reader.packet import Sample
from emotiv_reader.sources import Source


class Reader:
    def __init__(self, source: Source, use_lsl: bool = False, queue_size: int = 512):
        self.source = source
        self.use_lsl = use_lsl
        self.queue_size = queue_size
        self._subscribers: list[queue.Queue] = []
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lsl_outlet = None
        # stats
        self._count = 0
        self._t_start = None

    # -- pub/sub --
    def subscribe(self) -> "queue.Queue[Sample]":
        q: queue.Queue[Sample] = queue.Queue(maxsize=self.queue_size)
        self._subscribers.append(q)
        return q

    def _publish(self, sample: Sample) -> None:
        for q in self._subscribers:
            try:
                q.put_nowait(sample)
            except queue.Full:
                try:
                    q.get_nowait()      # drop oldest
                    q.put_nowait(sample)
                except queue.Empty:
                    pass
        if self._lsl_outlet is not None:
            self._lsl_outlet.push_sample(sample.values())

    # -- lifecycle --
    def _setup_lsl(self) -> None:
        if not self.use_lsl:
            return
        try:
            from pylsl import StreamInfo, StreamOutlet
        except Exception as e:  # noqa: BLE001
            print(f"[reader] LSL unavailable ({e}); continuing without it.")
            return
        info = StreamInfo("EmotivEPOCX", "EEG", len(config.CHANNELS),
                          config.SAMPLE_RATE, "float32", "emotiv-epocx")
        chans = info.desc().append_child("channels")
        for name in config.CHANNELS:
            chans.append_child("channel").append_child_value("label", name)
        self._lsl_outlet = StreamOutlet(info)

    def _run(self) -> None:
        self.source.open()
        self._setup_lsl()
        self._t_start = time.perf_counter()
        try:
            while not self._stop.is_set():
                sample = self.source.read_sample()
                if sample is None:
                    if self._stop.is_set():
                        break
                    continue
                self._count += 1
                self._publish(sample)
        finally:
            self.source.close()

    def start(self) -> "Reader":
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="emotiv-reader", daemon=True)
        self._thread.start()
        return self

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
            self._thread = None

    @property
    def sample_count(self) -> int:
        return self._count

    @property
    def measured_rate(self) -> float:
        if not self._t_start or self._count == 0:
            return 0.0
        return self._count / (time.perf_counter() - self._t_start)

    def __enter__(self) -> "Reader":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()
