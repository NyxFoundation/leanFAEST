# witness w: 12345, 67890
# public_input: 0, 0
from snark_lib import *

@inline
def pintab(wtab, ws, at: Const, w):
    hint_windows_exponent(ws, w, 0, 8, 4, at)
    assert log(ws[at]) < 256
    assert log(ws[at + 1]) < 256
    assert log(ws[at + 2]) < 256
    assert log(ws[at + 3]) < 256
    rebuilt = wtab[ws[at]] + wtab[ws[at + 1]] * const(256) + wtab[ws[at + 2]] * const(65536) + wtab[ws[at + 3]] * const(16777216)
    assert w == rebuilt
    return


def twice(tabs, wtab, k1, k2):
    ws = StackBuf(16)
    pintab(wtab, ws, 0, k1)
    pintab(wtab, ws, 4, k2)
    x = tabs[ws[0]]
    y = tabs[ws[1] * GEN]
    assert x == y * GEN
    return


def main():
    k = StackBuf(2)
    hint_witness(k, "w")
    tabs = HeapBuf(2560)
    tabs[GEN ** 27] = 1173008303
    tabs[GEN ** 28] = 4183250862
    wt = HeapBuf(256)
    for n in unroll(0, 256):
        wt[GEN ** n] = const(n)
    wtab = wt
    twice(wtab, wtab, k[0], k[1])
    return
