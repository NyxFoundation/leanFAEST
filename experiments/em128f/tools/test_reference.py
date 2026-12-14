"""Behavioral checks for the independent native differential implementation."""
import pathlib
import json
import unittest
import reference_check as reference

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ReferenceTests(unittest.TestCase):
    def test_should_match_fips_aes_when_prg_has_zero_tweak(self):
        key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
        block = bytes.fromhex("00112233445566778899aabbccddeeff")
        self.assertEqual(reference.prg(key, block, 0, 16).hex(),
                         "69c4e0d86a7b0430d8cdb78070b4c55a")

    def test_should_wrap_counter_without_carry_when_low_word_overflows(self):
        key, iv = bytes(16), b"\xff" * 4 + bytes(12)
        expected_second = bytes.fromhex("66e94bd4ef8a2c3b884cfa59ca342b2e")
        self.assertEqual(reference.prg(key, iv, 0, 32)[16:], expected_second)

    def test_should_wrap_tweak_without_carry_when_high_word_overflows(self):
        key, iv = bytes(16), bytes(12) + b"\xff" * 4
        self.assertEqual(reference.prg(key, iv, 1, 16).hex(),
                         "66e94bd4ef8a2c3b884cfa59ca342b2e")

    def test_should_reject_bad_lengths_when_parsing_signature(self):
        sig = (ROOT / "inputs/kat.sig.bin").read_bytes()
        for invalid in (b"", sig[:-1], sig + b"\x00"):
            with self.assertRaises(ValueError):
                reference.openings(invalid)

    def test_should_reject_nonzero_grinding_bits_when_parsing_signature(self):
        sig = bytearray((ROOT / "inputs/kat.sig.bin").read_bytes())
        sig[4149] = 1
        with self.assertRaises(ValueError):
            reference.openings(bytes(sig))

    def test_should_reject_nonzero_unused_opening_when_parsing_signature(self):
        sig = bytearray((ROOT / "inputs/kat.sig.bin").read_bytes())
        sig[4133] ^= 1
        with self.assertRaises(ValueError):
            reference.openings(bytes(sig))

    def test_should_match_reference_commitment_when_reconstructing_both_vectors(self):
        fixtures = json.loads((ROOT / "evidence/reference-states.json").read_text())
        for name in ("kat", "independent"):
            sig = (ROOT / f"inputs/{name}.sig.bin").read_bytes()
            iv = bytes.fromhex(fixtures[name]["iv"])
            expected = bytes.fromhex(fixtures[name]["hcom"])
            result, stats = reference.bavc(sig, iv)
            self.assertEqual(result, expected)
            self.assertEqual(stats["leaf_prg_calls"], 2287)


if __name__ == "__main__":
    unittest.main(verbosity=2)
