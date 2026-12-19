# Build flags and run identity

Rust code-generation flags change leanFAEST timings materially. Every build under
`experiments/` therefore sets them explicitly and records them.

## The defect this replaces

The pinned leanVM checkout has a `.cargo/config.toml` with
`[target.'cfg(all())'] rustflags = ["-C", "target-cpu=native"]`. Cargo reads
`.cargo/config.toml` only from the working directory upwards, never from a path
dependency, so the line never applied to builds started under `experiments/`. Those
builds were generic x86-64 (SSE2 baseline) builds. A verbose build without `RUSTFLAGS`
contains no `target-cpu` in any `rustc` invocation (checked 2026-12-19).

## Profiles

`. experiments/buildflags.sh [generic|native]` (sourced; `verify.sh` does this for you):

| Profile | `RUSTFLAGS` | Target directory | Notes |
| --- | --- | --- | --- |
| `generic` (default) | `-C target-cpu=x86-64` | `target/` | Same code generation as an unset `RUSTFLAGS`; runs on any x86-64 CPU. |
| `native` | `-C target-cpu=native` | `target-native/` | What leanVM's own config intends. The binary only runs on CPUs like the build host. |

`RUSTFLAGS` in the environment overrides every Cargo config file, and the script clears
`CARGO_ENCODED_RUSTFLAGS`, `CARGO_BUILD_RUSTFLAGS` and `RUSTC_WRAPPER`, so nothing
ambient changes a profile. C code (the FAEST reference built by meson in `em128f`) is
unaffected: it keeps meson's `release` defaults.

## Recording and checking

- After every build, `verify.sh` runs `build_identity.py check-build`. It reads the
  fingerprint Cargo stores for each compiled unit and fails unless every recorded
  `rustflags` list equals the profile's exactly and the leanVM crates
  (`stable_lean_vm_core`, `stable_primitives`, `verifier`) are among them. A build with
  no `RUSTFLAGS` (the old defect) fails this check; a target directory that also holds
  units built with other flags must be deleted first.
- `build_identity.py record` writes `out/build-identity-<profile>.json` next to each
  experiment: profile, `RUSTFLAGS`, `rustc -vV`, the target features the compiler
  enabled, build host CPU and platform, the leanVM revision and the SHA-256 of each
  named binary. CI uploads these files as artifacts; the manual full-proof job also
  uploads the proof.
- The archived measurement tooling (`full-proof/run.py`, `record_identity.py`,
  `full-exec/run.py`) is hash-pinned with the publication and unchanged. It still runs
  the generic binaries in `target/release/` and its `identity.json` keeps
  `"rustflags": null`. A new measurement must also save `build_identity.py record`
  output beside it; for a native proof use `verify.sh aes128-full-proof native`, which
  uses `target-native/`.

## Condition of the published numbers

The archived measurements predate this mechanism. Their conditions, with the evidence:

| Published figures | Build | Evidence |
| --- | --- | --- |
| Complete opcode proof, its proving time and verification time | generic (no `RUSTFLAGS`) | `aes128-instruction/full-proof/evidence/identity.json`: `rustflags` and `cargo_build_rustflags` are `null` |
| Single-block AES128_ENC proofs | generic | `aes128-instruction/REPORT.md`: "no additional RUSTFLAGS" |
| Full-signature execution A/B | generic by construction | Built from the same directory and Cargo layout; no flag was recorded, and none could come from leanVM's config |
| leanXMSS / leanSPHINCS controls | generic, `RUSTFLAGS` empty | `single-signature-controls/provenance.json`, `REPORT.md` |
| EM-128f snapshot figures | generic by construction | Same Cargo layout; no flag recorded |

The published numbers are unchanged. They describe generic builds; a native build is a
different measurement condition and is not interchangeable with them. The deterministic
results (cycle counts, AES rows, proof sizes and bytes, accept/reject outcomes) do not
depend on the build, and `verify.sh aes128` asserts them under both profiles.
