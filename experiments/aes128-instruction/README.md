# Experimental AES128_ENC instruction

This isolated prototype adds one guest opcode, `result = aes128_enc(key, block)`,
to leanVM revision `05d8a464e96ee79132fdfc3ca9323ea6b427f76f`. The stable prover
and native verifier constrain the complete AES-128 encryption, including the
key schedule and VM memory binding. The executor uses RustCrypto AES; its result
is checked by the algebraic proof rather than accepted as host advice.

The 21 per-file patches live in this leanFAEST directory. Bootstrap archives the
exact upstream revision and applies the checksummed patches under ignored
`.deps/leanvm`; it never edits or pushes an upstream checkout. No upstream merge
or submission is part of this experiment. The later
[full execution A/B](full-exec/REPORT.md) integrates the opcode into the complete
FAEST guest's PRG calls. The [complete-signature proof](full-proof/REPORT.md)
subsequently completed and verified; [saved-proof commands](full-proof/COMMANDS.md)
reproduce its verification without another proof attempt.

## Reproduce

Without a systemd user manager, `sh ../verify.sh aes128 [generic|native]` runs the
fast, proof-free checks CI runs (see the [root README](../../README.md#reproduce));
`sh ../verify.sh aes128-full-proof` regenerates the complete proof. Rust flags are
explicit and change timings materially: [BUILD-FLAGS.md](../BUILD-FLAGS.md). The
commands below are the bounded measurement path and build with default flags (generic).

Use Linux x86-64, Python 3.12+, Git, GNU patch, rustup, and a systemd user manager
with cgroup v2 memory accounting. Run from a clean leanFAEST checkout:

```sh
cd experiments/aes128-instruction
python3 -m venv .deps-venv
. .deps-venv/bin/activate
python3 -m pip install -r requirements.txt
rustup toolchain install nightly-2026-08-18 --profile minimal --component clippy,rustfmt
sh reproduce.sh setup
python3 -m unittest discover -s tools -p test_package.py
sh reproduce.sh test
sh reproduce.sh core-test
sh reproduce.sh build
sh reproduce.sh prove opcode
sh reproduce.sh check opcode
sh reproduce.sh prove paired
sh reproduce.sh check paired
python3 tools/benchmark.py
```

The shell commands bound each process tree to 8 GiB, no swap and 900 seconds.
The six benchmark proofs run serially in fresh processes, three per variant.
`out/benchmark.json` retains every measurement and proof hash; `logs/` retains
stdout/stderr. The standalone `check` command reads the saved proof and invokes
the verifier without executing host AES. Failing commands return nonzero.
CI uses direct Cargo/CLI commands on its isolated runner, with a 15-minute job
limit rather than the local systemd wrapper.

For an existing local Git object store, replace setup with
`python3 tools/bootstrap.py --source /path/to/leanVM`. This is read-only with
respect to that store. Bootstrap refuses to overwrite an already patched tree
that differs. Patch checksums provide reproducibility, not independent trust.

## Interface and scope

`Aes128Enc { key, block, out }` uses three frame-relative offsets to 128-bit VM
cells. The low byte of the cell is AES byte zero. The compiler emits opcode 6
directly; the VM advances one instruction and records one opcode trace row.
Aliasing obeys leanVM's existing immutable memory semantics. Auxiliary table
IDs 7 and 8 cannot be encoded as guest instructions.

The CLI takes key, plaintext and expected ciphertext as 32 hex characters each,
in conventional AES byte order. The key and plaintext occupy the two public
input cells; an assertion in the compiled program fixes the expected ciphertext.
This makes all three bindings externally checkable. It is a public-key test
statement, not a demonstration of secret-key privacy.

Supported: ISA encoding/execution, zkdsl compiler, stable prover, native verifier.
Not implemented: experimental prover, recursive verifier guest, formal Lean
proofs, an AES round guest opcode or persistent expanded-key reuse. The transcript
identifier is `leanfaest-aes128-v1`; these
proofs intentionally do not share the original leanVM proof format identifier.

See [CONSTRAINTS.md](CONSTRAINTS.md) for the relation and claim accounting,
[REPORT.md](REPORT.md) for measured results, and
[the review record](../../docs/review-status.md) for review coverage.
Tests provide evidence of behavior; they do not establish a security
level or replace a cryptographic review.
