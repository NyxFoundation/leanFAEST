"""Independent native differential checks; none of these checks are guest constraints."""
import collections
import hashlib
import json
import pathlib
import struct
import time
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import cryptography

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAU, TAU1, K, LEAVES = 17, 1, 8, 2304
DECOM, CHALLENGE = 1910, 4134


def shake(data, domain, count):
    return hashlib.shake_128(data + bytes([domain])).digest(count)


def prg(key, iv, tweak, size):
    if len(key) != 16 or len(iv) != 16 or not 0 <= tweak < 2**32 or size < 0:
        raise ValueError("invalid PRG arguments")
    words = list(struct.unpack("<4I", iv))
    words[3] = (words[3] + tweak) % 2**32
    blocks = b"".join(struct.pack("<4I", (words[0] + i) % 2**32, *words[1:])
                       for i in range((size + 15) // 16))
    encryptor = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return (encryptor.update(blocks) + encryptor.finalize())[:size]


def pos_in_tree(instance, leaf):
    if leaf < 128:
        return LEAVES - 1 + TAU * leaf + instance
    return LEAVES - 1 + TAU * 128 + TAU1 * (leaf & 127) + instance


def openings(signature):
    if len(signature) != 4170 or signature[4149] != 0:
        raise ValueError("bad signature size or grinding bits")
    challenge = int.from_bytes(signature[CHALLENGE:CHALLENGE + 16], "little")
    indices, cursor = [], 0
    for instance in range(TAU):
        depth = K if instance < TAU1 else K - 1
        indices.append((challenge >> cursor) & ((1 << depth) - 1))
        cursor += depth
    hidden = [False] * (2 * LEAVES - 1)
    for i, j in enumerate(indices):
        hidden[pos_in_tree(i, j)] = True
    nodes = {}
    cursor = DECOM + TAU * 32
    for parent in range(LEAVES - 2, -1, -1):
        left, right = 2 * parent + 1, 2 * parent + 2
        hidden[parent] = hidden[left] or hidden[right]
        if hidden[left] != hidden[right]:
            if cursor + 16 > CHALLENGE:
                raise ValueError("too many BAVC openings")
            nodes[right if hidden[left] else left] = signature[cursor:cursor + 16]
            cursor += 16
    if any(signature[cursor:CHALLENGE]):
        raise ValueError("nonzero BAVC opening padding")
    return indices, nodes, hidden


def bavc(signature, iv):
    indices, nodes, hidden = openings(signature)
    opening_count = len(nodes)
    internal_count = 0
    for parent in range(LEAVES - 1):
        if parent in nodes:
            expanded = prg(nodes[parent], iv, parent, 32)
            nodes[2 * parent + 1] = expanded[:16]
            nodes[2 * parent + 2] = expanded[16:]
            internal_count += 1
    hashes, seeds = [], []
    for i, missing in enumerate(indices):
        commitments = []
        for leaf in range(256 if i < TAU1 else 128):
            if leaf == missing:
                commitments.append(signature[DECOM + 32 * i:DECOM + 32 * (i + 1)])
            else:
                node = pos_in_tree(i, leaf)
                if hidden[node] or node not in nodes:
                    raise ValueError("uncovered BAVC leaf")
                seed = nodes[node]
                seeds.append(seed)
                commitments.append(prg(seed, iv, i + LEAVES - 1, 32))
        hashes.append(shake(b"".join(commitments), 1, 32))
    return shake(b"".join(hashes), 1, 32), {
        "indices": indices, "opening_count": opening_count, "internal_prg_calls": internal_count,
        "leaf_prg_calls": len(seeds), "reconstructed_seed_sha256": hashlib.sha256(b"".join(seeds)).hexdigest()}


def check_prg_trace(path):
    data = path.read_bytes()
    cursor, count, blocks = 0, 0, 0
    sizes = collections.Counter()
    first = None
    while cursor < len(data):
        if len(data) - cursor < 44:
            raise ValueError("truncated PRG record header")
        kind, tweak, size = struct.unpack_from("<III", data, cursor)
        key, iv = data[cursor + 12:cursor + 28], data[cursor + 28:cursor + 44]
        output = data[cursor + 44:cursor + 44 + size]
        if kind not in (0, 2, 4) or not 0 < size <= 4096 or len(output) != size:
            raise ValueError("invalid PRG record")
        if output != prg(key, iv, tweak, size):
            raise AssertionError(f"PRG byte semantics mismatch at record {count}")
        if first is None:
            first = {"key": key.hex(), "iv": iv.hex(), "tweak": tweak,
                     "bytes": size, "output": output.hex()}
        cursor += 44 + size
        count += 1
        blocks += (size + 15) // 16
        sizes[f"kind_{kind}_bytes_{size}"] += 1
    return {"records": count, "aes_blocks": blocks, "shapes": dict(sizes), "first": first}


def check_transcript(vector):
    directory = ROOT / f"out/trace-{vector}"
    get = lambda name: (directory / f"{name}.bin").read_bytes()
    pk, msg, sig = [(ROOT / f"inputs/{vector}.{part}.bin").read_bytes()
                    for part in ("pk", "message", "sig")]
    mu = shake(pk + msg, 8, 32)
    iv = shake(sig[4150:4166] + mu, 4, 16)
    hcom, stats = bavc(sig, iv)
    c1 = shake(mu + hcom + sig[:1670] + sig[4150:4166], 9, 136)
    c2 = shake(c1 + sig[1670:1734] + get("v_tilde") + sig[1734:1814], 10, 56)
    c3 = shake(c2 + get("a0_tilde") + sig[1814:1910] + sig[4166:4170], 11, 16)
    for name, value in (("mu", mu), ("iv", iv), ("hcom", hcom), ("chall_1", c1),
                        ("chall_2", c2), ("chall_3_computed", c3)):
        if get(name) != value:
            raise AssertionError(f"{vector}: {name} disagrees with pinned C verifier")
    if c3 != sig[4134:4150] or get("Q_row")[640 * 16:] != get("q_bar"):
        raise AssertionError("final challenge or matrix layout mismatch")
    stats["prg_trace"] = check_prg_trace(directory / "prg.bin")
    stats["trace_files"] = {file.name: {"bytes": file.stat().st_size,
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest()} for file in sorted(directory.glob("*.bin"))}
    return stats


def main():
    started = time.monotonic_ns()
    result = {"scope": "native differential checks only", "cryptography_version": cryptography.__version__}
    for vector in ("kat", "independent"):
        result[vector] = check_transcript(vector)
    result["elapsed_ns"] = time.monotonic_ns() - started
    (ROOT / "out/reference-check.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
