# Emotiv EPOC X — Raw EEG Pipeline (no SDK / no Cortex)

An open-source Python pipeline that reads raw data from an Emotiv **EPOC X** over its USB
dongle, decrypts and parses it into 14 EEG channels, streams in real time, logs to CSV, and
shows a live dashboard — using only open-source libraries. No Emotiv SDK or Cortex API at
runtime.

> **Decryption status (important):** the EPOC X uses a key scheme that is **not solved in
> public open source**. Connection, key derivation for older EPOC/EPOC+, parsing, streaming,
> logging, and the dashboard are all implemented and tested. Real-device decryption is the one
> open item — the pipeline runs today on a synthetic/replay source, and real EEG works the
> moment a valid key is supplied. See [`NOTES_epocx_decryption.md`](NOTES_epocx_decryption.md).

---

## 1. Install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/check_env.py
```

`check_env.py` verifies every dependency imports and scans USB HID for the dongle
(VID `0x1234`). Close the **EMOTIV Launcher / EmotivPRO / CortexService** first — they hold an
exclusive lock on the dongle.

> **Windows note:** if native libraries (numpy, hidapi) fail to load with *"An Application
> Control policy has blocked this file"*, **Smart App Control** is blocking unsigned wheels.
> Turn it off in *Windows Security → App & browser control → Smart App Control → Off* and
> reboot. (This is permanent and cannot be re-enabled without resetting Windows.)

## 2. Quick start (no hardware needed)

```powershell
# Live dashboard on the synthetic source
python scripts/run.py --source synthetic --dashboard

# Stream synthetic EEG to CSV for 10 s (headless)
python scripts/run.py --source synthetic --csv out.csv --seconds 10

# Everything at once: dashboard + CSV + LSL outlet
python scripts/run.py --source synthetic --dashboard --csv out.csv --lsl

# Replay a previously logged CSV
python scripts/run.py --source csv --csv-in out.csv --dashboard
```

The dashboard shows 14 stacked channels; **Pause** freezes the view, **Record** toggles CSV
capture to a timestamped file. On the synthetic source, watch the frontal channels
(AF3/AF4/F7/F8) twitch every ~3 s — those are injected eye-blink artifacts.

## 3. Using the real device

```powershell
python scripts/dump_raw.py            # raw 32-byte HID reports + timing
python scripts/detect_key.py          # try to auto-detect a working decryption key
python scripts/run.py --source hid --dashboard --csv session.csv
```

Real EEG requires a valid decryption key. Until the EPOC X key is recovered, the `hid` source
streams at the correct rate but the values are undecrypted noise. To enable real data, supply a
`Decryptor` to `HidSource(...)` in `scripts/run.py` once you have the key
(see [`NOTES_epocx_decryption.md`](NOTES_epocx_decryption.md) for recovery steps).

## 4. Project layout

```
config.py                     device IDs, channel order, frame layout (tune here)
emotiv_reader/
  hid_device.py               enumerate + open the dongle, read 32-byte reports (M2)
  crypto.py                   serial -> AES-128 key, ECB decrypt (M3)
  packet.py                   decrypt + parse frame -> Sample (M4/M5)
  detect.py                   score candidate keys against a live capture (M4)
  reader.py                   background reader thread, pub/sub fan-out, LSL (M6)
  csv_logger.py               subscriber -> timestamped CSV (M7)
  dashboard.py                PyQtGraph live viewer (M8)
  sources/
    replay_source.py          SyntheticSource + CsvReplaySource
    hid_source.py             real dongle -> decrypt -> parse
scripts/
  check_env.py                dependency + device check
  dump_raw.py                 hex-dump raw reports
  analyze_raw.py              entropy / ECB-block forensics on the raw stream
  detect_key.py               auto-detect the decryption key
  probe_features.py           dump HID feature reports
  try_feature_key.py          test feature payload as a key
  run.py                      wire it all together
tests/                        crypto, packet, reader, csv, dashboard
```

## 5. Run the tests

```powershell
$env:QT_QPA_PLATFORM = "offscreen"   # lets the dashboard test run headless
python tests/test_crypto.py
python tests/test_packet.py
python tests/test_reader.py
python tests/test_csv_logger.py
python tests/test_dashboard.py
```

## 6. CSV format

One row per sample: `iso_time, unix_time, counter, battery, is_battery, gyro_x, gyro_y,
marker,` then the 14 channels `AF3 … AF4`. Load with `pandas.read_csv(path)`.

## 7. Consuming the LSL stream

With `--lsl`, an LSL outlet named `EmotivEPOCX` (type `EEG`, 14 ch, 128 Hz) is published. Any
LSL client (e.g. another Python process using `pylsl.resolve_stream('type','EEG')`) can
subscribe — no coupling to this process.

## 8. Extending

- **Different frame layout:** all byte offsets live in `config.py` (`CHANNEL_OFFSETS`,
  `COUNTER_BYTE`, …) — change them in one place after validating against real data.
- **New source:** subclass `emotiv_reader.sources.Source` and implement `read_sample()`.
- **New consumer:** call `reader.subscribe()` for an independent queue of `Sample`s.
```
