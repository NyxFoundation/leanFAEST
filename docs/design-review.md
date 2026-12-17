---
title: Design review — the four open questions
last_updated: 2026-12-17
tags:
  - leanfaest
  - design-review
  - chunking
  - em-128f
  - architecture
author-note: >-
  "No code no benches" applies to the original review (2026-12-13); the
  owner-approved follow-up (2026-12-14) added the two validation measurements and the
  verification-measured revision notes below, recorded in docs/verification.md.
status: The four resolutions confirmed by owner (2026-12-14). Falsify-condition and risk
  sections kept as written.
author-note-original: Architect-role review; no code, no benches. Every number traces to the genesis spike
  (`docs/genesis-spike.md`, measured on AMD Ryzen 9 PRO 8945HS; leanVM 05d8a464; faest-ref d2f15dd) or
  is flagged `[ASSUMPTION]`.
---

# Design review — the four open questions

## Current status and retained scope

This is the historical chunked-claim design record. Its old AES cost projections
are not current full-signature measurements: see the [current results](../README.md)
and [complete opcode proof](../experiments/aes128-instruction/full-proof/REPORT.md).
The original no-opcode design and the later opcode experiment are separate paths.

The superseded root specification seed and roadmap are consolidated here; their
original text remains in Git at `c8983c6b`. Retained scope is FAEST v3's 128-bit
family (128s, 128f, EM-128s, EM-128f), with EM-128f the implemented candidate;
192/256-bit families remain outside scope. The current public statement binds
the concrete signature as well as key/message. The earlier key/message claim API
below is a proposed upstream integration, not an implemented aggregation claim.

SHAKE's odd-lane bookkeeping and complete monolithic guest execution are resolved
by the [paired experiment](../experiments/em128f/README.md); complete proving is
now measured for the local opcode variant. Remaining design work is complete
recursive coverage, binding every transition into one final claim, and upstream
claim-pool integration. Partial BAVC roots do not discharge that work. Streaming
memory for larger variants remains an optional proposal, not a requirement or a
measured result. Formal verification, independent cryptographic review and any
upstream submission require separate work; nothing here grants a security level.
The [unsent proposal](upstream-proposal.md) preserves the earlier guest-only plan.

## Historical owner-confirmed decisions

Recommended resolutions in one view (each = `recommended`; the owner confirmed the resolutions on 2026-12-14 — the flags below are updated; the
reasoning per section below):

- (a) **VOLE-instance-level chunks** (one chunk per repetition = the transcript-aligned claim
  unit), internally **tiled at the ~1M-cycle leaf budget** by the vm's own recursion.
  `recommended: yes — confirmed by owner (2026-12-14).`
- (b) **Nothing-but-guests for the f/EM variants** (per-chunk runs, no interpreter change);
  a **streaming/segment image knob** as a bounded upstream proposal, only for a single-run
  FAEST-128s/f on commodity RAM; no protocol dependence on it.
  `recommended: yes — confirmed by owner (2026-12-14) (the streaming-knob draft stays an optional upstream item).`
- (c) **Guest-side bookkeeping only**; no vm change expected.
  `recommended: yes — confirmed by owner (2026-12-14).`
- (d) **Claim API = the chunk list + the binding note + (pubkey, message)**; the scheme stays
  out of everything below that surface. **Upstream delta = one required item, chosen:**
  register leanFAEST as a claim type in the vm's aggregation guest and claim pool (the
  leanSPHINCS pattern), with the image knob (b) and the odd-lane layout (c) as
  independent, optional vm items. `recommended: yes — confirmed by owner (2026-12-14).`

Measured anchors used throughout (from `docs/genesis-spike.md`; derived numbers recomputed here):
per-encryption **7,998 vm cycles**, per key schedule **2,384 cycles** (from the prf4/prf9 delta:
(74,364.25 − 34,374.4)/5 and 34,374.4 − 4×7,998); the write-once image ≈ **1 cell/cycle ≈
32 B/cell** (measured 547,572 cells / 549,990 cycles and 1,184,210 / 1,189,828). The 1M-cycle
leaf budget ⇒ ≈ 110 encryptions or ≈ 12 nine-block leaves per leaf/tile (net of one key
schedule).

Per-variant totals recomputed from the native AES-equivalent counts:

