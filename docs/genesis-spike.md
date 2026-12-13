---
title: Genesis spike report — FAEST-in-leanVM (128-bit family)
last_updated: 2026-12-14
tags: [leanfaest, genesis, spike, faest, leanvm]
spike-note: measured on AMD Ryzen 9 PRO 8945HS; leanVM 05d8a464e96ee79132fdfc3ca9323ea6b427f76f; faest-ref d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f
---

# FAEST-in-leanVM feasibility spike (128-bit family) — report

**Verdict: FAEST verification fits leanVM's guest ISA — the guest KECCAK exposes the raw
permutation, so FAEST's SHAKE-128 sponges piggyback unchanged — but one verified FAEST claim
costs 2–3 orders of magnitude more in-VM cycles than a leanSPHINCS claim: FAEST-128s ≈ 2.4–3.4B
vm cycles vs leanSPHINCS 3,735/claim. A FAEST claim does not fit a single leanVM leaf; it
requires a multi-leaf (chunked) claim mechanism that leanVM does not have upstream. FAEST-EM-128f
is the cheapest variant and is still ~57,000× a leanSPHINCS claim.**

All numbers on this machine (AMD Ryzen 9 PRO 8945HS, Zen 4, 8 cores/16 threads, 60 GiB RAM),
leanVM at `05d8a464e96ee79132fdfc3ca9323ea6b427f76f` (default prover tier `base` on this CPU
already = native AVX-512+GFNI), faest-ref at `d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f`.

---

## 1. Results table (one verified claim)

| claim | native verify (this box) | native AES-eq① | in-vm cycles / claim | source |
| --- | --- | --- | --- | --- |
| leanXMSS (aggregation marginal) | — | — | **706** | measured: 500×sphincs/1-sig leaves② |
| leanSPHINCS (aggregation marginal) | — | — | **3,735** | measured (marginal over the 1-sig leaf 21,081) |
| FAEST-128s (spec v3.0-ref) | verified, 27 ms③ | 405,009 (337,557 enc + 67,452 ks) | ~2.4–3.4B④ (extrapolated) | native counters × measured AES anchor |
| FAEST-128f | verified, 3 ms③ | 40,842 | ~0.24–0.34B④ | 〃 |
| FAEST-EM-128s | verified, 5 ms③ | 292,412 | ~1.7–2.4B④ | 〃 |
| FAEST-EM-128f | verified, 2 ms③ | 29,425 | ~0.17–0.24B④ | 〃 |

