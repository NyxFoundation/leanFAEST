"""Generates guests/aes_prf.py: the AES-128 T-table micro-bench (prg_4 shape).

ENC encryptions per unit, one shared key schedule. All per-copy values are bound once per
copy (SSA names) — the frame's lazily-set cells revert across unroll copies, so no binding is
re-bound and no constant-cell is re-set inside a copy loop.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import aesutil

def ssa_horner(bits_at, k, tag, out_len=8, start=0, scale=1):
    """Emit SSA lines: tag_a1 = start + bits_at[..k..]*..., returns final name."""
    lines = []
    prev = f"{tag}_a0"
    lines.append(f"        {prev} = bits3[{start + k * 0 + k}]")
    return lines

def gen(enc: int, units: int = 16):
    tables = {
        "T0C": aesutil.T[0], "T1C": aesutil.T[1], "T2C": aesutil.T[2], "T3C": aesutil.T[3],
        "SC": aesutil.SBOX, "S0C": aesutil.S[0], "S1C": aesutil.S[1],
        "S2C": aesutil.S[2], "S3C": aesutil.S[3],
    }
    consts = "\n".join(f"{name} = [{', '.join(str(v) for v in vals)}]" for name, vals in tables.items())

    KEY = bytes(range(16))
    expected = []
    for u in range(units):
        iv = (enc * u).to_bytes(16, "big")
        expected += aesutil.ctr(KEY, iv, enc)
    out_words = []
    for o in expected:
        for c in range(4):
            out_words.append(int.from_bytes(o[4 * c:4 * c + 4], "little"))

    # --- key schedule, SSA (unique binding per step) ---
    ks = []
    ks.append("    rk = StackBuf(44)")
    ks.append("    rk[0] = kb[0]")
    ks.append("    rk[1] = kb[1]")
    ks.append("    rk[2] = kb[2]")
    ks.append("    rk[3] = kb[3]")
    for r in range(10):
        base = 4 * r
        ks.append(f"    bits3 = StackBuf(32)")
        ks.append(f"    hint_decompose_bits(bits3, rk[{base + 3}], 32)")
        ks.append("    for j in unroll(0, 32):")
        ks.append("        bits3[j] = bits3[j] * bits3[j]")
        prev = "bits3[0]"
        for k in range(1, 32):
            ks.append(f"        rb_{r}_{k} = {prev} + bits3[{k}] * const({2**k})")
            prev = f"rb_{r}_{k}"
        ks.append(f"    assert rk[{base + 3}] == {prev}")
        # RotWord bytes: b0 = bits3[8..16), b1 = bits3[16..32), b2 = the wrap of bits3[0..8):
        # byte j of RotWord(w): b3 = w's byte 0 (bits 0..8) etc. Assemble each byte g^byte.
        for tag, start in [("g0", 24), ("g1", 8), ("g2", 16), ("g3", 0)]:
            prev = f"bits3[{start}]"
            for j in range(1, 8):
                ks.append(f"    {tag}_{r}_{j} = {prev} + bits3[{start + j}] * const({2 ** j})")
                prev = f"{tag}_{r}_{j}"
            ks.append(f"    {tag} = {prev}")
        ks.append(f"    sub = tabs[GEN ** 1024 * g1] + tabs[GEN ** 1024 * g2] * const(256) + tabs[GEN ** 1024 * g3] * const(65536) + tabs[GEN ** 1024 * g0] * const(16777216)")
        if r == 9:
            ks.append("    rcon = const(54)")
        elif r == 8:
            ks.append("    rcon = const(27)")
        else:
            ks.append(f"    rcon = const({2 ** r})")
        ks.append(f"    rk[{base + 4}] = rk[{base}] + sub + rcon")
        ks.append(f"    rk[{base + 5}] = rk[{base + 4}] + rk[{base + 1}]")
        ks.append(f"    rk[{base + 6}] = rk[{base + 5}] + rk[{base + 2}]")
        ks.append(f"    rk[{base + 7}] = rk[{base + 6}] + rk[{base + 3}]")
    ks_text = "\n".join(ks)

    guest = f"""# public_input: 0, 0
from snark_lib import *

UNITS = {units}
ENC = {enc}

{consts}

OUTS_C = [{', '.join(str(v) for v in out_words)}]


def main():
    tabs = HeapBuf(2560)
    for b in unroll(0, 256):
        tabs[GEN ** b] = T0C[b]
        tabs[GEN ** (256 + b)] = T1C[b]
        tabs[GEN ** (512 + b)] = T2C[b]
        tabs[GEN ** (768 + b)] = T3C[b]
        tabs[GEN ** (1024 + b)] = SC[b]
        tabs[GEN ** (1280 + b)] = S0C[b]
        tabs[GEN ** (1536 + b)] = S1C[b]
        tabs[GEN ** (1792 + b)] = S2C[b]
        tabs[GEN ** (2048 + b)] = S3C[b]

{ks_text}

    outs = HeapBuf(16 * UNITS)
    for u in unroll(0, UNITS):
        o0 = outs[GEN ** (ENC * u * 4 + 0) * GEN ** 0] \
            # placeholder
    return
"""
    return guest

if __name__ == "__main__":
    enc = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    guest = gen(enc)
    out = pathlib.Path(__file__).parent.parent / "guests" / "aes_prf.py"
    out.write_text(guest)
    print(f"wrote {out} ({len(guest.splitlines())} lines)")
