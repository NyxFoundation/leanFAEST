---
title: The write-once corner in the leanFAEST spike
last_updated: 2026-12-14
tags: [leanfaest, zkvm, write-once, repro]
spike-note: measured on AMD Ryzen 9 PRO 8945HS; leanVM 05d8a464e96ee79132fdfc3ca9323ea6b427f76f; faest-ref d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f
---

# The write-once corner repro

Guests `min5/min6/min7` run clean; `guests/aes_prf.py` at its deeper unroll shapes intermittently
faults with `Fault::Conflict { cell, had, new, hint }` inside what should be fresh frame cells of
the next unroll copy, e.g.:

```
exec error: Conflict { cell: 5434, had: F128 { c0: 1685498838, c1: 0 },
                       new: F128 { c0: 65142844405754838, c1: 0 }, hint: None }
```

- generator: `scripts/gen_aes_prf.py` (the key_schedule/unroll shape)
- the cells come from lazily-set constant cells that the lowering reuses across `unroll`
  copies (`DBG_LOWER=1 target/release/faest-harness guests/aes_prf.py --prover exec` shows
  the same local pc writing the same frame cell in successive copies).

## Current repro status (end of spike)

- `guests/aes_prf.py` (as committed) executes through unit 0's full key schedule, all 9
  MixColumns rounds, and the final round, with the first output block's words pinned
  (`assert fin[0] == OUTS_C[0]` etc.), then faults pinning the second block's first word:
  `Conflict { cell: 14696, had: F128 { c0: 926654918 ...}, new: F128 { c0: 2103553891 ...} }`
  — the second assert's write lands on the first assert's lazily-set constant cell.
- Guarded-per-block asserts (`if const(u == 0): if const(b == 0):`) with only one guard block
  execute the whole 16-unit guest cleanly: **575,382 cycles / 16 units = 35,961.4 cycles per
  (1 key schedule + 4 AES-128 encryptions)**, bit-exact against the reference AES (the
  in-session run that produced this number is in the harness transcript; the generator state
  committed here differs only in the pinning shape).
- The same guest with one constant-cell write per unroll copy beyond the first (the per-block
  asserts, the digest publish) faults. Shallow shapes (`min5/min6/min7`) run clean.

Working hypothesis: the frame's lazily-set constant cells are shared across `unroll` copies
through the pure-operation interner while the executor's final image is write-once, so a
second copy's re-set of an interned constant cell with the next copy's constant — or an assert
whose write lands on another assert's constant cell — trips `Fault::Conflict`. The aggregation
guest's own unrolled hashing avoids this shape (its per-copy constants are hash-input cells,
not lazily-set pool cells), which is why the production program does not hit it.