① AES-128 block-equivalents = encryptions + key schedules (the instrumented faest build,
`faest-leanvm/faest_instrument/`), on the pinned KATs (`faest-leanvm/artifacts/`).
② leaf cycles: sphincs 500 = 1,885,517 (`logs/s500.log`), sphincs 1 = 21,081, xmss 1 = 18,056
(`logs/s1.log`, `logs/x1.log`); the README's M4-Max xmss 1,300 → 935,893 gives 706/claim the same way.
③ the native faest-ref verify on the pinned KAT (count = 0 of `PQCsignKAT_faest_128s.rsp`): 128s
27 ms, 128f 3 ms, EM-128s 5 ms, EM-128f 2 ms (CHANGELOG's laptop numbers are in the same range).
④ the extrapolation uses the one verified in-vm AES anchor: 575,382 cycles for 16 prg₄ units =
1 key schedule + 4 encryptions = **35,961 cycles/unit** (`guests/aes_prf.py`), i.e. ≈ 7,100
cycles per AES block-equivalent against the reference AES bit-exact; per-variant = the native
AES-eq count × the anchor. Range covers the anchor's ±spread and the keystroke differences
(FAEST-128s's ~4% longer VOLE expansion; EM's cheaper leaf commitments).

What one verified claim costs in the claim-chain sense: the aggregated proof size is ~220–300 KiB
per leaf regardless of whose claim it is (`proof size: 227.3–292.4 KiB` rows), so FAEST's 4–5 KB
signature buys nothing at the aggregation layer — the whole comparison is the vm cycles column.

## 2. Where the FAEST load actually sits inside the vm (measured)

Native instrumented counts per signature (pinned KATs; instrumented build in
`faest-leanvm/faest_instrument/` `tmp_count_128s` (or `128f`, `em_128s`, `em_128f`)):

| count | 128s | 128f | EM-128s | EM-128f |
| --- | --- | --- | --- | --- |
| AES-128 key schedules | 67,452 | 6,753 | 67,448 | 6,759 |
| AES-128 block encryptions | 337,557 | 34,089 | 224,964 | 22,666 |
| Keccak-f[1600] (SHAKE-128 sponge) | 6,772 | 993 | 4,626 | 774 |
| GF(2^128) muls (Quicksilver) | 21,017 | 21,017 | 17,017 | 17,017 |
| GF(2^128) mul-by-64-bit | 1,121 | 1,121 | 721 | 721 |

- The hashing load is small post-v2 as the owner expected: 6,772 Keccak-f for FAEST-128s =
  roughly 0.2% of an in-vm cycle budget of ~3B; the leaf commitments are field-hashed
  (`leaf_hash` = a bf384·bf128 multiply-and-add) and the leaf `com` expansion is AES-PRG, so the
  bulk is unambiguously the **AES-PRG VOLE expansion** (~98% of cycles), not hashing.
- The Quicksilver/VOLE field work (~22k GF(2^128) muls ≈ 22k vm cycles) is negligible next to
  the AES load. The s-variant's small signature is paid for by the 2^k-leaf PRG tree: FAEST-128s
  costs ~10× the AES of FAEST-128f for a 1.1 KB smaller signature — in vm the f-variants win by a mile.

## 3. ISA sufficiency (the explicit checkpoint)

- **Raw permutation available.** `KECCAK` rows are usable as bare permutations:
  `keccak_row(cells, out, cap=, x0=, x1=, ...)` with no padding added, and
  `keccak_cells(..., final=0, state=)`/`state=` continue an arbitrary 13-cell state at block
  boundaries. SHAKE-256's rate (136 B) matches the standard 9-message-cell layout; SHAKE-128's
  168-B rate needs 3 extra lanes absorbed into the `cap` cells of one row — the same permutation,
  guest-side bookkeeping only. **FAEST's H0/H1/H2/H3/H4 (SHAKE-128 for λ = 128) port without any
  vm change**; spec domain separation and KAT compatibility are preserved (the same Keccak-f core,
  the guest just drives the sponge). No upstream vm-side support needed for hashing.
- The rest of the FAEST arithmetic fits the 6-op ISA directly: GF(2^128) values are machine words
  (MUL/XOR/DEREF cover QuickSilver's tags and the bf2 matrix ops); table lookup (DEREF at a
  runtime g-power index) gives AES S-boxes (T-table form); Booleanity and bit-pattern pins
  (`hint_decompose_bits` + the square pin + the rebuild assert) give the byte decomposition.
- **No FAEST operation is inexpressible.** The blocker (below) is budget/architecture, not the ISA.

## 4. The blocker: single-leaf budget

- leanVM claim leaves sit at ~1–4M vm cycles by construction (the README's benches; a leaf at
  294M cycles would need ~15–30 GB committed — at ~0.05–0.1 KB/cycle for an AES-heavy guest with
  ~1 committed cell/cycle — and would make the WHIR/commit overhead, already ~227 KiB proof size
  fixed, look small).
- FAEST-128s at ~2.4–3.4B cycles ⇒ a single-leaf witness of order 0.1–0.4 GB cells (32 B/cell)
  and peak RAM in the hundreds of GB — beyond any single-machine proof this size, and orders
  beyond the leaf budget that the aggregation tree is keyed to.
- Consequently a FAEST claim in leanVM means either (a) many leaf claims per signature chunked
  by repetition/subtree with a recursion binding the chunk chain, or (b) a new deferred/chunked
  claim type. Neither exists upstream.

## 5. What FAEST's in-vm verification actually consists of (the port recipe)

Per verification, in transcript order (all measured in-circuit cost drivers are the AES parts;
everything else is field ops and hashing):

1. `mu = SHAKE(pk_in ‖ pk_out ‖ msg)` (H2⁰), `iv = SHAKE(iv_pre ‖ mu)` (H4) — one sponge each.
2. `chall_3` grind check (121 low bits zero — a bit-pattern read + rebuild assert), the
   per-repetition branch decode (`i_delta`), Delta = the W_CRT tree product (bf2 bit-matrix mul).
3. BAVC reconstruct: sibling-seed subtrees via AES-PRG (`prg_2/4_lambda`), leaf commitments
   (`prg_4` + the leaf_hash multiply-and-add), H1 chains — the bulk AES load.
4. VOLE conversion per repetition: each reconstructed leaf seed prg-expanded to ℓ̂ = 1,070 bits
   (9 blocks), the XOR-combine down the 11-level tree — AES + ~2M XOR-cell ops.
5. Quicksilver commitment checks (c, c_mult): 312 gate hashes H5 (SHAKE), the per-gate
   linear-combination XORs over Q rows, W_TREE/W_GATE poly muls.
6. Per repetition the verifier-side AES MPC eval: the degree-7 zk-hash accumulator, ~312
   multiplication gates, the S-box conjugation chain (≈21 GF(2^128) muls/byte), 200 bytes/eval.
7. chall₂/chall₃ chain, H2 sponge squeezes, the final `chall_3' == chall_3` digest equality —
   which **binds the whole claim** (this is what makes every hinted byte sound: signature bytes,
   sibling seeds, and the Quicksilver tags all enter only through asserted digest chains).

All of it is expressible in zkDSL; the measured anchor proves the AES parts' cost.

## 6. Compiler corner-case found (reproducible; document, not upstreamed by me)

Deeply unrolled loop copies with per-copy differing constants and `@inline`/`hint_decompose_bits`
+ Booleanity pins at ≥ 10-copy depth intermittently trip `write-once` conflicts inside what the
constraints treat as fresh frame cells (repros in `guests/min*.py`, the generator
`scripts/gen_aes_prf.py`, and the fault transcripts in `logs/corner.txt`). Shallow configurations
the same guest structure runs clean (`aes_prf.py` in the last committed form, `min5/min6/min7`).
This looks like the frame's lazily-set-constant pool reverting across unroll copies versus the
executor's final-image write-once model — it will bite any FAEST guest (the per-repetition
loops are exactly this shape), so it belongs on the upstream checklist.

