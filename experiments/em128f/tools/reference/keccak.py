"""Keccak-256 (Ethereum padding 0x01) for the generators; checked against leanVM's keccak256 crate."""

RC = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
]
ROT = [
    [0, 36, 3, 41, 18],
    [1, 44, 10, 45, 2],
    [62, 6, 43, 15, 61],
    [28, 55, 25, 21, 56],
    [27, 20, 39, 8, 14],
]
MASK = (1 << 64) - 1

def _rol(x, n):
    n %= 64
    return ((x << n) | (x >> (64 - n))) & MASK if n else x

def _keccak_f(state):
    for rnd in range(24):
        # theta
        c = [state[x][0] ^ state[x][1] ^ state[x][2] ^ state[x][3] ^ state[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for z in range(5):
                state[x][z] ^= d[x]
        # rho & pi
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for z in range(5):
                b[z][(2 * x + 3 * z) % 5] = _rol(state[x][z], ROT[x][z])
        # chi
        for x in range(5):
            for z in range(5):
                state[x][z] = b[x][z] ^ ((~b[(x + 1) % 5][z]) & b[(x + 2) % 5][z] & MASK)
        state[0][0] ^= RC[rnd]

def _pad(msg):
    rate = 136
    padded = bytearray(msg)
    padded.append(0x01)
    while len(padded) % rate != 0:
        padded.append(0x00)
    padded[-1] |= 0x80
    return bytes(padded)

def keccak256(msg: bytes) -> bytes:
    state = [[0] * 5 for _ in range(5)]
    for i0 in range(0, len(padded_msg := _pad(msg)), 136):
        block = padded_msg[i0:i0 + 136]
        for i in range(17):
            lo = int.from_bytes(block[i * 8:i * 8 + 4], "little")
            hi = int.from_bytes(block[i * 8 + 4:i * 8 + 8], "little")
            # lane (x, z) with x = i % 5, z = i // 5
            state[i % 5][i // 5] ^= lo | (hi << 32)
        _keccak_f(state)
    out = bytearray()
    for i in range(4):
        lane = state[i % 5][i // 5] & MASK
        out += lane.to_bytes(8, "little")
    return bytes(out[:32])

if __name__ == "__main__":
    # Ethereum's reference: keccak256("") = c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfadfa4a46f1e
    for msg, want in [
        (b"", "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"),
        (b"abc", "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45"),
    ]:
        assert keccak256(msg).hex() == want, (keccak256(msg).hex(), want)
    print("keccak-256 vectors OK")
