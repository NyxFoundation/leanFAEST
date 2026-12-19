# leanFAEST

An experimental **FAEST-EM-128f v3 verifier for leanVM**. The complete signature
predicate, including final Fiat–Shamir acceptance and binding of `(pk, message,
signature)`, has produced a proof with the local **AES128_ENC prototype**; a separate
verifier process accepted the saved proof. The opcode is carried as 21 pinned local
patches, with no upstream leanVM changes. This project is unaffiliated with FAEST
and leanEthereum.

## One-signature measurements

Seconds below are the recorded operation times, excluding compilation. Each row
has one positive sample on AMD Ryzen 9 PRO 8945HS; FAEST execution and proving are
separate runs. The FAEST execution A/B includes profiling and is **execution-only**.

| Guest | Executed VM steps | Execution, s | Proving, s | Saved proof, bytes | Verification, s |
| --- | ---: | ---: | ---: | ---: | ---: |
| FAEST, optimized paired-row AES | 44,310,496 | 11.457025660 | OOM; no proof | — | — |
| FAEST, AES128_ENC | 15,237,764 | 2.070892429 | 1,601.644901759 | 343,440 | 0.142623861 |
| leanXMSS control | 18,056 | 0.007966355 | 4.652244349 | 223,872 | 0.028073654 |
| leanSPHINCS control | 21,081 | 0.009130071 | 7.157277686 | 232,736 | 0.029520116 |

The opcode proof reached **17,695,096,832 bytes peak process RSS** under a 32 GiB
cap; its 8 GiB attempt OOMed. The historical paired proof OOMed at 32 GiB after
896.773738901 s of process wall time. That failure is not a completed proving-time
denominator: **no full-proof speedup ratio is established**. Opcode auxiliary AES
rows are additional to the instruction counts above.

All use pinned leanVM `05d8a464`, the stable prover and one thread. The FAEST A/B
and new proof use local opcode patches; the historical paired proof is unpatched.
The controls use unpatched leanVM, different hash functions,
guests and padding, and bind `(pk, message)` without the concrete signature. XMSS
uses a benchmark pruned key. FAEST execution caps were 8 GiB/120 s; proof attempts
were 8 GiB/1,800 s then 32 GiB/3,600 s; controls used 32 GiB/900 s per case. This is
not a like-for-like security or signature-scheme comparison. Exact conditions,
raw records and CSVs: [execution A/B](experiments/aes128-instruction/full-exec/REPORT.md),
[complete proof](experiments/aes128-instruction/full-proof/REPORT.md),
[controls](experiments/single-signature-controls/REPORT.md).

## Reproduce

Needs Linux x86-64, Python 3.12+, Git, GNU patch, a C toolchain and rustup (the pinned
`nightly-2026-08-18` and every dependency version are installed or fetched by the
commands). Run from a fresh checkout. CI runs exactly these commands
([`verify.yml`](.github/workflows/verify.yml)); none of them generates a complete-signature proof.

| Published figure | Command | What it checks | Time¹ |
| --- | --- | --- | ---: |
| Archive integrity (hashes, CSVs, saved-proof records) | `sh experiments/verify.sh archives` | Evidence files match their recorded hashes and raw records | seconds |
| 44,310,496 and 15,237,764 VM steps; 22,802 `AES128_ENC` rows; accept/reject of all eight execution cases | `sh experiments/verify.sh aes128` | Executes the full FAEST guests on the archived KAT, asserts the recorded cycle and row counts and that every negative control rejects at its recorded site | about 3 min |
| 343,440-byte complete proof; 182,832 and 184,960-byte single-block proofs | `sh experiments/verify.sh aes128` | Verifies each archived proof in a fresh process against its expected public binding; rejects a changed binding, key/block/ciphertext or proof byte; also proves and verifies two small fresh single-block proofs | included |
| 223,872 and 232,736-byte leanXMSS / leanSPHINCS control proofs | `sh experiments/verify.sh controls` | Verifies both archived proofs against the claim rebuilt from public inputs; rejects a changed claim and proof | about 3 min |
| EM-128f execution on the KAT and an independent vector, rejected mutations, 278,696-byte partial proof | `sh experiments/verify.sh em128f` | Builds the pinned FAEST C reference and guests, replays the executions and negative controls, verifies the archived partial root | about 8 min |
| Unit tests, clippy, fmt of the opcode patches | `sh experiments/verify.sh aes128-tests` | Cargo tests with `--locked`, `-D warnings` | about 3 min |
| Proving 1,601.644901759 s; 17,695,096,832 bytes peak RSS | `sh experiments/verify.sh aes128-full-proof` | **Regenerates** the complete opcode proof and verifies it; asserts size and SHA-256, not time. Needs ≥ 24 GiB RAM. CI: manual `workflow_dispatch` on a larger runner only | same order as the published run |
| Execution seconds (11.457…, 2.071…), verification seconds (0.1426…) | `sh experiments/aes128-instruction/full-exec/reproduce.sh run <fresh-dir>`; `verify.sh aes128` prints the verification time | Timings only; need a systemd user manager with cgroup v2. Compare only with your own runs of one build profile | about 3 min |
| Control proving seconds (4.65…, 7.16…) | [control README](experiments/single-signature-controls/README.md) | Fresh proving runs, opt-in | minutes |

¹ Measured on a 16-thread workstation from a fresh clone, cold dependency download included.
The GitHub-hosted jobs have their own limits (10–40 min per job, see the workflow).
`aes128` runs once per build profile; the deterministic assertions hold under both.

**Build profile.** Rust flags change timings materially, so they are explicit and
recorded: `generic` (`-C target-cpu=x86-64`, default) or `native`
(`-C target-cpu=native`), chosen with `sh experiments/verify.sh <part> [generic|native]`.
The published timings in this README come from generic builds: leanVM's own
`target-cpu=native` setting never reached builds under `experiments/` (evidence per
figure in BUILD-FLAGS.md). Only compare a timing with a run of the same profile. Details, the check that the flags took effect,
the recorded `build-identity-<profile>.json`, and the condition of each published figure:
[experiments/BUILD-FLAGS.md](experiments/BUILD-FLAGS.md).

The long measurement ladders (fresh output directories, systemd cgroup limits) remain in the
[complete-proof commands](experiments/aes128-instruction/full-proof/COMMANDS.md) and the
per-experiment READMEs.

## Limits and implementation

There is **no independent review, formal verification, or security-level claim**
for the combined system. Single samples do not establish timing distributions.
Complete recursive FAEST aggregation and upstream claim-type integration remain
unproven; the earlier partial BAVC proof is not complete signature coverage.

- [Opcode, constraints and tests](experiments/aes128-instruction/README.md);
  [paired guest and partial recursion](experiments/em128f/README.md).
- [Review status](docs/review-status.md), [historical design and remaining work](docs/design-review.md),
  [original spike](docs/genesis-spike.md), and [input provenance/licenses](experiments/em128f/THIRD_PARTY.md).
