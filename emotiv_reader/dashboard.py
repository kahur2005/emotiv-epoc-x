"""M8 — live dashboard (PyQtGraph).

A scrolling multichannel viewer: 14 EEG channels stacked in one plot, each mean-centred and
offset into its own lane. Consumes a Reader subscription via a QTimer. Buttons: Pause (freeze
the view) and Record (toggle CSV logging to a timestamped file). Works with any source, so it
runs on the synthetic stream today and on real EEG once the key is recovered.
"""
from __future__ import annotations

import queue
from collections import deque
from datetime import datetime

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

import config
from emotiv_reader.csv_logger import CsvLogger
from emotiv_reader.reader import Reader

_LANE_SPACING = 1.0      # vertical gap between channel lanes (in normalized units)
_GAIN = 1.0 / 400.0      # raw-units -> lane height; tuned for the synthetic ~+-200 swing


class Dashboard(QtWidgets.QMainWindow):
    def __init__(self, reader: Reader, window_seconds: float = 4.0, refresh_hz: int = 30):
        super().__init__()
        self.reader = reader
        self._queue = reader.subscribe()
        self.n = int(window_seconds * config.SAMPLE_RATE)
        self._buffers = {name: deque([0.0] * self.n, maxlen=self.n) for name in config.CHANNELS}
        self._paused = False
        self._logger: CsvLogger | None = None

        self.setWindowTitle("Emotiv EPOC X — live EEG")
        self.resize(1000, 760)
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        vbox = QtWidgets.QVBoxLayout(central)

        # -- controls --
        bar = QtWidgets.QHBoxLayout()
        self.pause_btn = QtWidgets.QPushButton("Pause")
        self.pause_btn.setCheckable(True)
        self.pause_btn.toggled.connect(self._on_pause)
        self.record_btn = QtWidgets.QPushButton("Record")
        self.record_btn.setCheckable(True)
        self.record_btn.toggled.connect(self._on_record)
        self.status = QtWidgets.QLabel("streaming")
        bar.addWidget(self.pause_btn)
        bar.addWidget(self.record_btn)
        bar.addWidget(self.status)
        bar.addStretch(1)
        vbox.addLayout(bar)

        # -- plot --
        pg.setConfigOptions(antialias=True)
        self.plot = pg.PlotWidget()
        self.plot.setYRange(-_LANE_SPACING, len(config.CHANNELS) * _LANE_SPACING)
        self.plot.setXRange(0, self.n)
        self.plot.getAxis("left").setTicks(
            [[(i * _LANE_SPACING, name) for i, name in enumerate(config.CHANNELS)]]
        )
        self.plot.getAxis("bottom").setLabel("samples")
        self.plot.showGrid(x=False, y=True, alpha=0.2)
        vbox.addWidget(self.plot)

        colors = [pg.intColor(i, hues=len(config.CHANNELS)) for i in range(len(config.CHANNELS))]
        self._curves = {
            name: self.plot.plot(pen=pg.mkPen(colors[i], width=1))
            for i, name in enumerate(config.CHANNELS)
        }
        self._x = np.arange(self.n)

        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update)
        self.timer.start(int(1000 / refresh_hz))

    # -- controls --
    def _on_pause(self, checked: bool) -> None:
        self._paused = checked
        self.status.setText("paused" if checked else "streaming")

    def _on_record(self, checked: bool) -> None:
        if checked:
            path = f"emotiv_{datetime.now():%Y%m%d_%H%M%S}.csv"
            self._logger = CsvLogger(self.reader, path).start()
            self.status.setText(f"recording -> {path}")
        elif self._logger:
            self._logger.stop()
            rows = self._logger.rows_written
            self._logger = None
            self.status.setText(f"streaming (saved {rows} rows)")

    # -- draw --
    def _drain_queue(self) -> int:
        got = 0
        while True:
            try:
                s = self._queue.get_nowait()
            except queue.Empty:
                break
            for name, val in s.channels.items():
                self._buffers[name].append(float(val))
            got += 1
        return got

    def update(self) -> int:
        got = self._drain_queue()
        if self._paused:
            return got
        for i, name in enumerate(config.CHANNELS):
            arr = np.fromiter(self._buffers[name], dtype=float, count=self.n)
            y = (arr - arr.mean()) * _GAIN + i * _LANE_SPACING
            self._curves[name].setData(self._x, y)
        return got

    def closeEvent(self, ev) -> None:  # noqa: N802 (Qt signature)
        if self._logger:
            self._logger.stop()
        self.reader.stop()
        super().closeEvent(ev)


def run_dashboard(reader: Reader, window_seconds: float = 4.0) -> int:
    app = pg.mkQApp("Emotiv EPOC X")
    win = Dashboard(reader, window_seconds=window_seconds)
    reader.start()
    win.show()
    return app.exec()
