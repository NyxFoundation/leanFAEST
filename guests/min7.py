# public_input: 0, 0
# witness w: 12345, 67890
from snark_lib import *

T0C = [1, 2, 3, 4]


@inline
def pin_word(ws, at: Const, w):
    bits = StackBuf(32)
    hint_decompose_bits(bits, w, 32)
    for j in unroll(0, 32):
        bits[j] = bits[j] * bits[j]
    rebuilt = 0
    for j in unroll(0, 32):
        rebuilt += bits[j] * const(2 ** j)
    assert w == rebuilt
    for k in unroll(0, 4):
        g = GEN ** 0
        for j in unroll(0, 8):
            g *= 1 + bits[8 * k + j] * (1 + GEN ** (2 ** j))
        ws[at + k] = g
    return


@inline
def enc_round(tabs, ws, rkk, r: Const):
    # mimic: lookups through ws g-powers; r varies the S-box-shift-like index only in name
    a = rkk[GEN ** 0] + tabs[ws[0]]
    for j in unroll(0, 8):
        a = a + tabs[ws[3]]
    return a


def twice_loop(tabs, rkk, k0, k1):
    ws = StackBuf(16)
    pin_word(ws, 0, k0)
    pin_word(ws, 4, k1)
    for r in unroll(0, 9):
        a = enc_round(tabs, ws, rkk, r)
    return


def main():
    k = StackBuf(2)
    hint_witness(k, "w")
    tabs = HeapBuf(2560)
    for b in unroll(0, 9):
        tabs[GEN ** b] = 7
    wt = HeapBuf(256)
    for n in unroll(0, 256):
        wt[GEN ** n] = const(n)
    rkk = wt
    wtab = wt
    twice_loop(tabs, rkk, k[0], k[1])
    return