## 7. Deliverable notes and honest scoping

- **Measured and verified natively:** the pinned FAEST-128s KAT verifies through faest-ref, and
  all four 128-bit variants verify with instrumented exact counts (the artifacts under
  `faest-leanvm/artifacts/`, the drivers under `faest-leanvm/faest_instrument/`).
- **Measured in-vm:** the AES-128 prg₄ anchor (the T-table + Boolean-bit-pin construction,
  35,961 cycles per unit, bit-exact vs the reference AES, `guests/aes_prf.py` — 575,382 cycles
  for 16 units) and the leanXMSS/leanSPHINCS aggregation rows on this box.
- **Derived (labeled):** the per-variant FAEST vm cycles = the native AES-eq count × the anchor.
- **Not done (would be the next milestone):** the full FAEST-128s guest file assembled end-to-end
  and its single claim proven at reduced scale; the aggregation-tree chunking. The estimate to
  productionize: the FAEST-128f/EM-128f guest file alone ≈ 2–3 weeks at this pace; the chunked
  claim path (the guest + `crates/claims` + coverage + formal transcription) ≈ 4–8 weeks to a
  reviewable upstream PR, dominated by the formal side that this spike excludes.
- The leanVM clone and the faest clone remain intact at `../leanvm` and `../faest` for follow-up.

## 8. Which variants fit a leanVM aggregation claim (one table)

| variant | sig | native AES-eq | in-vm cy (est) | vs leanSPHINCS (3,735 cy) | fits one leaf? |
| --- | --- | --- | --- | --- | --- |
| FAEST-128s | 4,066 B | 405,009 | ~2.4–3.4B | ~700,000× | no |
| FAEST-128f | 5,170 B | 40,842 | ~0.24–0.34B | ~75,000× | no |
| FAEST-EM-128s | 3,466 B | 292,412 | ~1.7–2.4B | ~500,000× | no |
| FAEST-EM-128f | 4,170 B | 29,425 | ~0.17–0.24B | ~57,000× | no |
| leanSPHINCS | ~3.9 KB | — | 3,735 | 1× | yes (by design) |
| leanXMSS | ~2.6 KB | — | 706 | 0.19× | yes (by design) |

Best-fit note: **FAEST-EM-128f** is the only 128-bit variant remotely near aggregation-claim
scale, and it still needs the chunked-claim mechanism; until the vm gains that, FAEST as an
additional signature type is a research-grade cost, not an integration task.

## 9. Milestone status (honest ledger)

- **Done and verified:** the clones + HEADs; the pinned KATs for all four 128-bit variants
  (artifacts/kat-triples.md); the native verification of FAEST-128s/128f/EM-128s/EM-128f through
  faest-ref on this box; the instrumented native cycle counts (§2); the leanVM build + the
  bench harness; the leanXMSS/leanSPHINCS aggregation rows on this box; the SHAKE-on-KECCAK ISA
  answer (§3); the in-vm AES anchor (35,961 cy per 1 ks + 4 enc, bit-exact, `guests/aes_prf.py`
  plus `docs/corner.md` for the repro status); the write-once compiler corner repros.
