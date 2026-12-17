# AES128_ENC prototype results

Measured on 2026-12-15. The dedicated instruction generates a real single-block
stable proof that the native verifier accepts. Its algebraic relation includes
all ten AES rounds, the complete key expansion and input/output VM memory
binding. It uses 468 stacked claims with the original 512 limit and 13 batching
grinding bits. No proof-system limit was increased.

## Same-setting single-block comparison

Three serialized fresh-process runs per variant, alternating opcode/paired.
Host: AMD Ryzen 9 PRO 8945HS, Linux x86-64; Rust nightly-2026-08-18,
release with thin LTO and one codegen unit, no additional RUSTFLAGS.
Stable prover: one thread, log inverse rate 1. Each process tree was limited
to 8 GiB, zero swap and 900 seconds. No benchmark ran alongside this task's
build, tests or coverage collection; unrelated host activity was not controlled.

| Measured quantity | Dedicated opcode | Current fixed-table paired-row guest |
| --- | ---: | ---: |
| VM steps | 9 | 5,671 |
| Dedicated AES opcode instances | 1 | 0 |
| Proving time, median | 1.258139 s | 1.958502 s |
| Proving time, min–max | 1.239993–1.300399 s | 1.920722–2.028041 s |
| In-process verification, median | 11.967 ms | 15.425 ms |
| Standalone verification, median | 15.920 ms | 18.923 ms |
| Proof bytes | 182,832 | 184,960 |
| Kernel process peak RSS, median | 15.563 MiB | 25.883 MiB |
| Cgroup peak memory, median | 18.855 MiB | 29.070 MiB |
| Committed field words | 54,263 | 176,981 |
| Stacked claims, actual verifier count | 468 | 468 |
| Generated proofs / standalone checks accepted | 3 / 3 | 3 / 3 |

These are measurements, not estimates. Proving time starts immediately before
`StableProver::prove`, includes its internal execution, and excludes guest
compilation, initialization, the first diagnostic execution, verification and
file output. Both variants receive the same initialization and diagnostic
execution before proving. Memory peaks cover the whole command process, including
setup and verification; cgroup memory additionally covers the measurement helper
and charged cache. Sampled RSS is a lower bound and is not the headline peak.

Both variants use the same patched prover/verifier. The paired guest leaves the
three AES tables empty, with their valid padding still present; it is not a
measurement of an unmodified upstream binary. Both bind the same public key and
plaintext and assert the same ciphertext. The paired guest uses the repository's
current fixed-table lookup transformation, paired key schedule and inlined block
encryption. One-time lookup-table initialization, public-input unpacking and one
key schedule are included. This does not represent amortized multi-block cost.

The drastic VM-step reduction is not the proof-time speedup: internal round,
packing and common proof work remain. No full-signature proof was run, no
full-signature speedup is inferred, and no security level is asserted.
Round-level instructions and key reuse are discussed in [CONSTRAINTS.md](CONSTRAINTS.md).

## Evidence and reproduction

[Benchmark metadata](evidence/benchmark.json) links all six raw run records,
each containing prove/check commands, timings, memory counters and proof hash.
[Source identifiers](evidence/source-identifiers.json) fix the dependency revision,
patch-manifest hash and baseline source hashes. The first proof of each variant
is archived as [opcode.proof.bin](evidence/opcode.proof.bin) and
[paired.proof.bin](evidence/paired.proof.bin). After README setup/build, verify
those archived artifacts without regenerating them:

```sh
for variant in opcode paired; do
  target/release/aes128-instruction-experiment check "$variant" \
    000102030405060708090a0b0c0d0e0f 00112233445566778899aabbccddeeff \
    69c4e0d86a7b0430d8cdb78070b4c55a "evidence/$variant.proof.bin"
done
```

## Validation and remaining review

- Five guest tests pass: FIPS known answer, dedicated opcode emission, four
  differential vectors through both guests, malformed input/arity rejection,
  auxiliary-opcode rejection and padding/parameter checks.
- All 46 selected upstream library tests pass: 22 stable core, 20 verifier,
  four ISA. The AES additions compare algebraic round traces against RustCrypto
  on 256 deterministic blocks. This oracle is independent of the algebraic
  implementation; the executor itself also uses RustCrypto.
- Twenty-nine mutated committed witness proofs are rejected by native
  verification. Cases cover state/key/S-box changes, first/final round handling,
  multi-hot selectors, call identities and splicing, packing roles/limbs/bits,
  memory values/addresses/counters and padding. A coherently recomputed AES trace
  with a changed key but unchanged VM memory is also rejected in this count.
- A valid three-call proof with reordered physical internal rows is accepted.
  Changed public input, modified/truncated proof bytes and wrong announced
  internal-row counts are rejected.
- Four packaging tests, exact-pin network bootstrap, local-source bootstrap,
  root all-target Clippy and patched library Clippy with `-D warnings` pass.
  All six measured proofs pass an additional independent-process verification.

Raw test results are in [core-tests.txt](evidence/core-tests.txt) and
[guest-tests.txt](evidence/guest-tests.txt). Targeted LLVM coverage of the valid
multi-call proof gives line coverage of 100% for ISA AES, 84.91% for stable AES
tables and 81.47% for verifier AES forms; [coverage.json](evidence/coverage.json)
contains exact counts and the command. Whole-project and branch coverage are
not established. The instrumented full-suite run was stopped after 433 seconds
because of instrumentation overhead; its [resource record](evidence/coverage-full-stopped.resources.json)
is preserved. The ordinary complete selected suite passed separately.

There is no remaining implementation blocker for this scoped native prototype.
The required Pi review tool is unavailable: bonsai2 and gemini-3.8-flash were
not run, and all changes remain independently unreviewed. See [the review record](../../docs/review-status.md).
Experimental prover, recursive verifier and formal Lean integration are absent;
passing these tests must not be presented as formal soundness or production readiness.
