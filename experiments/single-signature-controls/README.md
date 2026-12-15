# Single-signature control archive

The [report](REPORT.md), [CSV](results.csv) and [provenance](provenance.json)
describe one measured signature per scheme on 2026-12-15 JST. The saved proofs
are 223,872 bytes (XMSS) and 232,736 bytes (SPHINCS). This archive contains no
secret keys, signing seeds, compiled binaries or duplicate ZIP archive.

## Verify saved proofs without generating new ones

Run from this directory with Git, Rustup and a C toolchain installed:

```sh
mkdir -p .deps
git clone https://github.com/leanEthereum/leanVM.git .deps/leanvm
git -C .deps/leanvm checkout --detach 05d8a464e96ee79132fdfc3ca9323ea6b427f76f
cargo build --release --locked -j1
RAYON_NUM_THREADS=1 target/release/single-signature-controls check xmss xmss
RAYON_NUM_THREADS=1 target/release/single-signature-controls check sphincs sphincs
```

The pinned toolchain is selected by `rust-toolchain.toml`. The `check` command
reconstructs the expected public claim from the public fixture/message, verifies
the archived proof including its deferred bytecode claim, and rejects a changed
claim and a changed proof. It does not generate a proof or overwrite measurements.
Checks compile the unified guest and take a few seconds; their new durations are
not the archived measurements.

For a new measurement, first create a fresh directory containing only
`Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml`, `src/`, `measure.py`,
`run-case.sh`, and each case's `fixture.bin` and `message.bin`. Set up its pinned
`.deps/leanvm` and build as above, then run `sh run-case.sh xmss` followed by
`sh run-case.sh sphincs`. Linux cgroup v2, a user systemd manager and at least
40 GiB available host memory are required; the runner enforces the reported
32 GiB memory, zero swap, single-thread and 900 s limits. Preserve this archive:
the runner refuses completed cases. These are opt-in measurements, not fast checks.

## Publication provenance

`commands.txt` records historical commands with symbolic paths; it is not a
shell script. `${CONTROL_EXPERIMENT}` means this directory, `${LEANVM}` its
`.deps/leanvm`, `${CONTROL_REPOSITORY}` the original checkout, and
`${ORIGINAL_FAEST_EXPERIMENT}` an unavailable historical workspace used only for
the original metadata comparison. Current verification requires neither historical
workspace nor signer cache. `${HOME}` and `${PATH}` denote the reader's environment.

`provenance.json` retains original artifact hashes; `publication-sha256.json`
hashes the published files. Only path normalization, documentation, relative
Cargo/runner dependency paths and an early archived-case overwrite guard changed.
The measured Rust source, fixtures,
proofs, numerical results and stdout remain unchanged. Machine/boot IDs, the
machine-specific metadata collector, build binary/log, caches and redundant ZIP
are omitted. See [third-party notices](THIRD_PARTY.md).
