def boundary_state_hash(state):
    output = StackBuf(2)
    keccak_cells([state[GEN ** i] for i in unroll(0, 9215)], output)
    return output[0], output[1]


def boundary_input(header: StackBuf(12)):
    before = HeapBuf(9215)
    hint_witness(before[0:9215], "state_in")
    h0, h1 = boundary_state_hash(before)
    assert header[6] == h0
    assert header[7] == h1
    if header[4] == 1:
        for pos in mul_range(1, GEN ** 9215):
            assert before[pos] == 0
    return before


def boundary_copy(before, first, stop):
    after = HeapBuf(9215)
    suffix_count = hint_witness("suffix_count")
    assert log(suffix_count) < 9216
    assert suffix_count * stop == GEN ** 9215
    for pos in mul_range(1, first):
        after[pos] = before[pos]
    for offset in mul_range(1, suffix_count):
        pos = stop * offset
        after[pos] = before[pos]
    return after


def boundary_seed_run(before, roots, hidden, iv: StackBuf(4), first, stop, length):
    after = boundary_copy(before, first * first * GEN, stop * stop * GEN)
    tweaks = HeapBuf(2303)
    for i in unroll(0, 2303):
        tweaks[GEN ** i] = const(i)
    tabs = aes_tables()
    for offset in mul_range(1, length):
        parent = first * offset
        tile_expand_node(tabs, after, roots, hidden, iv, parent, tweaks[parent])
    return after


def boundary_commitment_metadata(signature):
    declared = HeapBuf(34)
    for instance in unroll(0, 17):
        for half in unroll(0, 2):
            value = 0
            for byte in unroll(0, 16):
                value += signature[GEN ** (1910 + 32 * instance + 16 * half + byte)] * const(2 ** (8 * byte))
            declared[GEN ** (2 * instance + half)] = value
    metadata = HeapBuf(4608)
    for leaf in unroll(0, 2304):
        if const(leaf // 2176 == 0):
            metadata[GEN ** (2 * leaf)] = const(2303 + leaf % 17)
            metadata[GEN ** (2 * leaf + 1)] = GEN ** (2 * (leaf % 17))
        else:
            metadata[GEN ** (2 * leaf)] = 2303
            metadata[GEN ** (2 * leaf + 1)] = 1
    return declared, metadata


def boundary_commitment_leaf(tabs, before, after, declared, metadata, hidden, iv: StackBuf(4), leaf):
    node = GEN ** 2303 * leaf
    output_at = GEN ** 4607 * leaf * leaf
    if hidden[node] == 0:
        key = seed_words(before[node])
        output = prg_blocks(tabs, key, iv, metadata[leaf * leaf], 2)
        for half in unroll(0, 2):
            value = 0
            for word in unroll(0, 4):
                value += output[4 * half + word] * const(2 ** (32 * word))
            after[output_at * GEN ** half] = value
    else:
        declared_at = metadata[leaf * leaf * GEN]
        after[output_at] = declared[declared_at]
        after[output_at * GEN] = declared[declared_at * GEN]
    return


def boundary_commitment_run(before, hidden, iv: StackBuf(4), signature, chunk):
    first = chunk ** 64
    stop = first * GEN ** 64
    if chunk == 1:
        for pos in mul_range(GEN ** 4607, GEN ** 9215):
            assert before[pos] == 0
    after = boundary_copy(before, GEN ** 4607 * first * first, GEN ** 4607 * stop * stop)
    declared, metadata = boundary_commitment_metadata(signature)
    tabs = aes_tables()
    for offset in mul_range(1, GEN ** 64):
        leaf = first * offset
        boundary_commitment_leaf(tabs, before, after, declared, metadata, hidden, iv, leaf)
    return after


def boundary_finish(header: StackBuf(12), after):
    h0, h1 = boundary_state_hash(after)
    assert header[8] == h0
    assert header[9] == h1
    return


def bavc_boundary_chunk(header: StackBuf(12), roots, hidden, iv: StackBuf(4), signature):
    before = boundary_input(header)
    phase = hint_witness("phase_mode")
    if phase == 0:
        assert log(header[4]) < 36
        first = header[4] ** 64
        if header[4] == GEN ** 35:
            after = boundary_seed_run(before, roots, hidden, iv, first, GEN ** 2303, GEN ** 63)
            boundary_finish(header, after)
        else:
            after = boundary_seed_run(before, roots, hidden, iv, first, first * GEN ** 64, GEN ** 64)
            boundary_finish(header, after)
    else:
        assert phase == 1
        chunk = hint_witness("commitment_chunk")
        assert log(chunk) < 36
        assert header[4] == chunk * GEN ** 36
        after = boundary_commitment_run(before, hidden, iv, signature, chunk)
        boundary_finish(header, after)
    return