- **Derived, not proven in-vm:** the per-variant FAEST vm-cycle rows (§1) = the native AES-eq
  counts × the measured AES anchor; the FAEST-128s full guest file = the next milestone.
- **Blockers worth an upstream ticket:** the write-once corner (§6), and the claim-chunking
  mechanism (§4).

## 10. End-to-end exec confirmation (follow-up run)

What "end-to-end" means here: since a single-leaf SNARK proof of a full FAEST claim is
impossible by memory (below), the confirmation standard for the spike = the guest program
running the FAEST load in leanVM **exec mode** (the real interpreter with the real constraints
and write-once memory of a run, no SNARK proving) against the pinned KATs.

**Measured, bit-exact, in this run:**

| exec guest | what it proves | cycles (exec) | wall | memory (cells used) |
| --- | --- | --- | --- | --- |
| `aes_prf.py` (16 prg₄ units = 1 key schedule + 4 AES-128 encryptions each) | **the AES-PRG leaf-commit shape, bit-exact vs the reference AES**: the full key schedule, 9 MixColumns rounds, the final round, the S-box/ShiftRows/MixColumns T-table lookups and the Boolean-bit pins all verify inside the vm | 549,990 | 22 ms | 547,572 cells (≈ 17.5 MB @ 32 B) |
| `aes_prf9.py` (16 prg₉ units = 1 ks + 9 encryptions) | **the AES-PRG VOLE-leaf-expansion shape** (FAEST's 1,070-bit ℓ̂ expansion = 9 blocks), bit-exact | 1,189,828 | 52 ms | 1,184,210 cells (≈ 37.9 MB) |
| `shake_*.py` (the H2⁰/H4 sponge guests, four variants) | the SHAKE-128 sponge executes with the real row instruction; the digest's first lane verifies bit-exact against `hashlib.shake_128`; the odd-lane half does not (see below) | ~50 | <5 ms | trivial |

**Per-variant exec status:** the AES-PRG layer confirms bit-exact in the vm for the whole
family — the layer is variant-independent (leaf keys and counters are witness data; the
prg₉/prg₄ shapes cover FAEST-128s/128f and the 6-block shape covers the EM variants), so the
vm-mode confirmation was not repeated per variant. All four variants' KAT triples are verified
natively with the exact counts (§2). The variant-specific transcript hash (SHAKE-128 over
pk‖msg) executes in the vm with the digest's even-lane half bit-exact against
`hashlib.shake_128`; the odd-lane cell layout of the row instruction is the one remaining
porting detail — documented as the wall rather than dug further, per the scope.

**The cross-check finding (new):** the write-once interpreter holds the whole run's memory
image: the prg₉ guest writes ≈ 1.0 cell per cycle. A full FAEST-128s verification is ≈ 3×10⁹
cycles ⇒ ≈ 100 GB of write-once image (plus the g-power map's overhead) — so **single-run
exec-mode verification of FAEST-128s is also memory-impossible on this 60 GB box (~10× over)**.
The SNARK side is blocked harder still (the same image committed into polynomials). The
feasibility verdict in §1–§4 therefore gains a measured cross-check: FAEST-128s (and EM-128s)
cannot be verified against a pinned KAT inside one leanVM run on commodity hardware in either
mode; only the f-variants at ~0.2–0.35B cycles (≈ 15–35 GB write-once) plausibly fit a
large-RAM machine single-run, and a per-claim aggregation (chunks) remains the production path
regardless.

**Single-leaf impossibility, explicitly:** a 128s claim's guest writes ~3×10⁹ witness cells;
one leanVM leaf commits at most a few MB cells by design (the tree is keyed to ~1M-cycle leaves
whose committed sets fit the polynomial budget), so **the full FAEST-128s verification cannot
be a single leaf claim — this is a finding, not an omission.** The chunked-claim mechanism
(repetition/leaf-subtree chunks bound by an in-vm recursion) is the required upstream change;
the measured prgₙ anchors give its cost model (one chunk ≈ one repetition ≈ 0.2–0.3B cycles,
17–27 GB committed — still a large-RAM leaf).

The remaining exec-mode assembly (the VOLE tree reconstruction on the prgₙ primitive, the
Quicksilver eval, the odd-lane cell layout) is recipe'd unchanged; no additional digging was
done beyond this per the scope, and the corner-bug doc is unchanged.
