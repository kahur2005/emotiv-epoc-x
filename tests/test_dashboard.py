"""M8 test: construct the dashboard offscreen, feed synthetic samples, verify it updates."""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pyqtgraph as pg

import config
from emotiv_reader.dashboard import Dashboard
from emotiv_reader.reader import Reader
from emotiv_reader.sources.replay_source import SyntheticSource


def test_dashboard_updates_offscreen():
    app = pg.mkQApp("test")
    reader = Reader(SyntheticSource())
    win = Dashboard(reader, window_seconds=2.0)
    reader.start()
    time.sleep(1.0)

    total = 0
    for _ in range(10):        # pump updates like the QTimer would
        total += win.update()
        app.processEvents()
        time.sleep(0.05)
    reader.stop()

    assert total > 0, "dashboard consumed no samples"
    assert len(win._curves) == len(config.CHANNELS) == 14
    # each curve has data set
    for name, curve in win._curves.items():
        xdata, ydata = curve.getData()
        assert ydata is not None and len(ydata) == win.n


if __name__ == "__main__":
    test_dashboard_updates_offscreen()
    print("  [ok] test_dashboard_updates_offscreen")
    print("dashboard test passed")
