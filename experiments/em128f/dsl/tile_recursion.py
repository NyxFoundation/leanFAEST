def tile_header_check(header: StackBuf(12)):
    assert header[2] == 1
    assert header[3] == GEN ** 36
    assert log(header[4]) < 36
    assert log(header[5]) < 37
    assert header[10] == 0
    assert header[11] == TILE_DOMAIN
    return


def tile_statement(iv0, iv1, header: StackBuf(12), defer):
    hashed = StackBuf(2)
    keccak_cells(header, hashed)
    pi0, pi1 = statement_digest(iv0, iv1, hashed[0], hashed[1], 0, 0, 0, 0, defer)
    return pi0, pi1


def main():
    header = StackBuf(12)
    hint_witness(header, "tile_header")
    tile_header_check(header)
    iv = StackBuf(2)
    hint_witness(iv, "fiat_shamir_iv")
    defer = HeapBuf(DEFER_STMT_CELLS)
    mode = hint_witness("node_mode")
    if mode == 0:
        assert header[5] == header[4] * GEN
        faest_bavc_tile(header)
        for k in unroll(0, BYTECODE_VARS):
            defer[GEN ** k] = 0
        leaf_value = hint_witness("leaf_defer")
        defer[GEN ** DEFER_STMT_BC_VALUE] = leaf_value
    else:
        assert mode == 1
        tile_children(iv[0], iv[1], header, defer)
    own0, own1 = tile_statement(iv[0], iv[1], header, defer)
    public = GEN ** 0
    assert public[1] == own0
    assert GEN[1] == own1
    return


def tile_children(iv0, iv1, header: StackBuf(12), defer):
    left = StackBuf(12)
    right = StackBuf(12)
    hint_witness(left, "child_header")
    hint_witness(right, "child_header")
    tile_header_check(left)
    tile_header_check(right)
    for i in unroll(0, 4):
        assert left[i] == header[i]
        assert right[i] == header[i]
    assert header[4] == left[4]
    assert header[5] == right[5]
    assert left[5] == right[4]
    for i in unroll(0, 2):
        assert header[6 + i] == left[6 + i]
        assert header[8 + i] == right[8 + i]
        assert left[8 + i] == right[6 + i]
    squares = exponent_tables()
    pis = HeapBuf(4)
    fresh = HeapBuf(2 * DEFER_SIZE)
    carried = HeapBuf(2 * DEFER_STMT_CELLS)
    for i in unroll(0, 2):
        claim = carried * GEN ** (i * DEFER_STMT_CELLS)
        hint_witness(claim[0:DEFER_STMT_CELLS], "child_defer")
        if const(i == 0):
            pi0, pi1 = tile_statement(iv0, iv1, left, claim)
        else:
            pi0, pi1 = tile_statement(iv0, iv1, right, claim)
        pis[GEN ** (2 * i)] = pi0
        pis[GEN ** (2 * i + 1)] = pi1
        verify_sub(pi0, pi1, iv0, iv1, squares, fresh * GEN ** (i * DEFER_SIZE))
    aggregate_claims(GEN ** 2, pis, fresh, carried, defer, squares * GEN ** WIN_TAB_AT)
    return
