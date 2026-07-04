"""M7 test: log synthetic stream to CSV, validate with pandas."""
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

import config
from emotiv_reader.csv_logger import CsvLogger
from emotiv_reader.reader import Reader
from emotiv_reader.sources.replay_source import SyntheticSource


def test_log_and_read_back():
    tmp = Path(tempfile.gettempdir()) / "emotiv_csv_test.csv"
    reader = Reader(SyntheticSource())
    logger = CsvLogger(reader, str(tmp))
    logger.start()
    reader.start()
    time.sleep(3.0)
    reader.stop()
    logger.stop()

    df = pd.read_csv(tmp)
    # ~128 Hz * 3 s, allow slack for startup/shutdown
    assert 300 <= len(df) <= 460, f"unexpected row count {len(df)}"
    for col in ["iso_time", "unix_time", "counter"] + config.CHANNELS:
        assert col in df.columns, f"missing column {col}"
    assert df["counter"].between(0, 127).all()
    for ch in config.CHANNELS:
        assert df[ch].between(0, 0xFFFF).all()
    # frontal channels carry the injected blink -> higher peak-to-peak than a central channel
    assert df["AF3"].max() - df["AF3"].min() > df["T7"].max() - df["T7"].min()
    tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    test_log_and_read_back()
    print("  [ok] test_log_and_read_back")
    print("csv logger test passed")
