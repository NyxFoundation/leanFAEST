# Keccak-PRG variant (not FAEST): PRG(key, iv, tweak) = SHAKE128(key || iv || tweak_le32),
# one KECCAK row per call. Seeds and PRG outputs stay in 16-byte cells, the
# permutation's own layout, so no per-call bit decomposition is needed.
@inline
def prg_keccak(key, ivc, tail):
    # tail = tweak + 0x1f * 2**32: the tweak bytes followed by SHAKE padding at byte 36.
    input = [key, ivc, tail, 0, 0, 0, 0, 0, 0, 0, 170141183460469231731687303715884105728, 0, 0]
    output = StackBuf(13)
    keccak_row(input[0:9], output, cap=input[9:13], out_all=1)
    return output


def check_opening_padding_k(keys, cursor):
    if cursor != GEN ** 105:
        assert keys[cursor] == 0
        check_opening_padding_k(keys, cursor * GEN)
    return


def opening_roots_k(hidden, signature):
    keys = HeapBuf(106)
    for root in unroll(0, 105):
        packed = 0
        for byte in unroll(0, 16):
            packed += signature[GEN ** (2454 + root * 16 + byte)] * const(2 ** (8 * byte))
        keys[GEN ** root] = packed
    keys[GEN ** 105] = 0
    roots = HeapBuf(4607)
    roots[GEN ** 0] = 0
    cursor = 1
    for reverse in unroll(0, 2303):
        parent = const(2302 - reverse)
        left = hidden[GEN ** (2 * parent + 1)]
        right = hidden[GEN ** (2 * parent + 2)]
        hidden[GEN ** parent] = left + right + left * right
        value = keys[cursor]
        roots[GEN ** (2 * parent + 1)] = (1 + left) * right * value
        roots[GEN ** (2 * parent + 2)] = (1 + right) * left * value
        cursor *= 1 + (left + right) * (1 + GEN)
    assert log(cursor) < 106
    check_opening_padding_k(keys, cursor)
    return roots


def expand_node_k(nodes, roots, hidden, ivc, node, tail):
    child = node * node * GEN
    if hidden[node] == 0:
        output = prg_keccak(nodes[node], ivc, tail)
        nodes[child] = output[0]
        nodes[child * GEN] = output[1]
    else:
        nodes[child] = roots[child]
        nodes[child * GEN] = roots[child * GEN]
    return


def commitment_leaf_k(nodes, hidden, declared: StackBuf(4), ivc, node, tail):
    output = prg_keccak(nodes[node], ivc, tail)
    missing = hidden[node]
    result = StackBuf(4)
    for cell in unroll(0, 2):
        limbs = StackBuf(2)
        hint_f128_limbs(limbs, output[cell])
        assert_in_k(limbs[0], limbs[1])
        assert output[cell] == limbs[0] + 18446744073709551616 * limbs[1]
        for lane in unroll(0, 2):
            result[2 * cell + lane] = (1 + missing) * limbs[lane] + missing * declared[2 * cell + lane]
    return result


