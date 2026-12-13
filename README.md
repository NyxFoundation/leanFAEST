# leanfaest

FAEST as a lean-style zkVM claim type, spec-first. This repository bootstraps the FAEST work
the same way leanSPHINCS exists upstream: a standalone scheme repo that a leanVM (or any
lean-style zkVM) consumes as a claim type and aggregates. **Not affiliated with leanEthereum
or the FAEST teams on either side; nothing here is upstream yet, and this repo deliberately
shares nothing (no submodules) with either project — the referenced clones live outside it.**

## Genesis (the spike, one paragraph)

The pre-history spike (a bounded feasibility study in an Orca workspace, reported in
`docs/genesis-spike.md`) measured the whole picture on one machine: FAEST verification fits
leanVM's guest ISA — the vm's `KECCAK` row exposes the raw Keccak-f permutation, so FAEST's
SHAKE-128 H0–H5 sponges port as guest-side bookkeeping, and the AES-PRG layer (the load that
dominates at ~98% of cycles) ran bit-exact in-vm (one key schedule + 4 encryptions in
549,990 cycles; the 9-block VOLE-leaf expansion shape in 1,189,828 cycles; ≈ 7,100 cycles per
AES block-equivalent). The verdict: a full FAEST-128s verification is of order 2.4–3.4×10⁹ vm
cycles (~700,000× a leanSPHINCS claim at 3,735 cycles/claim, measured), so no 128-bit FAEST
variant fits a single ~1M-cycle leaf and even the SNARK-free exec run of FAEST-128s is
RAM-walled (≈ 100 GB of write-once image on this 60 GB box). **FAEST-EM-128f measured the
cheapest of the four variants and is the seeded base candidate.** The structural answer is a
chunked, independently-provable leaf-claim design, which is the core seeded part of
[`SPEC.md`](SPEC.md).

## Cycles per verified claim (the spike's measured/derived table)

| claim | native verify (spike box) | in-vm cycles / claim | source |
| --- | --- | --- | --- |
| leanXMSS (leanVM aggregation marginal) | verified natively (faest KATs) | 706 | measured at leanVM `05d8a464` |
| leanSPHINCS (aggregation marginal) | verified natively | 3,735 | measured |
| FAEST-128s | verified natively | ~2.4–3.4B | native counters × measured AES anchor |
| FAEST-128f | verified natively | ~0.24–0.34B | 〃 |
| FAEST-EM-128s | verified natively | ~1.7–2.4B | 〃 |
| **FAEST-EM-128f (base candidate)** | verified natively | ~0.17–0.24B | 〃 |

## Current state

- `SPEC.md` — the skeleton: scope, the chunked-leaf-claim design frame, the measured
  constraints, and four open questions marked TODO-owner (chunk boundary, chunk-image
  strategy, odd-lane layout, chunk-chain binding). No protocol decisions invented.
- `docs/genesis-spike.md` — the spike's full report (verdict, tables, exec-confirmation,
  honest ledger) with a frontmatter note recording the measurement context.
- `docs/write-once-corner.md` — the reproducible leanVM write-once corner found with deeply
  unrolled guests (`guests/min*.py` are the small repros).
- `guests/`, `scripts/`, `harness/` — the zkDSL guests and generators (the AES-PRG exec
  anchor, the SHAKE-128 layer repros), the cargo exec-harness, and the KAT/bench artifacts.
- `faest_instrument/` — the instrumented faest-ref copy with the op counters (the AES
  block/key-schedule/Keccak/GF-mul counts per KAT).

## Layout (see also SPEC/ROADMAP)

- `faest_instrument/` — the instrumented faest build (count drivers; the measured op counts).
- `guests/`, `scripts/` — zkDSL guests and their generators (`scripts/` regenerates them).
- `harness/` — the `faest-harness` exec/prove runner (path-depends on the referenced leanVM
  clone; see the genesis report for its build lines).
- `artifacts/` — the pinned KAT triples and the native reference values.
- `logs/` — the raw bench and repro logs.

## Acknowledgements

- **FAEST** (Beullens et al.) — the scheme spec and `faest-sign/faest-ref`, which this repo
  instruments and ports. Not affiliated; the reference implementation belongs to the FAEST
  team.
- **leanEthereum / leanSPHINCS / leanVM** — the claim-type and zkVM architecture this repo
  imitates structurally. Not affiliated; the referenced clones are used read-only.
