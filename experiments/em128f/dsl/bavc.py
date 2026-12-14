def mark_instance(hidden, bits: StackBuf(128), instance: Const, depth: Const, start: Const):
    for leaf in unroll(0, 2 ** depth):
        selected = 1
        for bit in unroll(0, depth):
            selected *= bits[start + bit] + const(1 - (leaf // (2 ** bit)) % 2)
        if const(leaf // 128 == 0):
            position = const(2303 + 17 * leaf + instance)
        else:
            position = const(2303 + 17 * 128 + (leaf - 128) + instance)
        hidden[GEN ** position] = selected
    return


def check_opening_padding(keys, cursor):
    if cursor != GEN ** 420:
        for word in unroll(0, 4):
            assert keys[cursor * GEN ** word] == 0
        check_opening_padding(keys, cursor * GEN ** 4)
    return


def opening_roots(hidden, signature):
    keys = HeapBuf(424)
    for root in unroll(0, 105):
        for word in unroll(0, 4):
            packed = 0
            for byte in unroll(0, 4):
                packed += signature[GEN ** (2454 + root * 16 + word * 4 + byte)] * const(2 ** (8 * byte))
            keys[GEN ** (root * 4 + word)] = packed
    for word in unroll(0, 4):
        keys[GEN ** (420 + word)] = 0
    roots = HeapBuf(18428)
    for word in unroll(0, 4):
        roots[GEN ** word] = 0
    cursor = 1
    for reverse in unroll(0, 2303):
        parent = const(2302 - reverse)
        left = hidden[GEN ** (2 * parent + 1)]
        right = hidden[GEN ** (2 * parent + 2)]
        hidden[GEN ** parent] = left + right + left * right
        take_left = (1 + left) * right
        take_right = (1 + right) * left
        for word in unroll(0, 4):
            value = keys[cursor * GEN ** word]
            roots[GEN ** (8 * parent + 4 + word)] = take_left * value
            roots[GEN ** (8 * parent + 8 + word)] = take_right * value
        cursor *= 1 + (left + right) * (1 + GEN ** 4)
    assert log(cursor) < 421
    check_opening_padding(keys, cursor)
    return roots


def expand_node(tabs, nodes, roots, hidden, iv: StackBuf(4), node, key_at, tweak):
    child = key_at * key_at * GEN ** 4
    if hidden[node] == 0:
        key = [nodes[key_at], nodes[key_at * GEN], nodes[key_at * GEN ** 2], nodes[key_at * GEN ** 3]]
        output = prg_blocks(tabs, key, iv, tweak, 2)
        for word in unroll(0, 8):
            nodes[child * GEN ** word] = output[word]
    else:
        for word in unroll(0, 8):
            nodes[child * GEN ** word] = roots[child * GEN ** word]
    return


def commitment_leaf(tabs, nodes, hidden, declared: StackBuf(4), iv: StackBuf(4), node, key_at, tweak):
    key = [nodes[key_at], nodes[key_at * GEN], nodes[key_at * GEN ** 2], nodes[key_at * GEN ** 3]]
    output = prg_blocks(tabs, key, iv, tweak, 2)
    missing = hidden[node]
    result = StackBuf(4)
    for lane in unroll(0, 4):
        computed = output[2 * lane] + output[2 * lane + 1] * 4294967296
        result[lane] = (1 + missing) * computed + missing * declared[lane]
    return result


def h1_lanes(data, count: Const):
    state = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    for block in unroll(0, (count + 21) // 21):
        lanes = StackBuf(21)
        for lane in unroll(0, 21):
            value = 0
            if const((block * 21 + lane) // count == 0):
                value = data[GEN ** (block * 21 + lane)]
            if const(block * 21 + lane == count):
                value = const(1 + 31 * 256)
            if const(block == (count + 21) // 21 - 1):
                if const(lane == 20):
                    value += const(2 ** 63)
            lanes[lane] = value
        block_in = StackBuf(13)
        for cell in unroll(0, 8):
            block_in[cell] = state[cell] + lanes[2 * cell] + 18446744073709551616 * lanes[2 * cell + 1]
        block_in[8] = state[8] + lanes[16]
        block_in[9] = state[9] + lanes[17] + 18446744073709551616 * lanes[18]
        block_in[10] = state[10] + lanes[19] + 18446744073709551616 * lanes[20]
        block_in[11] = state[11]
        block_in[12] = state[12]
        next_state = StackBuf(13)
        keccak_row([block_in[0], block_in[1], block_in[2], block_in[3], block_in[4], block_in[5], block_in[6], block_in[7], block_in[8]], next_state, cap=block_in[9:13], out_all=1)
        state = next_state
    output = StackBuf(4)
    for cell in unroll(0, 2):
        limbs = StackBuf(2)
        hint_f128_limbs(limbs, state[cell])
        assert_in_k(limbs[0], limbs[1])
        assert state[cell] == limbs[0] + 18446744073709551616 * limbs[1]
        output[2 * cell] = limbs[0]
        output[2 * cell + 1] = limbs[1]
    return output


def commitment_instance(tabs, nodes, hidden, signature, iv: StackBuf(4), instance: Const, size: Const):
    declared = StackBuf(4)
    for lane in unroll(0, 4):
        value = 0
        for byte in unroll(0, 8):
            value += signature[GEN ** (1910 + 32 * instance + 8 * lane + byte)] * const(2 ** (8 * byte))
        declared[lane] = value
    # A Const parameter is substituted after parsing: this is a dynamic size,
    # encoded as g^cells, not as the integer cell count.
    commitments = HeapBuf(GEN ** (size * 4))
    for leaf in unroll(0, size):
        if const(leaf // 128 == 0):
            position = const(2303 + 17 * leaf + instance)
        else:
            position = const(2303 + 17 * 128 + (leaf - 128) + instance)
        values = commitment_leaf(tabs, nodes, hidden, declared, iv, GEN ** position, GEN ** (4 * position), const(2303 + instance))
        for lane in unroll(0, 4):
            commitments[GEN ** (4 * leaf + lane)] = values[lane]
    output = h1_lanes(commitments, size * 4)
    return output
