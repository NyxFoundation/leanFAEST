"""BAVC relation tests; an accepted BAVC is not an accepted FAEST signature."""
import hashlib
import json
import random
from reference_check import openings
from test_guests import ROOT, RESULTS, check


def run_mutation(name, mutate, expected=False, rebind=False):
    data = json.loads((ROOT / "inputs/bavc-paired-kat.json").read_text())
    mutate(data["witness"])
    if rebind:
        witness = data["witness"]
        msg = bytes(map(int, witness["message"][0]))
        tag = b"FAEST-EM-128f-v3:bavc-only\0" + len(msg).to_bytes(8, "little")
        packed = b"".join(bytes(map(int, witness[k][0])) for k in
                          ("pk", "message", "signature", "mu", "iv", "hcom"))
        digest = hashlib.shake_128(tag + packed).digest(32)
        witness["commitment"] = [list(map(str, digest))]
        data["public_input"] = [str(int.from_bytes(digest[i:i + 16], "little"))
                                for i in (0, 16)]
    path = ROOT / f"inputs/bavc-negative-{name}.json"
    path.write_text(json.dumps(data) + "\n")
    check(f"bavc-{name}", "bavc-paired-kat", path, expected)


def flip(stream, index):
    def change(witness):
        witness[stream][0][index] = str(int(witness[stream][0][index]) ^ 1)
    return change


def swap_openings(witness):
    sig = witness["signature"][0]
    sig[2454:2486] = sig[2470:2486] + sig[2454:2470]


def too_many_openings(witness):
    rng = random.Random(2807)
    sig = bytearray(map(int, witness["signature"][0]))
    for _ in range(10000):
        sig[4134:4149] = rng.randbytes(15)
        try:
            openings(sig)
        except ValueError as error:
            if str(error) == "too many BAVC openings":
                witness["signature"][0] = list(map(str, sig))
                return
    raise AssertionError("no over-limit test challenge found")


def main():
    for vector in ("kat", "independent"):
        name = f"bavc-paired-{vector}"
        check(name, name, ROOT / f"inputs/{name}.json", True)
    run_mutation("opening-reordered", swap_openings, rebind=True)
    run_mutation("opening-seed-changed", flip("signature", 2454), rebind=True)
    run_mutation("missing-commitment-changed", flip("signature", 1910), rebind=True)
    run_mutation("padding-nonzero", flip("signature", 4133), rebind=True)
    run_mutation("challenge-grinding-bits", flip("signature", 4149), rebind=True)
    run_mutation("opening-count-over-limit", too_many_openings, rebind=True)
    run_mutation("hcom-advice-changed", flip("hcom", 31), rebind=True)
    run_mutation("short-signature", lambda w: w["signature"][0].pop())
    # A bit outside this partial relation must not be advertised as verified.
    run_mutation("invalid-signature-rebound-accepts", flip("signature", 0),
                 expected=True, rebind=True)


if __name__ == "__main__":
    try:
        main()
    finally:
        (ROOT / "out/bavc-tests.json").write_text(json.dumps(RESULTS, indent=2) + "\n")
