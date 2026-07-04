"""Device + protocol constants for the Emotiv EPOC X USB dongle.

Values verified against the live dongle via HID enumeration:
  VID 0x1234 / PID 0xED02, product "EEG Signals", 16-char serial in the HID descriptor.
Note: these differ from the older EPOC/EPOC+ (VID 0x124B) that most public code targets.
"""

# --- USB / HID identity ---
VENDOR_ID = 0x1234
PRODUCT_ID = 0xED02

# The dongle exposes two HID interfaces; the EEG stream is on the "EEG Signals" one
# (interface_number 1, usage_page 0xFFFF). The other is the receiver/control interface.
DATA_PRODUCT_STRING = "EEG Signals"
DATA_USAGE_PAGE = 0xFFFF

# --- Frame geometry ---
REPORT_SIZE = 32          # bytes per HID input report (encrypted radio frame)
SAMPLE_RATE = 128         # Hz (EPOC/EPOC+ default; EPOC X to be confirmed at M4/M5)

# --- Channel layout (emokit order) ---
CHANNELS = [
    "AF3", "F7", "F3", "FC5", "T7", "P7", "O1",
    "O2", "P8", "T8", "FC6", "F4", "F8", "AF4",
]

# Serial candidates for AES key derivation (used at M3/M4).
# The dongle HID serial is the primary candidate; the printed headset S/N is a fallback.
DONGLE_HID_SERIAL = None          # filled in at runtime from the descriptor
PRINTED_HEADSET_SERIAL = "ES020ADC"

# --- Decrypted-frame layout (M5) ---
# PROVISIONAL: EPOC+ 16-bit-mode convention. Byte offsets into the 32-byte *decrypted*
# frame. Validate/adjust against real data once the EPOC X key is recovered
# (see NOTES_epocx_decryption.md). Channels are 16-bit big-endian, contiguous from byte 1.
COUNTER_BYTE = 0
CHANNEL_BASE_OFFSET = 1           # first channel word starts here
CHANNEL_WORD_BYTES = 2            # 16-bit samples
CHANNEL_ENDIAN = "big"
# Derived: {name: start_byte}. AF3 @1, F7 @3, ... AF4 @27 (14 words -> bytes 1..28).
CHANNEL_OFFSETS = {
    name: CHANNEL_BASE_OFFSET + i * CHANNEL_WORD_BYTES
    for i, name in enumerate(CHANNELS)
}
GYRO_X_BYTE = 29
GYRO_Y_BYTE = 30
MARKER_BYTE = 31
# Counter values >= this indicate a battery/status frame rather than a data frame.
BATTERY_COUNTER_FLAG = 128
