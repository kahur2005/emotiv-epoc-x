"""Recover the EPOC X AES key by hooking OpenSSL inside Emotiv's CortexService.

This is the dynamic key-recovery step from NOTES_epocx_decryption.md. It attaches to
the running CortexService.exe with Frida and intercepts the OpenSSL 3 key-setup calls
(libcrypto-3-x64.dll). When Cortex loads the 16-byte AES-128 key to decrypt the dongle
stream, we read that key out of memory and save it to `recovered_key.hex`.

Prereqs
-------
  pip install frida            # Frida runtime + python bindings
  Run this shell "as Administrator" (Frida injects into another process).

Usage
-----
  1. Plug in the dongle, power on the headset, put it on (or on a wet towel) so it
     actually produces EEG — Cortex only sets up the cipher once data is flowing.
  2. Start the EMOTIV Launcher / Cortex and connect to the headset so it streams.
  3. In an *elevated* terminal:  python scripts/hook_cortex_key.py
  4. Wiggle/keep the headset streaming for a few seconds. Captured keys are printed
     and written to recovered_key.hex (one hex key per line, deduplicated).
  5. Validate the key against a live capture:  python scripts/detect_key.py  is the
     serial-based oracle; for a raw key use score_key() (see the guide / detect.py).

Notes
-----
- We hook every plausible OpenSSL entry point for AES key setup and dump 16 bytes at the
  key pointer. Most calls will be TLS/other crypto; the dongle key is the 16-byte value
  that repeats and that actually decrypts the stream. `recovered_key.hex` may hold a few
  candidates — try each with the detect oracle.
- If Frida can't find CortexService.exe, make sure Cortex is running and that you launched
  this from an Administrator shell.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    import frida
except ImportError:
    print("frida is not installed. Run:  pip install frida")
    raise SystemExit(1)

TARGET = "CortexService.exe"
OUT_FILE = Path(__file__).resolve().parent.parent / "recovered_key.hex"

# Frida JS: hook the OpenSSL 3 cipher-init functions and dump the key argument.
# Argument positions (per the OpenSSL 3 ABI):
#   EVP_DecryptInit_ex (ctx, cipher, impl, key, iv)        -> key = args[3]
#   EVP_EncryptInit_ex (ctx, cipher, impl, key, iv)        -> key = args[3]
#   EVP_CipherInit_ex  (ctx, cipher, impl, key, iv, enc)   -> key = args[3]
#   EVP_DecryptInit_ex2(ctx, cipher, key, iv, params)      -> key = args[2]
#   EVP_CipherInit_ex2 (ctx, cipher, key, iv, enc, params) -> key = args[2]
#   AES_set_decrypt_key(userKey, bits, AES_KEY*)           -> key = args[0], bits = args[1]
JS = r"""
'use strict';
const KEYLEN = 16;                 // AES-128
const seen = {};

function dump(where, keyPtr) {
    try {
        if (keyPtr.isNull()) return;
        const bytes = keyPtr.readByteArray(KEYLEN);
        const hex = Array.prototype.map
            .call(new Uint8Array(bytes), b => ('0' + (b & 0xff).toString(16)).slice(-2))
            .join('');
        if (hex === '00000000000000000000000000000000') return;
        if (seen[hex]) return;
        seen[hex] = true;
        send({ where: where, key: hex });
    } catch (e) { /* unreadable pointer; ignore */ }
}

function hookKeyArg(mod, name, argIndex) {
    const addr = Module.findExportByName(mod, name);
    if (!addr) return false;
    Interceptor.attach(addr, {
        onEnter(args) { dump(name, args[argIndex]); }
    });
    return true;
}

const libs = ['libcrypto-3-x64.dll', 'libcrypto-3.dll', 'libcrypto-1_1-x64.dll'];
let hooked = 0;
for (const lib of libs) {
    const m = Process.findModuleByName(lib);
    if (!m) continue;
    hooked += hookKeyArg(lib, 'EVP_DecryptInit_ex',  3) ? 1 : 0;
    hooked += hookKeyArg(lib, 'EVP_EncryptInit_ex',  3) ? 1 : 0;
    hooked += hookKeyArg(lib, 'EVP_CipherInit_ex',   3) ? 1 : 0;
    hooked += hookKeyArg(lib, 'EVP_DecryptInit_ex2', 2) ? 1 : 0;
    hooked += hookKeyArg(lib, 'EVP_EncryptInit_ex2', 2) ? 1 : 0;
    hooked += hookKeyArg(lib, 'EVP_CipherInit_ex2',  2) ? 1 : 0;
    hooked += hookKeyArg(lib, 'AES_set_decrypt_key', 0) ? 1 : 0;
    hooked += hookKeyArg(lib, 'AES_set_encrypt_key', 0) ? 1 : 0;
    send({ where: '_info', key: 'hooked ' + hooked + ' fn(s) in ' + lib });
}
if (hooked === 0) {
    send({ where: '_info', key: 'NO OpenSSL exports found — is libcrypto loaded yet? Start streaming in Cortex first.' });
}
"""


def main() -> int:
    print(f"Attaching to {TARGET} ...")
    try:
        session = frida.attach(TARGET)
    except frida.ProcessNotFoundError:
        print(f"{TARGET} is not running. Start the EMOTIV Launcher / Cortex and connect")
        print("to the headset so it is streaming, then re-run this from an Admin shell.")
        return 1
    except frida.PermissionDeniedError:
        print("Permission denied. Run this terminal as Administrator.")
        return 1

    found: list[str] = []

    def on_message(message, data):
        if message.get("type") == "send":
            payload = message["payload"]
            where, key = payload.get("where"), payload.get("key")
            if where == "_info":
                print(f"[frida] {key}")
                return
            print(f"[KEY] via {where}: {key}")
            if key not in found:
                found.append(key)
                OUT_FILE.write_text("\n".join(found) + "\n", encoding="utf-8")
        elif message.get("type") == "error":
            print(f"[frida-error] {message.get('description')}")

    script = session.create_script(JS)
    script.on("message", on_message)
    script.load()

    print("\nHooks installed. Keep the headset streaming in Cortex.")
    print("Captured keys are saved to:", OUT_FILE)
    print("Press Ctrl+C to stop.\n")
    try:
        sys.stdin.read()
    except KeyboardInterrupt:
        pass
    finally:
        session.detach()

    if found:
        print(f"\nSaved {len(found)} candidate key(s) to {OUT_FILE}")
        print("Next: validate with the detect oracle, then run:")
        print("  python scripts/run.py --source hid --dashboard --csv session.csv")
        return 0
    print("\nNo keys captured. Make sure the headset was actively streaming EEG in Cortex.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
