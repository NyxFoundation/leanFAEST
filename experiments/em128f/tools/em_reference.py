"""Independent EM and consistency arithmetic for differential checking only."""
import importlib.util
import json
import sys
from field_reference import ROOT, constants, mul, words, xor
from reference_check import shake
from vole_reference import reconstruct


def expand_key(key):
    path = ROOT / "tools/reference/aesutil.py"
    spec = importlib.util.spec_from_file_location("faest_aes_util", path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module.expand_key(key)


def vole_hash(q, challenge, delta, u):
    sd = words(challenge[:128]) + [int.from_bytes(challenge[128:], "little")]
    y = [q[0]] * 5
    for value in q[1:646]:
        y = [mul(v, sd[4 + j]) ^ value for j, v in enumerate(y)]
    output = [mul(sd[i], y[0]) ^ y[i + 1] ^ q[646 + i] ^ mul(delta, v)
              for i, v in enumerate(words(u))]
    return b"".join(v.to_bytes(16, "little") for v in output)


def sq_bits(b):
    return [b[0] ^ b[4] ^ b[6], b[4] ^ b[6] ^ b[7], b[1] ^ b[5],
            b[4] ^ b[6] ^ b[7] ^ b[5], b[2] ^ b[4] ^ b[7],
            b[5] ^ b[6], b[3] ^ b[5], b[6] ^ b[7]]


def conjugates(bits, alpha):
    result = []
    for _ in range(8):
        result.append(xor(mul(a, b) for a, b in zip(alpha, bits)))
        bits = sq_bits(bits)
    return result


def forward_sbox(bits, delta7, alpha, zeta):
    x = conjugates(bits, alpha)
    p1 = [mul(x[2 * i], x[2 * i + 1]) for i in range(4)]
    f1 = [mul(zeta[2 * i], x[2 * i + 1]) ^ mul(zeta[2 * i + 1], x[2 * i]) for i in range(4)]
    p2 = [mul(p1[2 * i], p1[2 * i + 1]) for i in range(2)]
    f2 = [mul(f1[2 * i], p1[2 * i + 1]) ^ mul(f1[2 * i + 1], p1[2 * i]) for i in range(2)]
    return mul(f2[0], p2[1]) ^ mul(f2[1], p2[0]) ^ mul(zeta[8], delta7)


def inverse_sbox(bits, delta, alpha):
    affine = [bits[(i + 7) % 8] ^ bits[(i + 5) % 8] ^ bits[(i + 2) % 8]
              ^ (delta if i in (0, 2) else 0) for i in range(8)]
    x = conjugates(affine, alpha)
    out = x[1]
    for v in x[2:]:
        out = mul(out, v)
    return out


def bitmix(a):
    b = [a[7], a[0] ^ a[7], a[1], a[2] ^ a[7], a[3] ^ a[7], *a[4:7]]
    return b


def rounds(w, rk, output, delta, powers, alpha, zeta):
    state = [a ^ b for a, b in zip(w[:128], rk[:128])]
    constraints = []
    for r in range(5):
        sb = [forward_sbox(state[8 * j:8 * j + 8], powers[6], alpha, zeta) for j in range(16)]
        sr = [sb[4 * ((col + row) % 4) + row] for col in range(4) for row in range(4)]
        mixed = [sr[4 * col + row] ^ xor(sr[4 * col:4 * col + 4]) ^
                 mul(alpha[1], sr[4 * col + row] ^ sr[4 * col + (row + 1) % 4])
                 for col in range(4) for row in range(4)]
        key = [xor(mul(alpha[k], rk[(2 * r + 1) * 128 + 8 * j + k]) for k in range(8)) for j in range(16)]
        forward = [v ^ mul(k, powers[5]) for v, k in zip(mixed, key)]
        st = [v ^ k for v, k in zip(output, rk[1280:1408])] if r == 4 else w[128 * (r + 1):128 * (r + 2)]
        reverse = [inverse_sbox(st[8 * (4 * ((col + 4 - row) % 4) + row):
                                 8 * (4 * ((col + 4 - row) % 4) + row) + 8], delta, alpha)
                   for col in range(4) for row in range(4)]
        constraints.extend(a ^ b for a, b in zip(forward, reverse))
        if r < 4:
            doubles = [x for j in range(16) for x in bitmix(st[j * 8:j * 8 + 8])]
            state = [st[col * 32 + row * 8 + bit] ^ xor(st[col * 32 + k * 8 + bit] for k in range(4))
                     ^ doubles[col * 32 + row * 8 + bit] ^ doubles[col * 32 + (row + 1) % 4 * 8 + bit]
                     ^ rk[(2 * r + 2) * 128 + col * 32 + row * 8 + bit]
                     for col in range(4) for row in range(4) for bit in range(8)]
    return constraints


def em(q, signature, pk, delta, challenge):
    alpha, zeta = constants()
    powers = [delta]
    for _ in range(6):
        powers.append(mul(powers[-1], delta))
    w = [v ^ (delta if (signature[1734 + i // 8] >> (i % 8)) & 1 else 0)
         for i, v in enumerate(q[:640])]
    schedule = expand_key(pk[:16])
    rk_bytes = b"".join(v.to_bytes(4, "little") for row in schedule for v in row)
    rk = [delta if (b >> bit) & 1 else 0 for b in rk_bytes for bit in range(8)]
    output = [w[i] ^ (delta if (pk[16 + i // 8] >> (i % 8)) & 1 else 0) for i in range(128)]
    values = [mul(mul(v ^ delta, v), powers[4]) for v in w]
    values.append(mul(mul(w[0], w[1]), powers[4]))
    values.extend(rounds(w, rk, output, delta, powers, alpha, zeta))
    sd = words(challenge[:48]) + [int.from_bytes(challenge[48:], "little")]
    h0, h1 = 0, 0
    for value in values:
        h0, h1 = mul(h0, sd[2]) ^ value, mul(h1, sd[3]) ^ value
    qstar = q[640] ^ xor(mul(q[640 + j], powers[j - 1]) for j in range(1, 6))
    result = mul(sd[0], h0) ^ mul(sd[1], h1) ^ qstar
    result ^= xor(mul(v, powers[j]) for j, v in enumerate(words(signature[1814:1910])))
    return result.to_bytes(16, "little")


def main():
    results = {}
    for vector in ("kat", "independent"):
        pk, msg, sig = [(ROOT / f"inputs/{vector}.{part}.bin").read_bytes() for part in ("pk", "message", "sig")]
        directory = ROOT / f"out/trace-{vector}"
        get = lambda name: (directory / f"{name}.bin").read_bytes()
        reconstructed = reconstruct(sig, get("iv"))
        q, delta = words(reconstructed["Q_row"]), words(reconstructed["Delta"])[0]
        v = vole_hash(q, get("chall_1"), delta, sig[1670:1734])
        assert v == get("v_tilde"), (vector, "v_tilde")
        a0 = em(q, sig, pk, delta, get("chall_2"))
        assert a0 == get("a0_tilde"), (vector, "a0_tilde")
        final = shake(get("chall_2") + a0 + sig[1814:1910] + sig[4166:4170], 11, 16)
        assert final == sig[4134:4150]
        results[vector] = {"v_tilde": v.hex(), "a0_tilde": a0.hex(), "final_challenge": final.hex()}
    (ROOT / "out/em-reference.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
