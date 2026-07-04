# EPOC X decryption — research notes (open item)

## Status: UNSOLVED (key derivation not recovered)
The classic Emotiv/emokit serial→key scheme does **not** decrypt the EPOC X USB stream.
The pipeline (M5–M8) therefore runs on the synthetic/replay source; drop a working
`Decryptor` into `emotiv_reader/packet.py`/`hid_source.py` once the key is recovered.

## Confirmed device facts
- USB HID: **VID 0x1234 / PID 0xED02**, product "EEG Signals" (not the old EPOC 0x124B).
- Two interfaces: iface 1 = "EEG Signals" (32-byte input reports, usage_page 0xFFFF);
  iface 0 = receiver/control.
- Dongle HID serial: `UD2023112300727D` (manufacturing serial).
- Printed headset serial: `ES020ADC`.
- Feature report (iface 1, id 0), 16-byte payload:
  `20 30 06 ff 07 30 e5 02 0a dc 2b 01 00 01 10 40`
  (bytes `02 0a dc` = hex "020ADC" = numeric part of the headset serial).

## Confirmed cipher structure (from `scripts/analyze_raw.py`, 1024 frames)
- Frames are **AES-128-ECB**, 32 bytes = two 16-byte blocks.
- Block @offset16 repeats heavily (668 unique/1024, mode 24×) → ECB with a recurring
  plaintext block. Block @offset0 is near-unique per frame (the changing EEG payload).
- No cleartext: all 32 byte positions show full 0–255 entropy.

## Ruled out (all score at noise level via `scripts/detect_key.py` counter-oracle)
- emokit **consumer** & **research** layouts, on serial `UD2023112300727D`.
- Same two layouts on serial `ES020ADC`.
- The 16-byte HID feature payload as a direct key, plus reverse / offset variants
  (`scripts/try_feature_key.py`).

## Where the real key lives
- `C:\Program Files\EmotivApps\CortexService.exe` performs the decryption using
  `libcrypto-3-x64.dll` (OpenSSL 3). Key derivation is compiled into that native binary.
- App logs use Cortex JSON-RPC (`queryHeadsets`, `headsetId`); no key in logs/config.

## Next steps to recover the key (pick one)
1. **Dynamic (fastest):** hook OpenSSL key setup in `CortexService.exe` while it streams —
   `AES_set_decrypt_key` / `EVP_DecryptInit_ex` — with Frida or an API-monitor, and dump
   the 16-byte key argument. Then hardcode/derive it here.
2. **Static:** load `CortexService.exe` in Ghidra/IDA, find calls into libcrypto AES,
   backtrace the key buffer to the serial-manipulation routine, reimplement in `crypto.py`.
3. **Validation oracle already built:** once a candidate key/derivation exists, score it with
   `emotiv_reader/detect.py::score_key` against a fresh `analyze_raw`/`detect_key` capture.

## How to plug a recovered key back in
- Add the derivation to `emotiv_reader/crypto.py` (new `build_key` variant or fixed key).
- Point `hid_source` at it; the parser (M5) already targets the decrypted 32-byte frame.
