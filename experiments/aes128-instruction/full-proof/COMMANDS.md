# Commands and measurement contract

The archived measurement ran on 2026-12-15 at leanFAEST
`c8983c6bb4d185989e318cfc09f510db2d7552d4`. It was local at measurement time;
publication adds no new long measurement. [PLAN.md](PLAN.md) is the unchanged,
pre-run plan, including its historical no-publication scope.

## Verify the saved complete proof

Use Linux x86-64, Python 3.12+, Git, GNU patch, a C toolchain and Rustup.
From the repository root, check the archive without installing dependencies:

```sh
python3 -m unittest discover -s experiments -p 'test_*archive*.py'
```

Then prepare the pinned VM and the same guest/witnesses; no proof is generated:

```sh
cd experiments/aes128-instruction
python3 -m venv .deps-venv
. .deps-venv/bin/activate
python3 -m pip install -r requirements.txt
rustup toolchain install nightly-2026-08-18 --profile minimal --component clippy,rustfmt
python3 tools/bootstrap.py
python3 full-exec/prepare.py --reference full-exec/support
python3 full-proof/validate.py --prepared
cargo build --release --locked -j1 --manifest-path full-proof/harness/Cargo.toml --target-dir target
RAYON_NUM_THREADS=1 target/release/full-faest-proof-measurement check \
  full-exec/generated/opcode.py full-exec/generated/original.json full-proof/evidence/prove-32g.proof
RAYON_NUM_THREADS=1 target/release/full-faest-proof-measurement reject-proof \
  full-exec/generated/opcode.py full-exec/generated/rebound.json full-proof/evidence/prove-32g.proof
```

`check` recompiles the full guest, checks the independently expected original public
binding and verifies the saved proof in a new process. `reject-proof` must reject
that proof under the regenerated mutated-signature binding. Neither executes the
signature guest or produces a new proof. Runtime output is a new validation result,
not a replacement for the historical timings. The proof SHA-256 is
`d423403401b0fdfb02b4c916b77be38c93158b6df4b37c546b62116fc46c4a59`.

## Optional new measurement ladder

This section is deliberately separate from saved-proof verification. It requires
a systemd user manager, cgroup v2 accounting and sufficient host memory for the
32 GiB cap. Keep runs serial, with no concurrent worker-started builds or tests.
From the experiment directory, after the preparation/build above:

```sh
FULL_PROOF_OUTPUT="$PWD/out/full-proof-rerun"
python3 full-proof/run.py inspect-paired --evidence "$FULL_PROOF_OUTPUT"
python3 full-proof/run.py inspect-opcode --evidence "$FULL_PROOF_OUTPUT"
python3 full-proof/record_identity.py --evidence "$FULL_PROOF_OUTPUT"
python3 full-proof/run.py prove-8g --evidence "$FULL_PROOF_OUTPUT"
python3 full-proof/analyze.py --evidence "$FULL_PROOF_OUTPUT"
```

An OOM attempt returns nonzero. Inspect its resources, last unfinished phase and
CSV before proceeding. Only after an attributable resource stop, record the
decision and its measured supporting values in `escalation.json` in the fresh
output directory (the original schema is in [the archived decision](evidence/escalation.json)).
Do not copy the original decision or its measurements into a new run. If the 8 GiB
rung succeeds or fails semantically, do not escalate. The one permitted next rung is:

```sh
python3 full-proof/run.py prove-32g --evidence "$FULL_PROOF_OUTPUT"
python3 full-proof/run.py check --evidence "$FULL_PROOF_OUTPUT" --proof "$FULL_PROOF_OUTPUT/prove-32g.proof"
python3 full-proof/run.py reject-proof --evidence "$FULL_PROOF_OUTPUT" --proof "$FULL_PROOF_OUTPUT/prove-32g.proof"
python3 full-proof/run.py reject-exec --evidence "$FULL_PROOF_OUTPUT"
python3 full-proof/analyze.py --evidence "$FULL_PROOF_OUTPUT"
```

Named stages refuse overwrite/retry; unfinished runs require investigation. Proof
stages call `cpu::prove` once, without a preliminary execution. The wrapper fixes
`MemoryMax`, zero swap and `RAYON_NUM_THREADS=1`; the unchanged measured harness fixes
stable prover, one thread, `low_memory=false`, `log_inv_rate=1`. Child deadlines are
1,800/3,600 s, with a systemd 10-second cleanup margin and 5-second stop timeout.
`monitor.py` records child wall time, `wait4` peak RSS, thread/swap samples and cgroup
events. Its exit status is distinct from the child's recorded exit code/signal.

## Provenance and checks

[identity.json](evidence/identity.json) pins the measured source, binary, input,
patch and binding hashes. The Rust harness and proof are byte-for-byte unchanged.
Python wrappers now accept a fresh evidence directory; `validate.py` is read-only
and requires no original binary or local dependency cache. `--prepared` additionally
checks regenerated guests, inputs, binding and the final rejection predicate.

`original-artifact-sha256.json` retains the pre-publication hash record;
`publication-sha256.json` hashes delivered files. [publication.json](publication.json)
records exclusions and path/newline normalization. Large per-second sample logs,
duplicate systemd output and derived JSON copies are omitted; the checked sampling
summary, raw stdout/stderr, resource records, CSVs and proof remain. Historical
command arrays use `${AES_EXPERIMENT}` for this experiment directory and `${PATH}`
for the original environment path; they are provenance, not shell scripts.

```sh
cargo fmt --manifest-path full-proof/harness/Cargo.toml -- --check
cargo clippy --release --locked -j1 --manifest-path full-proof/harness/Cargo.toml --target-dir target -- -D warnings
python3 full-proof/validate.py --prepared
```

The original paired layout inspection overlapped a 2.30-second Clippy check; its
timing is diagnostic only. Neither original proving attempt overlapped a build,
test or second prover started by that worker. Review availability and publication
validation are in [the repository review record](../../../docs/review-status.md).
