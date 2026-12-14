def seed_words(seed):
    bits = StackBuf(128)
    hint_decompose_bits(bits, seed, 128)
    words = StackBuf(4)
    rebuilt = 0
    for word in unroll(0, 4):
        packed = 0
        for bit in unroll(0, 32):
            bits[32 * word + bit] = bits[32 * word + bit] * bits[32 * word + bit]
            packed += bits[32 * word + bit] * const(2 ** bit)
        words[word] = packed
        rebuilt += packed * const(2 ** (32 * word))
    assert rebuilt == seed
    return words


def tile_expand_node(tabs, nodes, roots, hidden, iv: StackBuf(4), node, tweak):
    child = node * node * GEN
    if hidden[node] == 0:
        key = seed_words(nodes[node])
        output = prg_blocks(tabs, key, iv, tweak, 2)
        for half in unroll(0, 2):
            value = 0
            for word in unroll(0, 4):
                value += output[half * 4 + word] * const(2 ** (32 * word))
            nodes[child * GEN ** half] = value
    else:
        for half in unroll(0, 2):
            value = 0
            for word in unroll(0, 4):
                value += roots[(child * GEN ** half) ** 4 * GEN ** word] * const(2 ** (32 * word))
            nodes[child * GEN ** half] = value
    return


def tile_state_hash(nodes):
    out = StackBuf(2)
    keccak_cells([nodes[GEN ** i] for i in unroll(0, 4607)], out)
    return out[0], out[1]


def seed_tree_chunk(header: StackBuf(12), roots, hidden, iv: StackBuf(4)):
    first = header[4] ** 64
    if header[4] == GEN ** 35:
        seed_tree_run(header, roots, hidden, iv, first, GEN ** 2303, GEN ** 63)
    else:
        seed_tree_run(header, roots, hidden, iv, first, first * GEN ** 64, GEN ** 64)
    return


def seed_tree_run(header: StackBuf(12), roots, hidden, iv: StackBuf(4), first, stop, length):
    before = HeapBuf(4607)
    hint_witness(before[0:4607], "state_in")
    in0, in1 = tile_state_hash(before)
    assert header[6] == in0
    assert header[7] == in1
    if header[4] == 1:
        for pos in mul_range(1, GEN ** 4607):
            assert before[pos] == 0
    nodes = HeapBuf(4607)
    prefix_stop = first * first * GEN
    suffix_start = stop * stop * GEN
    suffix_count = hint_witness("suffix_count")
    assert log(suffix_count) < 4608
    assert suffix_count * suffix_start == GEN ** 4607
    for pos in mul_range(1, prefix_stop):
        nodes[pos] = before[pos]
    for offset in mul_range(1, suffix_count):
        pos = suffix_start * offset
        nodes[pos] = before[pos]
    tweaks = HeapBuf(2303)
    for i in unroll(0, 2303):
        tweaks[GEN ** i] = const(i)
    tabs = aes_tables()
    for offset in mul_range(1, length):
        parent = first * offset
        tile_expand_node(tabs, nodes, roots, hidden, iv, parent, tweaks[parent])
    out0, out1 = tile_state_hash(nodes)
    assert header[8] == out0
    assert header[9] == out1
    return
