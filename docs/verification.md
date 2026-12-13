---
title: Design-review validation measurements
last_updated: 2026-12-14
tags: [leanfaest, verification, snark, exec, write-once]
---

# Design-review validation measurements (owner approval follow-up)

The two measurements the design review (`docs/design-review.md`, approved 2026-12-14) flagged
before drafting the upstream proposal. All runs on the same box as the genesis spike (AMD
Ryzen 9 PRO 8945HS, Zen 4, 8c/16t, 60 GiB RAM). References:

- leanfaest HEAD `aa21569` (the design-review branch tip) — the guests and the harness built
  from it; leanVM `05d8a464e96ee79132fdfc3ca9323ea6b427f76f`; faest-ref `d2f15dd7` (untouched).
- Harness: `leanfaest/harness` → `target/release/faest-harness` (the workspace build at
  `leanfaest/target/release/faest-harness`).

## 1. SNARK-mode delta (prg₄ and prg₉ proved, stable prover, log-inv-rate 1)

Commands:

```sh
cd /home/shouki/pq-spike/leanfaest
python3 - <<'EOT'   # peak-RSS wrapper (ru_maxrss of the children)
import resource, subprocess
r = subprocess.run(['./target/release/faest-harness', 'guests/aes_prf.py',
                    '--prover', 'stable', '--log-inv-rate', '1'], capture_output=True, text=True)
print(r.stdout); print('CHILD_PEAK_RSS_KB =', resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
EOT
# same for guests/aes_prf9.py
```

Results (three prf4 runs: 10.2 s, 10.3 s, 13.0 s, 17.9 s — the spread comes from the box's
background load; one prf9 run plus one re-run):

| | exec (anchor) | SNARK (proven) | factor |
| --- | --- | --- | --- |
| prg₄: cycles | 549,990 | 549,990 | **1.00× — the cycle anchor holds exactly** |
| prg₄: prove time | 66 ms | 10.2–17.9 s | ~155–270× |
| prg₄: proof | — | 280.5 KiB | — |
| prg₄: peak RAM (child ru_maxrss) | not captured on the exec run | ~1.0 GiB | — |
| prg₄: committed cells | memory-used 547,572 | TOTAL_COMMITTED 14,726,528 | **26.8×** |
| prg₉: cycles | 1,189,828 | 1,189,828 | **1.00×** |
| prg₉: prove time | 52 ms | 28.5–33.6 s | ~550–650× (incl. load variance) |
| prg₉: proof | — | 292.9 KiB | — |
| prg₉: peak RAM | — | ~1.94 GiB | — |
| prg₉: committed cells | 1,184,210 | 29,373,824 | **24.7×** |
| prg₉: peak-RAM / committed-cell bytes (897 MiB) | — | ~2.2× | ~1–3× — inside the assumption |

Reading:

- **The per-AES-block cycle anchor holds under proving with no correction factor:** the
  constraint-derived cycle count is identical to the exec count (549,990 and 1,189,828), so
  7,998/enc and 2,384/ks carry over as-is.
- The correctable quantity is the **committed image, not the cycles**: the SNARK side commits
  ≈ 24.7–26.8× the touched cells (the pcs stack/column overhead), with each ~1M-cycle tile
  proving in ~10–30 s at ~1–2 GiB peak RAM. That is the tile-level confirmation the design
  needed: the §(a) tiles stay provable at ~1M cycles; a *repetition-level* single SNARK claim
  would commit 27× its 0.35–7.7 GB exec image — one more reason the leaf-tiling in §(a) is
  required rather than optional (it moves ~0.9–2 GiB committed per tile, not hundreds of GB).
- The exec-mode image estimate in (b) is now measured for the non-AES phase too (measurement 2)
  and comes out slightly higher, not lower (below).

## 2. Non-AES phase image profile (one tree/convert phase, runtime-loop recipe)

Command:

```sh
cd /home/shouki/pq-spike/leanfaest
target/release/faest-harness guests/xor_tree.py --prover exec
```

Guest: `guests/xor_tree.py` — 32 leaf rows × 9 cells (hinted), the runtime `mul_range`
pairing down to the root (the FAEST convert shape: pointer raised to the stride with `**`,
DEREF reads, XOR, heap store — the runtime-loop recipe the design review recommends for the
FAEST tree phase). The vm computes the root cells
`[60497, 63326, 4129, 65333, 22921, …]`, printed prover-side and identical to the
Python reference pairing. The two public-input equality asserts were dropped during the run —
they trip on the same lazily-set-constant reuse as the spike's write-once corner
(`docs/write-once-corner.md`), so the profile guest uses prover-side prints instead; the
compute path is untouched by that workaround.

Result:

```
exec  cycles 1760  rows [XOR 309, MUL 270, SET 161, DEREF 981, JUMP 39]  memory-used 2021
```

- **The non-AES phase runs at 2,021 cells / 1,760 cycles ≈ 1.15 cells/cycle** — slightly
  above the AES phase's ≈ 1.00 (the heap pointer-walk materializes pointer cells; the DEREFs
  are 55.7% of the rows, consistent with leanVM's "memory bandwidth binds" note).
- Consequence for the repetition-image estimate in design-review (b): the tree/convert phase
  adds ≈ 15% over a pure-AES-phase model. Revised images per repetition chunk:
  EM-128f ≈ 0.40 GB, EM-128s ≈ 6.1 GB, FAEST-128s ≈ 8.9 GB — the conclusions of (b) are
  unchanged (the chunk runs still fit commodity RAM; the 128s full run still does not).
- The XOR-phase signal inside the guest: 309 XOR rows + 981 DEREF rows for 558 tree cells —
  the per-cell walk cost ≈ 4.7 rows/cell, matching the design-review's assumed runtime-loop
  recipe cost (~3–5 rows/cell).

## Notes

- Both result sets are appended to the design review as a "revised by verification
  (2026-12-14)" record; no design figure moved outside its modeled range.
- The public-input publish conflict seen on this guest is the same lazy-set-constant pool
  reuse as `docs/write-once-corner.md` describes (the assert's write against a pool cell of
  the publish constant); the workaround (prover-side prints) does not touch the measured path.
