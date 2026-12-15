"""Reuse the current experiment's fixed-table and paired-key transformations."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT.parent / "em128f"
sys.path.insert(0, str(BASELINE / "tools"))
from prepare_prg_guest import fixed_lookups, fixed_table_main


def source():
    aes = (BASELINE / "dsl/aes_paired.py").read_text()
    start = aes.index("@inline\ndef key_schedule(")
    end = aes.index("    return rk", start) + len("    return rk")
    aes = aes[:start] + (BASELINE / "dsl/key_schedule_paired.py").read_text() + aes[end:]
    helper = aes + "\n" + (BASELINE / "dsl/prg.py").read_text()
    helper = helper.replace("def aes_block(", "@inline\ndef aes_block(")
    helper = "FIXED_AES_BASE = GEN ** 2\n" + fixed_lookups(helper)
    helper += "\n@inline\ndef fixed_aes_lookup(address, offset: Const):\n    return address[GEN ** (2 + offset)]\n"
    main = ["def main():", "    p = GEN ** 0", "    kb = unpack(p[1])", "    block = unpack(p[GEN])",
            "    tabs = aes_tables()", "    rk = key_schedule(kb, tabs)",
            "    out = aes_block(tabs, rk, block[0], block[1], block[2], block[3])",
            "    packed = out[0] + out[1] * 4294967296 + out[2] * 18446744073709551616 + out[3] * 79228162514264337593543950336",
            "    assert packed == EXPECTED_CIPHERTEXT", "    return"]
    return helper + "\n" + "\n".join(fixed_table_main(main)) + "\n"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(source())
