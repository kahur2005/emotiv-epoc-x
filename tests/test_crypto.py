"""M3 tests: key layout correctness + AES round-trip. Runnable via pytest or directly."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Crypto.Cipher import AES

from emotiv_reader.crypto import Decryptor, build_key, candidate_keys


def test_layout_readable_serial():
    # last4 chars = M,N,O,P  ->  s1='P',s2='O',s3='N',s4='M'
    serial = "ABCDEFGHIJKLMNOP"
    P, O, N, M = ord("P"), ord("O"), ord("N"), ord("M")
    assert build_key(serial, "consumer") == bytes(
        [P, 0x00, O, 0x48, N, 0x00, M, 0x54, P, 0x10, O, 0x42, N, 0x00, M, 0x50]
    )
    assert build_key(serial, "research") == bytes(
        [P, 0x00, O, 0x54, N, 0x10, M, 0x42, P, 0x00, O, 0x48, N, 0x00, M, 0x50]
    )


def test_real_dongle_serial_vector():
    # Live dongle serial; last4 = '7','2','7','D'
    key = build_key("UD2023112300727D", "consumer")
    assert key == bytes(
        [0x44, 0x00, 0x37, 0x48, 0x32, 0x00, 0x37, 0x54,
         0x44, 0x10, 0x37, 0x42, 0x32, 0x00, 0x37, 0x50]
    )
    assert len(key) == 16


def test_candidate_keys_covers_both():
    editions = {e for e, _ in candidate_keys("UD2023112300727D")}
    assert editions == {"consumer", "research"}


def test_decrypt_roundtrip():
    dec = Decryptor.from_serial("UD2023112300727D", "consumer")
    plaintext = bytes(range(32))
    cipher = AES.new(dec.key, AES.MODE_ECB).encrypt(plaintext)
    assert dec.decrypt(cipher) == plaintext


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"  [ok] {name}")
    print("all crypto tests passed")