| variant | τ | total vm cycles | per-repetition | full-run image | repetition image | SNARK tiles/claim | proof volume @ ~0.23 MB/tile |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FAEST-128s | 11 | 2.86B | 260M | 85 GB | 7.7 GB | ~2,860 | ~660 MB |
| FAEST-128f | 17 | 0.29B | 17M | 8.6 GB | 0.51 GB | ~289 | ~66 MB |
| FAEST-EM-128s | 11 | 1.96B | 178M | 58 GB | 5.3 GB | ~1,960 | ~450 MB |
| FAEST-EM-128f | 17 | 0.20B | 11.6M | 5.9 GB | 0.35 GB | ~197 | ~45 MB |

---

## (a) Chunk boundary

**Option A — repetition (VOLE-instance) level.** One chunk per repetition: the repetition's
BAVC branch (leaf tree + commitments), its VOLE conversion, its QuickSilver share, and its
transcript absorb. Sizes per the table: 260M cycles (128s), 178M (EM-128s), 17M (128f),
11.6M (EM-128f). Each chunk claim's binding inputs = the signature's per-repetition fields
(`decom`-slice + sibling seeds, ≤ 1.7 KB) — all transcript-aligned.

- Two-tier interpretation of A: the repetition chunk = the *scheme-level* claim; the physical
  vm leaf inside it = a **tile** at the leaf budget (~1M cycles ≈ one key schedule + 110
  encryptions ≈ 12 nine-block leaves), i.e. ~12 leaves per tile, 171–260 tiles per repetition.
  The vm's own 2-to-1 recursion binds the tiles to the repetition chunk.
- Commodity tier (60 GB): a repetition-level *exec* run fits as one run for EM-128f/128f/EM-128s
  (0.35–5.3 GB image) and fits the 128s repetition (7.7 GB) but **not** the 128s full run
  (85 GB) in one interpreter image. Large-RAM tier (≥ 256 GB): the 128s full run becomes
  plausible as one exec run.
- The tile count is the cost driver: 2,860 tiles ⇒ ~660 MB of proof material per FAEST-128s
  signature at the observed ~0.23 MB/leaf proof size. This ratio — not the cycles — is what
  disqualifies the s-variants from being the integration target, and it is why the base
  candidate must be an f-variant (EM-128f: ~200 tiles, ~45 MB).