def commitment_instance_k(nodes, hidden, signature, ivc, instance: Const, size: Const):
    declared = StackBuf(4)
    for lane in unroll(0, 4):
        value = 0
        for byte in unroll(0, 8):
            value += signature[GEN ** (1910 + 32 * instance + 8 * lane + byte)] * const(2 ** (8 * byte))
        declared[lane] = value
    commitments = HeapBuf(GEN ** (size * 4))
    for leaf in unroll(0, size):
        if const(leaf // 128 == 0):
            position = const(2303 + 17 * leaf + instance)
        else:
            position = const(2303 + 17 * 128 + (leaf - 128) + instance)
        values = commitment_leaf_k(nodes, hidden, declared, ivc, GEN ** position, const(2303 + instance + 31 * 4294967296))
        for lane in unroll(0, 4):
            commitments[GEN ** (4 * leaf + lane)] = values[lane]
    output = h1_lanes(commitments, size * 4)
    return output


def vole_leaf_k(nodes, hidden, ivc, delta: StackBuf(8), leaf_bits: StackBuf(8), node, tail, previous):
    expanded = prg_keccak(nodes[node], ivc, tail)
    present = 1 + hidden[node]
    result = HeapBuf(48)
    for bit in unroll(0, 8):
        select = present * (delta[bit] + leaf_bits[bit])
        for cell in unroll(0, 6):
            result[GEN ** (bit * 6 + cell)] = previous[GEN ** (bit * 6 + cell)] + select * expanded[cell]
    return result


def vole_instance_k(nodes, hidden, ivc, challenge_bits: StackBuf(128), signature, rawc, instance: Const, depth: Const, start: Const):
    delta = StackBuf(8)
    for bit in unroll(0, depth):
        delta[bit] = challenge_bits[start + bit]
    for bit in unroll(depth, 8):
        delta[bit] = 0
    accum = HeapBuf(48)
    for cell in unroll(0, 48):
        accum[GEN ** cell] = 0
    for leaf in unroll(0, 2 ** depth):
        leaf_bits = StackBuf(8)
        for bit in unroll(0, 8):
            leaf_bits[bit] = const((leaf // (2 ** bit)) % 2)
        if const(leaf // 128 == 0):
            position = const(2303 + 17 * leaf + instance)
        else:
            position = const(2303 + 17 * 128 + (leaf - 128) + instance)
        accum = vole_leaf_k(nodes, hidden, ivc, delta, leaf_bits, GEN ** position, const(2147483648 + instance + 31 * 4294967296), accum)
    # The 80-byte correction covers cells 0..4; cell 5 (mask bits) is uncorrected.
    correction = StackBuf(5)
    for cell in unroll(0, 5):
        value = 0
        if const(instance != 0):
            for byte in unroll(0, 16):
                value += signature[GEN ** ((instance - 1) * 80 + cell * 16 + byte)] * const(2 ** (8 * byte))
        correction[cell] = value
    for bit in unroll(0, depth):
        for cell in unroll(0, 6):
            value = accum[GEN ** (bit * 6 + cell)]
            if const(cell // 5 == 0):
                value += delta[bit] * correction[cell]
            rawc[GEN ** ((start + bit) * 6 + cell)] = value
    return


def check_raw_column_k(rawc, advice, raw):
    # Pins the 90 pinned advice bytes to the PRG-derived cells; vole_linear then
    # range-checks every advice byte. Bytes 90..95 are discarded PRG output.
    for cell in unroll(0, 5):
        expected = 0
        for byte in unroll(0, 16):
            expected += advice[GEN ** (16 * cell + byte)] * const(2 ** (8 * byte))
        assert rawc[GEN ** cell] == expected
    limbs = StackBuf(2)
    hint_f128_limbs(limbs, rawc[GEN ** 5])
    assert_in_k(limbs[0], limbs[1])
    assert rawc[GEN ** 5] == limbs[0] + 18446744073709551616 * limbs[1]
    low = 0
    for byte in unroll(0, 8):
        low += advice[GEN ** (80 + byte)] * const(2 ** (8 * byte))
    assert limbs[0] == low
    bits = StackBuf(64)
    hint_decompose_bits(bits, limbs[1], 64)
    rebuilt = 0
    tail = 0
    for bit in unroll(0, 64):
        bits[bit] = bits[bit] * bits[bit]
        rebuilt += bits[bit] * const(2 ** bit)
    for bit in unroll(0, 16):
        tail += bits[bit] * const(2 ** bit)
    assert limbs[1] == rebuilt
    assert tail == advice[GEN ** 88] + 256 * advice[GEN ** 89]
    # vole_linear's H5 gate hash reads only the first four 32-bit words of each column.
    for word in unroll(0, 4):
        value = 0
        for byte in unroll(0, 4):
            value += advice[GEN ** (4 * word + byte)] * const(2 ** (8 * byte))
        raw[GEN ** word] = value
    return
