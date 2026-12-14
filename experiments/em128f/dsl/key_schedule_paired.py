# The same fixed S-box/identity pairing used by the checked AES rounds.
@inline
def key_schedule(kb, tabs):
    rk = StackBuf(44)
    for word in unroll(0, 4):
        rk[word] = kb[word]
    for round in unroll(0, 10):
        base = const(4 * round)
        aw = StackBuf(4)
        hint_windows_exponent(aw, rk[base + 3], 0, 8, 4)
        for byte in unroll(0, 4):
            assert log(aw[byte]) < 256
        assert rk[base + 3] == tabs[GEN ** 2560 * aw[0]] + tabs[GEN ** 2816 * aw[1]] + tabs[GEN ** 3072 * aw[2]] + tabs[GEN ** 3328 * aw[3]]
        rotated = tabs[GEN ** 1024 * aw[1]] + tabs[GEN ** 1024 * aw[2]] * 256 + tabs[GEN ** 1024 * aw[3]] * 65536 + tabs[GEN ** 1024 * aw[0]] * 16777216
        if const(round == 9):
            rcon = const(54)
        else:
            if const(round == 8):
                rcon = const(27)
            else:
                rcon = const(2 ** round)
        rk[base + 4] = rk[base] + rotated + rcon
        rk[base + 5] = rk[base + 4] + rk[base + 1]
        rk[base + 6] = rk[base + 5] + rk[base + 2]
        rk[base + 7] = rk[base + 6] + rk[base + 3]
    return rk
