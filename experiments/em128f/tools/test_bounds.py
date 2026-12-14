"""Check the equivalent Boolean exponent bound with external witness values."""
import json
from test_guests import ROOT, RESULTS, check


def powers():
    out, value = [], 1
    for _ in range(513):
        out.append(value)
        value = ((value << 1) & ((1 << 64) - 1)) ^ (27 if value >> 63 else 0)
    return out


def main():
    name = "byte-exponent-bound"
    source = "from snark_lib import *\n" + (ROOT / "dsl/range_balanced.py").read_text()
    source += """
def main():
    values = StackBuf(256)
    hint_witness(values, "values")
    for i in unroll(0, 256):
        byte_exponent_bound(values[i])
    public = 1
    public[1] = 1
    public[GEN] = 1
    return
"""
    (ROOT / f"guest/{name}.py").write_text(source)
    p = powers()
    values = p[:256]
    cases = [("all-256-values", None), ("exponent-256", p[256]),
             ("exponent-512", p[512]), ("zero", 0), ("high-limb", 1 << 64)]
    for label, value in cases:
        data = {"public_input": ["1", "1"], "witness": {"values": [list(map(str, values))]}}
        if value is not None:
            data["witness"]["values"][0][7] = str(value)
        path = ROOT / f"inputs/bounds-{label}.json"
        path.write_text(json.dumps(data) + "\n")
        check(f"bounds-{label}", name, path, value is None)


if __name__ == "__main__":
    try:
        main()
    finally:
        (ROOT / "out/bounds-tests.json").write_text(json.dumps(RESULTS, indent=2) + "\n")
