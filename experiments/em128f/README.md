# FAEST-EM-128f v3 optimized verifier experiment

The complete signature verification predicate has executed successfully in leanVM
on a reference KAT and an independently generated vector, and rejects recomputed
invalid witnesses. **This paired-row variant has no completed full proof.** The later local
[AES128_ENC variant](../aes128-instruction/full-proof/REPORT.md) has a verified complete proof.
The included proof is a conditional BAVC transition across two recursion levels,
with incomplete coverage. See [REPORT.md](REPORT.md) and [measured CSV](evidence/results.csv).

Checked paired-row AES lookups retain the reference FAEST-EM-128f v3 parameters,
SHAKE128 and the existing ISA. Native computations supply differential evidence and
advice; the guest constrains that advice. They are not a trusted in-guest oracle.

## Reproduce without proving

`sh ../verify.sh em128f` runs the same checks as CI without systemd (see the
[root README](../../README.md#reproduce)); Rust flags are explicit:
[BUILD-FLAGS.md](../BUILD-FLAGS.md). The bounded commands below build with default
flags (generic).

Use Linux x86-64, Python 3.12+, a C compiler, Meson, Ninja, Git, Rustup, and a working
systemd user manager with cgroup v2 memory accounting. Run from this directory:

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
rustup toolchain install nightly-2026-08-18 --profile minimal --component clippy,rustfmt
sh reproduce.sh setup
sh reproduce.sh prepare
sh reproduce.sh test
sh reproduce.sh exec
sh reproduce.sh verify-partial
sh reproduce.sh lint
```

`setup` fetches pinned public dependencies into ignored `.deps/` and builds local
native and Rust binaries. Existing dependencies must be clean and match their pins.
Instrumentation is applied only to a copied tree in `vendor/faest-trace/`.
`prepare` regenerates native traces, advice and guests, and verifies that the two
key guest sources match the measured originals byte for byte. Complete traces are
reused; incomplete traces are refused.

`test` checks public fixtures, provenance, native arithmetic, RSS accounting and
the optional proof-budget guard. `exec` exercises two positive vectors, five
message/key/signature mutations with fresh advice, four advice corruptions and
bounds checks. `verify-partial` verifies the archived root against the expected
binding and deferred bytecode, then rejects altered inputs, coverage, order and
proof bytes. None of these commands generates a proof.

Every process and its children are bounded by 8 GiB, swap 0 and 900 seconds, serial,
with one prover thread. A fresh Rust build can take several minutes; the full guest
execution suite takes a few minutes on the original host. Logs and monotonic resource
records go to ignored `logs/` and `out/`, separately from historical `evidence/`.
There is no unbounded fallback. The 32 GiB failed proof is archived evidence, not a
resource recommendation. The script never retries it.

## Pins and public inputs

| Component | Exact revision |
| --- | --- |
| leanVM | `05d8a464e96ee79132fdfc3ca9323ea6b427f76f` |
| faest-ref v3.0.4 | `d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f` |
| Original leanFAEST helpers and KAT | `f8bb6337d1193f5a9cfe514d94dfcdb7499ba392` |
| Rust | `nightly-2026-08-18`; rustc `1.100.0-nightly (8fa1c96cf 2026-08-17)` |
| Python AES checker | `cryptography==49.0.0` |

`inputs/manifest.json` pins six public files. The KAT is count 0 of
`PQCsignKAT_faest_em_128f.rsp`: pk 32 bytes, message 33 bytes, signature 4,170 bytes.
The independent message is 61 bytes. Secret signing keys and the full secret-bearing
KAT record are excluded. The original KAT file hash is provenance; reproduction uses
the included public triple.

The public binding is SHAKE128-32 of
`"FAEST-EM-128f-v3:verification\0" || msg_len_le64 || pk || msg || sig`:
`fb0e121a0ca310ff3254935ec514098df1dc10d6e830dcfbad700549e878f825` for this KAT.
The guest consumes actual bytes and is compiled for message length, not expected
signature or transcript values. Same-length negatives use identical guest source.

## Layout and coverage

- `dsl/`: constrained AES key schedule, PRG, BAVC, VOLE, field and EM arithmetic,
  conditional tile transitions and recursion.
- `tools/`: guest/advice generators, independent differential computations,
  instrumentation, tests and resource measurements.
- `harness/`: execution, proving, checking, field mapping and recursive envelopes.
- `native/`: native acceptance/rejection/timing control and trace hooks.
- `evidence/`: historical measurements, tests, identifiers and one small final
  **partial** proof. Large witnesses, intermediate proofs, binaries and traces are excluded.
- `provenance.json`, [THIRD_PARTY.md](THIRD_PARTY.md), `licenses/`: lineage and notices.

The whole guest covers parsing/bounds, SHAKE128 domain separation and all lanes,
challenge-derived openings, AES-PRG VOLE reconstruction, consistency, QuickSilver/EM
arithmetic and final Fiat–Shamir equality. The split path covers only seed and leaf
commitment transitions. Its root covers parents `[2176,2303)` and physical commitments
`[0,128)`. The incoming seed state is committed but **not proven from zero**.
Completion is zero; full coverage and the original full verifier reject this root.

For deliberate partial-proof regeneration, see [PARTIAL.md](PARTIAL.md). It is not
run by the default commands or as part of publication. There is no completed split
full-signature verifier, end-to-end old-AES baseline or overall speedup measurement.
The AES-only `7997.975 -> 1317.975` figures are not full-signature results.
There is no formal verification or 128-bit soundness claim for the combined system.
Independent review status and limitations are in [the repository review record](../../docs/review-status.md).
