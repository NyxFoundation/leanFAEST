def unpack_bits(byte):
    bits = StackBuf(8)
    hint_decompose_bits(bits, byte, 8)
    packed = 0
    for bit in unroll(0, 8):
        bits[bit] = bits[bit] * bits[bit]
        packed += bits[bit] * const(2 ** bit)
    assert packed == byte
    return bits


def unpack_raw(raw_advice):
    bits = HeapBuf(86400)
    for column in mul_range(1, GEN ** 120):
        for byte in unroll(0, 90):
            unpacked = unpack_bits(raw_advice[column ** 90 * GEN ** byte])
            for bit in unroll(0, 8):
                bits[column ** 720 * GEN ** (byte * 8 + bit)] = unpacked[bit]
    return bits


def crt_row(bits, position):
    value = 0
    for column in unroll(0, 120):
        value += bits[position * GEN ** (column * 720)] * CRT_COLUMNS[column]
    return value


def tree_mask(bits, mask: Const):
    combined = 0
    for instance in unroll(0, 17):
        if const(instance == 0):
            depth = const(8)
            start = const(0)
        else:
            depth = const(7)
            start = const(8 + 7 * (instance - 1))
        for degree in unroll(0, depth):
            for bit in unroll(0, depth):
                combined += bits[GEN ** ((start + bit) * 720 + 640 + mask * 8 + degree)] * TREE_REDUCED[instance * 15 + degree + bit]
    return combined


def h5_gate(raw, iv: StackBuf(4), gate: Const, coefficients: Const):
    words = StackBuf(4)
    for word in unroll(0, 4):
        value = 0
        for column in unroll(0, 120):
            if const((coefficients // (2 ** column)) % 2 == 1):
                value += raw[GEN ** (column * 24 + word)]
        words[word] = value
    input = [iv[0] + iv[1] * 4294967296 + iv[2] * 18446744073709551616 + iv[3] * 79228162514264337593543950336, const(gate) + words[0] * 4294967296 + words[1] * 18446744073709551616 + words[2] * 79228162514264337593543950336, words[3] + 5 * 4294967296 + 31 * 1099511627776, 0, 0, 0, 0, 0, 0, 0, 170141183460469231731687303715884105728, 0, 0]
    output = StackBuf(13)
    keccak_row(input[0:9], output, cap=input[9:13], out_all=1)
    bits = StackBuf(128)
    hint_decompose_bits(bits, output[0], 128)
    packed = 0
    for bit in unroll(0, 128):
        bits[bit] = bits[bit] * bits[bit]
        packed += bits[bit] * const(2 ** bit)
    assert packed == output[0]
    result = StackBuf(10)
    for bit in unroll(0, 10):
        result[bit] = bits[bit]
    return result


def gate_mask(raw, iv: StackBuf(4), challenge_bits: StackBuf(128), c_bits, accumulator, gate: Const, coefficients: Const):
    h = h5_gate(raw, iv, gate, coefficients)
    gamma = 0
    for column in unroll(0, 120):
        if const((coefficients // (2 ** column)) % 2 == 1):
            gamma += challenge_bits[column]
    output = HeapBuf(10)
    for mask in unroll(0, 10):
        q = h[mask] + gamma * c_bits[GEN ** (mask * 312 + gate)]
        output[GEN ** mask] = accumulator[GEN ** mask] + q * GATE_COLUMNS[gate]
    return output


def vole_linear(raw, raw_advice, signature, iv: StackBuf(4), challenge_bits: StackBuf(128)):
    c_bits = HeapBuf(3120)
    initial = HeapBuf(10)
    q = HeapBuf(650)
    for byte in unroll(0, 390):
        bits = unpack_bits(signature[GEN ** (1280 + byte)])
        for bit in unroll(0, 8):
            c_bits[GEN ** (8 * byte + bit)] = bits[bit]
    for mask in unroll(0, 10):
        initial[GEN ** mask] = 0
    accum = initial
    for gate in unroll(0, 312):
        accum = gate_mask(raw, iv, challenge_bits, c_bits, accum, gate, G_COEFFICIENTS[gate])
    all_bits = unpack_raw(raw_advice)
    for position in mul_range(1, GEN ** 640):
        q[position] = crt_row(all_bits, position)
    for mask in unroll(0, 10):
        q[GEN ** (640 + mask)] = tree_mask(all_bits, mask) + accum[GEN ** mask]
    delta = 0
    for bit in unroll(0, 120):
        delta += challenge_bits[bit] * CRT_COLUMNS[bit]
    return q, delta
