# Full FAEST-EM-128f v3 KAT: local AES opcode execution A/B

On 2026-12-15, the original host `adust` executed the entire verifier, including the final Fiat–Shamir predicate, public binding and guest return, in both variants. **44,310,496 → 15,237,764 VM steps: −29,072,732, or 65.6113892293% fewer steps.** Opcode/baseline is **0.3438861077**; baseline/opcode is **2.9079395113**. These are completed execution measurements, not estimates or proof performance.

| One complete positive run per variant | Paired-row baseline | AES128_ENC |
| --- | ---: | ---: |
| VM instructions / cycles | 44,310,496 | 15,237,764 |
| Executor seconds | 11.457025660 | 2.070892429 |
| Compile seconds | 4.653009448 | 4.643414806 |
| Process wall seconds | 16.355298283 | 6.869367828 |
| Kernel peak process RSS, bytes | 3,100,196,864 | 1,369,509,888 |
| Cgroup peak, bytes | 3,122,950,144 | 1,388,240,896 |
| Dynamic AES128_ENC instructions | 0 | 22,802 |
| Unwritten memory reads | 0 | 0 |

Execution timing includes the identical built-in profiling setting and profile emission. Wall time also includes compilation, witness loading, initialization and teardown. RSS is whole-process high-water RSS, not executor-only allocation. Single samples do not establish a timing distribution.

## Controls and public binding

All eight serial runs completed with their expected result. Both guests accepted the original KAT. Both rejected `signature[1814] ^= 1` after regenerating every advice stream and recomputing the public digest; rejection occurred at `assert chall_3_computed[byte] == signature[4134 + byte]`, not at a stale advice or public-input check. Each variant uses identical source for original and mutated witnesses. Each variant also rejected an independent bit flip in public cell 0 and cell 1 at the final respective public write.

The binding remains SHAKE128-32 of `FAEST-EM-128f-v3:verification\0 || msg_len_le64 || pk || msg || sig`. Original: `fb0e121a0ca310ff3254935ec514098df1dc10d6e830dcfbad700549e878f825`; rebound mutation: `8c4214175ee4edb34a74fa6c088bfa4151740ac666223def1177b51b3f95efc3`. Message/key/signature remain 33/32/4,170 bytes. The generator independently checks those bindings. Rejected runs have no reported full cycle count and are not included in the A/B denominator.

## AES coverage and attribution

Only the shared prepared `prg_blocks` body changed. Key/plaintext words are packed into 128-bit cells, passed to the existing opcode, and its ciphertext is decomposed into Boolean-constrained bits and rebuilt into the same four output words. Existing IV additions, counters, tweaks, witness checks, tables and callers are preserved. No native acceptance oracle, hardcoded expected signature/transcript, or host shortcut was added. The opcode's existing RustCrypto executor semantics and PR #3 constraints are unchanged.

| Converted caller | Dynamic AES blocks from per-PC trace | Paired cycles | Opcode cycles |
| --- | ---: | ---: | ---: |
| `expand_node` — BAVC tree expansion | 4,370 | 7,757,987 | 1,893,447 |
| `commitment_leaf` — BAVC leaf commitments | 4,608 | 8,188,416 | 2,002,176 |
| `vole_leaf` — VOLE seed expansion | 13,824 | 24,325,632 | 7,303,680 |
| All other functions | 0 | 4,038,461 | 4,038,461 |

The ten static opcode sites execute 22,802 times, independently matching opcode trace rows and 2 × 2,185 internal nodes + 2 × 2,304 commitments + 6 × 2,304 VOLE leaves. Both guests retain computation for hidden commitment/VOLE leaves before masking; the native reference skips 136 of those AES blocks. No unused-block elimination is credited to this change.

Unconverted: `em_round_keys` still uses the checked paired-row key schedule for the public key; the EM/QuickSilver forward/inverse S-box and round relations remain algebraic verification over VOLE values. They are not whole AES encryption calls and cannot be replaced by this opcode. Shared AES tables and IV preparation also remain. The three changed functions account for the entire 29,072,732-cycle reduction; no separate non-AES change is present.

## Historical reconciliation and scope

The baseline source SHA-256 is `649405187462ef0e58a93b4325ce717287a38bdd805094d17786230942a60ef4`, exactly the archived `full-fixed-kat` source. Measured baseline cycles equal the historical **44,310,496**, difference **0**. Prepared IV, checked key schedule, balanced bounds and fixed tables are enabled in both variants. This comparison is against that optimized paired-row baseline, not an old unoptimized AES implementation.

Both use the same executable and unchanged pinned leanVM `05d8a464e96ee79132fdfc3ca9323ea6b427f76f` plus the existing 21 PR #3 patches (revalidated by bootstrap), Rust `nightly-2026-08-18`, stable executor, one thread, `low_memory=false`, `RAYON_NUM_THREADS=1`, `DBG_PROF=1`. Each measured process has an 8 GiB cgroup memory limit, zero swap and a 120-second runtime limit. Runs were serial on AMD Ryzen 9 PRO 8945HS. The preparation/build limit was 600 seconds. Host, binary and manifest identifiers are in `host.json`.

No full proof was attempted in this execution A/B. A later
[complete-proof measurement](../full-proof/REPORT.md) succeeded separately. One opcode counts as one VM instruction but additionally implies 10 AES round rows and 6 AES packing rows; these auxiliary rows are excluded from instruction cycles. Consequently this execution ratio does not predict proving time, proof memory, proof size, verifier cost or cryptographic security. The measurements were made locally before publication; this archive changes no upstream leanVM source or existing opcode constraint.

## Evidence and reproduction

`evidence/results.csv` contains all eight measured runs; `evidence/comparison.csv` contains the exact comparison; `evidence/summary.json` includes checked rejection statements and attribution. Path-normalized command arrays, stdout/stderr and resource records are retained in `evidence/`. The bulky per-PC profiles are omitted; their original hashes and checked aggregate attribution are retained (see `THIRD_PARTY.md`). `guest.patch` is the complete baseline-to-opcode guest diff. The formerly duplicated `implementation.patch` is recoverable from leanFAEST commit `c8983c6b`; the delivered harness, preparation/analysis scripts and checksummed support files are the reproduction sources. `preparation.json` pins generated sources, inputs and bindings. The support files are copies of public constants and the existing field isomorphism, never signature-specific acceptance advice; the two FAEST source files match revision `d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f` and retain the repository's FAEST MIT license.

With the parent experiment's pinned prerequisites/dependencies installed, run from `experiments/aes128-instruction`:

```sh
python3 tools/bootstrap.py
sh full-exec/reproduce.sh prepare
sh full-exec/reproduce.sh build
sh full-exec/reproduce.sh run full-exec/evidence-rerun
sh full-exec/reproduce.sh analyze full-exec/evidence-rerun
```

Use a fresh evidence directory for another run; existing profiles are refused. `analyze` requires profiles from a fresh execution directory; the published archive contains the aggregate summary only. To check the saved archive without new execution, run `python3 -m unittest discover -s experiments -p test_measurement_archives.py` from the repository root. The saved measurements used the source in `evidence/measured-runner.rs`; applying rustfmt to that snapshot produces the delivered Rust source exactly. Checks: all eight end-to-end execution controls; exact profile attribution and historical-source match; Python syntax; Rust formatting; Clippy with warnings denied. Publication checks and review availability are recorded in [the repository review record](../../../docs/review-status.md); no approval or security claim follows from these measurements.