**Option B — BAVC-tree (subtree) level.** One chunk per unopened subtree, the subtree height
tuned to the leaf budget (~1M cycles ⇒ ~110 encryptions ⇒ a 2⁴-leaf subtree of 9-block
expansions per the s-variants). Consequences: for 128s, ~16 subtrees/repetition × 11
repetitions ≈ 176 chunk claims *per key tree* before the per-repetition Quicksilver share is
bound anywhere — and each chunk still needs the sibling-seed path (up to 11 seed words) plus
the subtree's prg_4 commits; the chunk count scales to ~2,000–4,000 leaf claims per signature
(the same order as A's tiles, because the tiling is already leaf-budget-driven), so B buys only
a finer claim list at the cost of more binding metadata per chunk and a worse proof-claim
ratio. B's one advantage: it could pin *which* leaves are opened per challenge before the
repetition is bound — but FAEST's challenge already selects the branch per repetition, so open
leaves never cross repetitions. **No structural gain.**

**Option C — stage split.** Stage chunks: (1) the tree/commit/expand stage (all AES work),
(2) the QuickSilver/AES-eval stage, (3) the transcript stage. Cycles: stage 1 ≈ the AES count
(128s: 337,557 enc + 67,452 ks ⇒ ~2.7B cycles ⇒ **86 GB image — does not fit commodity even as
one stage run**), stages 2–3 are tens of millions. C therefore does not reduce the memory wall
for the s-variants; it only reorganizes which stage is which claim, and it loses the natural
transcript-aligned boundary (the repetitions interleave stage 1's expansion with stage 2's
per-repetition evaluative share through the transcript). C is useful strictly as an exec-mode
organization inside one repetition (the spike's exec-mode layering), not as the claim
granularity.

**Dependency on (d):** the boundary only means something once the chunk claims have a binding
and a consumer. If (d) resolves to "the vm aggregation guest verifies leaf-claim children of
the FAEST guest", then the repetition-level claim (A, two-tier) is the shape that requires no
new vm machinery beyond the claim type itself (the vm's 2-to-1 recursion already binds sub-leaf
claims). If (d) instead picks a generic deferred custom claim, the boundary could move to the
tree level without extra per-chunk vm work. **This is why (a) is recommended at A two-tier with
the explicit note: the boundary decision stays provisional until (d) is confirmed by the owner.**

**What would falsify the resolution:** (i) the vm's leaf budget turns out to be materially
higher than 1M cycles with an acceptable commit overhead (then the tile layer collapses into
the repetition claim and B dies entirely); (ii) the recursion proof size is materially below
0.23 MB/tile at this tile count (then A's cost objection weakens and even the s-variants merit
a second look); (iii) the constraint-mode AES cost diverges from the exec anchor by more than
~2× (the anchor was exec-measured; constraint-mode rows can differ — measurement: a prgₙ guest
proved end-to-end and the cycles compared, ~1–4 min/run from the anchor).

**recommended (a): Option A, two-tier (repetition claim, tiled leaves).** VM budget: exec runs per repetition fit commodity; the s-variant full-run does not, and the s-variants' proof volume per signature (≥ 450 MB) is expected to disqualify them on owner review of the vm's intended use.
`confirmed by owner (2026-12-14)`.

---

## (b) Chunk-image strategy for the write-once interpreter

The measured facts: the write-once interpreter holds the whole run's image — ≈ 1 committed
cell/cycle at 32 B/cell (measured twice: 547,572/549,990 and 1,184,210/1,189,828). Images per
option, quantified:

| strategy | image per run | when it fits |
| --- | --- | --- |
| b1. Per-chunk runs, nothing changed (the chunk = one vm run) | tile-sized runs: ~1M cycles ⇒ **32 MB**; repetition runs: 0.35–7.7 GB | commodity (60 GB) for every tile run and every f/EM repetition run; the 128s repetition (7.7 GB) as well; NOT the 128s full run |
| b2. Upstream streaming/segmented image (an interpreter feature: the image = segment-replayable or streamed to disk, the segments re-run under the proof) | full FAEST-128s run ≈ 85 GB streamed, or segmented at the repetition level ⇒ ≤ 7.7 GB resident | any single-run FAEST claim on commodity, at the cost of an interpreter change |
| b3. Upstream image compaction (only reachable/live cells kept) | bounded by the live state: the Q matrix + Quicksilver tags + the leaf window ≈tens of MB `[ASSUMPTION — the live-set bound is not measured]` | any run on commodity, at the larger interpreter change |
| b4. Accept big-RAM tiers for single-run s-variant claims | 85 GB image + the interpreter's non-image overhead (the g-power map etc. ≈ unmeasured) `[ASSUMPTION: RSS ≈ 1–2× the image]` | hosts with ≥ 256 GB |

Evaluation against the spike facts:

- For **EM-128f (the base candidate)**, b1 already gives every plausible run: repetition runs
  at 0.35 GB and tile runs at 32 MB. **Nothing must change in leanVM for the chunked-claim
  path on the base candidate.**
- For FAEST-128s/128f in exec confirmation, b1 fits per-repetition on commodity (7.7/0.51 GB).
- The only demand for b2/b3 is the *single-run full 128s claim* — and §(a) already prices the
  128s path at ~660 MB of proof material per signature, so paying for an interpreter feature to
  enable it is a poor trade unless the owner specifically wants full-claim single-run
  confirmation runs for audit purposes.
- **Explicit statement:** b2/b3 touch leanVM's interpreter (`lean_vm_core` executor memory) —
  i.e. they are **upstream change proposals to leanEthereum, not part of leanFAEST**. The
  leanFAEST spec's protocol layer (the claim API in (d)) is defined to be independent of which
  image strategy a host picks: the chunk claim's binding inputs and outputs are byte values;
  how a host obtains them (one run, segments, streamed) stays outside the claim.

**What would falsify:** (i) the cells/cycle ratio in the tree-XOR phase exceeds ~1.0/cy
(the spike measured the AES-phase guests only; a repetition's convert/tree run is the
measurement — ~2–10 min at the anchor rate); (ii) the run RSS overhead beyond the image cells
(the g-power index map) turns out ≫ ~1.5× the image (measurement: the RSS of the prg₉ guest
vs its 37.9 MB image); (iii) leanVM ships an image-compaction mode first, making b2 redundant.

**recommended (b): b1 for everything the base candidate needs; draft b2 as an optional
leanVM position-paper item; keep the leanFAEST spec independent of the choice.**
confirmed by owner (2026-12-14) (b2 = an optional upstream proposal, owner decision).

---

## (c) Odd-lane row layout wall

The measured state: the guest `KECCAK` row exposes the raw permutation (no padding added), the
SHAKE-128 digest's **even-lane half is bit-exact in exec** (`guests/shake_*.py`), and the
odd-lane half does not yet match. The wall is the row's *cell layout* — which lanes of the
Keccak state pair into which cells for the `odd`/`out_odd`/`out_two` layouts and where the
168-byte-rate of SHAKE-128's absorb must land across the nine message cells and the four cap
cells (SHAKE-128's rate = 21 lanes spans nine message cells + three lanes of the first cap
cell; the spike's guests used the plain 144-byte layout, not the 21-lane one).

**Scope of the fix, explicitly guest-side:** a small layout-walk guest (absorb a single-byte
delta per lane across the 26 lanes, compare each step's state against a reference Keccak
implementation) that produces the byte-offset → (cell, pos) table for the `odd`/`out_odd`
layouts; then the FAEST sponge wrapper uses that table for its absorb/squeeze addressing, with
the SHAKE-128 rate split 144 + 24 B across the message cells and the first cap cell. Everything
stays in zkDSL address arithmetic (`GEN ** k` offsets); no new vm flags are assumed.

**Confirm: no vm change expected.** The flags the row already exposes (`odd`, `out_odd`,
`out_two`, `out_all`, `val`, `place`) cover the SHAKE-256-style rows the vm's own guests run
today; SHAKE-128's wider rate uses the same operands with guest-side offset correction. The
cost either way is immaterial to the budget: the whole SHAKE load is ~0.2% of the FAEST cycle
total, so even a 2× layout penalty would not move the architecture.

**What would falsify:** the layout walk finds a row configuration the flags cannot express
(e.g., a rate-crossing absorb that requires writing a *partial* cap cell as a message operand
while its other lanes stay capacity — if that combination is rejected by
`verifier::keccak_flags_are_valid`, the fallback is doubling: absorb the 168 B as 144+24 with
the row's cap operand carrying both, which the flags' `out_all` + `cap` combination should
express; failing that, the 168-B rate is split into two row calls per block, costing ≈ 2× on a
0.2% load).

**recommended (c): guest-side bookkeeping only; no vm change expected.**
confirmed by owner (2026-12-14).

---

## (d) Chunk-chain binding (cross-cut)

### Claim API — how a lean-style zkVM consumes a leanFAEST claim

The public surface of the leanFAEST scheme, in the form a vm would consume:

```
leanFAEST.Claim = ( variant: EM-128f | EM-128s | 128f | 128s,
                    chunk_claims: [ChunkClaim; n_chunks],
                    binding_note: BindingNote,
                    pubkey: [u8; 32],        # the OWF input/output (64 B total for FAEST)
                    message: bytes )
```

- `ChunkClaim` = one repetition's chunk claim in the vm's claim form: its proof (the vm's
  leaf/recursion claim), its transcript binding values (the sponge state entering and leaving
  the chunk, the per-chunk challenge digest), and the chunk's position (the repetition index).
  The vm treats it exactly like a leanSPHINCS signature claim: an opaque verified piece with a
  coverage slot.
- `BindingNote` = the transcript chain across chunks: the absorbed-so-far sponge state and the
  per-chunk challenge/branch digests, so the vm's aggregation guest can check that the chunk
  list is the challenge transcript of `(pubkey, message)` and is complete (all τ repetitions,
  the correct branch decode per chunk, the final `chall_3' == chall_3` equality). This is the
  only scheme-specific logic the vm's guest gains: absorb the note's per-chunk fields, hash,
  assert equality with the signature's `chall_3`.
- `pubkey`/`message` = exactly the claim pair the coverage slot records.

**What stays out of the scheme** (the API does not mention them): how each chunk's proof is
produced (exec vs SNARK leaf vs recursion), the chunk-image strategy (b), the odd-lane layout
(c), the variant's tree widths, the vm's claim-pool internals, the proof sizes, and whether the
chunks aggregate in one tree or across trees. The scheme commits to: the claim tuple above,
the bit-exactness of each chunk's verification against the FAEST transcript, and the binding
note's fields.

### Upstream delta — the single position-paper section

For the *base candidate + the repetition-level claim API above*, the position paper states one
required change and two independent optional items:

1. **Required: register leanFAEST as a claim type in leanVM's aggregation**
   (the leanSPHINCS pattern): a new claim array and coverage slot in the aggregation guest
   (the bytecode grows by the leanFAEST binding-note absorption + the coverage checks; no new
   vm opcode, no new proof system, no new image feature). The vm's
   `PROTOCOL_VERSION`/coverage-pool plumbing is upstream's existing mechanism — this is the
   leanSPHINCS-pattern path and the smallest honest delta.
2. **Optional: the image knob (b2/b3)** — an interpreter feature for the s-variant single-run
   confirmation; NOT needed for EM-128f/128f chunked operation under b1, and NOT part of the
   leanFAEST spec.
3. **Optional: nothing for (c)** — recorded as no-change so the position paper is complete.

This historical position-paper section concerns the proposed claim API; it does
not establish completed recursion or upstream integration.

### Risks / regression list (top 5, each with the measurement that would catch it)

1. **Constraint-mode cost divergence from the exec anchor.** The anchors (7,998/enc,
   2,384/ks) were measured in exec mode; the SNARK side adds no new MULs for the AES work (the
   booleanity pins and the T-table lookups execute identically) but the hinted signature bytes
   must all be *asserted* through digest chains, which costs rows the exec run did not need.
   The pin cost of the 4 KB signature ≈ 130k bits ⇒ ~0.4–1.3M rows ≈ 0.4–1.3M cycles per chunk
   set `[ASSUMPTION: row ≈ cycle]`. **Catch:** prove one prgₙ leaf end-to-end and compare the
   SNARK cycles against the exec anchor (the prf4/prf9 guests as-is; ~1–4 min/run).
2. **The write-once corner at FAEST depth.** The lazy-set-pool-vs-write-once conflicts appear
   from ≥ 3-copy unrolled bodies with per-copy differing constants (the spike's
   `docs/write-once-corner.md`); the FAEST chunks are exactly multi-copy unrolled shapes. The
   guest must either use runtime `mul_range` loops or per-copy `StackBuf` re-allocations (the
   recipe the spike's working guests use). **Catch:** the FAEST chunk guests of increasing
   depth (1 repetition, then 11) with the harness's exec mode; any `Fault::Conflict` at a *fresh*
   cell = the corner = re-run with the runtime-loop recipe.
3. **The cells/cycle ratio jumps in the VOLE-tree phase.** The anchor (≈ 1 cell/cycle) was
   measured on AES-heavy guests; the tree's XOR-combine phase is DEREF/XOR-heavy and its ratio
   is unmeasured — a jump multiplies (b)'s images by that factor. **Catch:** an exec run of one
   repetition's convert+tree phase only, with the harness reporting the used cells vs the
   measured cycles (one prf-style guest with the tree loop; minutes).
4. **Proof-count/proof-size explosion on the s-variants.** §(a)'s ~2,860 tiles ≈ ~660 MB of
   leaf proofs per FAEST-128s (and ~2,900 chunk-claims in the tree). If the vm's recursion
   proof overhead per tile is larger than the observed ~0.23 MB (the tree's fixed
   transcript/Open costs can grow with the claim count), the s-variants get disqualified the
   same way for the *chunked* path. **Catch:** leanVM's recursion bench at the tile count
   (the existing `recursion --n` bench with the FAEST tile count), reading the total proof
   bytes and the per-proof size.
5. **The exec-image RAM spike beyond the image cells.** The harness's RSS is unmeasured; the
   g-power index map and the interpreter's own structures multiply the 32 B/cell image
   `[ASSUMPTION: RSS ≈ 1–2× image]`. **Catch:** `/usr/bin/time -v` on the prf9 exec guest →
   the RSS/37.9 MB factor, applied to (b)'s image table.

### Per-question recommendation summary (as reportable)

- (a) repetition-level chunks, tiled at the leaf budget; B and C documented as rejected on the
  measured numbers. `recommended: yes — confirmed by owner (2026-12-14).`
- (b) nothing-but-guests (b1) for the base candidate and the f-variants; the streaming knob
  (b2) = an optional leanVM position-paper item for single-run 128s; the spec stays
  image-strategy-agnostic. `recommended: yes — confirmed by owner (2026-12-14).`
- (c) guest-side bookkeeping only; no vm change expected. `recommended: yes —
  confirmed by owner (2026-12-14).`
- (d) the claim API = the chunk list + the binding note + the claim pair; the upstream delta =
  register the leanFAEST claim type in the vm's aggregation (the leanSPHINCS pattern), with
  the image knob as the one optional interpreter proposal. `recommended: yes — confirmed by owner (2026-12-14).`
