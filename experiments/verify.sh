#!/bin/sh
# Fast, proof-free verification of the published leanFAEST artifacts.
#
#   sh experiments/verify.sh archives
#   sh experiments/verify.sh aes128 [generic|native]
#   sh experiments/verify.sh em128f [generic|native]
#   sh experiments/verify.sh controls [generic|native]
#
# GitHub Actions runs exactly these commands (.github/workflows/verify.yml), so a green
# CI job and a local run are the same check.  Nothing here generates a proof of the
# full signature; archived proofs are verified in fresh processes and negative controls
# must reject.  Requires Linux x86-64, Python 3.12+, git, GNU patch, a C toolchain and
# rustup (the pinned nightly is installed on demand).  em128f also needs no system
# meson/ninja: pinned copies are installed into a venv.
#
# The Rust build profile (RUSTFLAGS and target directory) comes from buildflags.sh and
# defaults to `generic`; see the "Build profile" notes in the root README.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
part=${1:-}
profile=${2:-generic}
PIN=05d8a464e96ee79132fdfc3ca9323ea6b427f76f
TOOLCHAIN=nightly-2026-08-18

venv() {
    if [ -z "${VIRTUAL_ENV:-}" ]; then
        [ -d "$here/.venv-verify" ] || python3 -m venv "$here/.venv-verify"
        . "$here/.venv-verify/bin/activate"
    fi
    python3 -m pip install --quiet --requirement "$here/requirements-verify.txt"
}

toolchain() {
    rustup toolchain install "$TOOLCHAIN" --profile minimal --component clippy,rustfmt
}

# POSIX sh (dash) ignores arguments to `.`; a function parameter reaches buildflags.sh.
flags() { . "$here/buildflags.sh" "$1"; }

# Build, then prove from cargo's own fingerprints that RUSTFLAGS reached every unit,
# including the leanVM crates (the 2026-12 defect: they silently got no target-cpu).
build() {
    cargo build --release --locked "$@"
    python3 "$here/build_identity.py" check-build "$CARGO_TARGET_DIR"
}

# Pinned VM, patches, guest preparation and both binaries, with recorded identity.
aes128_build() {
    venv
    toolchain
    cd "$here/aes128-instruction"
    flags "$profile"
    python3 tools/bootstrap.py
    python3 -m unittest discover -s tools -p 'test_package.py'
    build
    python3 full-exec/prepare.py --reference full-exec/support
    python3 full-proof/validate.py --prepared
    build --manifest-path full-proof/harness/Cargo.toml --target-dir "$CARGO_TARGET_DIR"
    mkdir -p out
    python3 ../build_identity.py record --output "out/build-identity-$LEANFAEST_BUILD.json" \
        "$CARGO_TARGET_DIR/release/aes128-instruction-experiment" \
        "$CARGO_TARGET_DIR/release/full_faest_exec" \
        "$CARGO_TARGET_DIR/release/full-faest-proof-measurement"
}

case "$part" in
archives)
    venv
    cd "$here/.."
    python3 -m unittest discover -s experiments -p 'test_*archive*.py'
    python3 -m unittest discover -s experiments/em128f/tools -p 'test_publication.py'
    python3 experiments/em128f/tools/test_reference.py
    python3 experiments/em128f/tools/test_boundary_budget.py
    sh -n experiments/em128f/reproduce.sh
    sh -n experiments/em128f/commands-partial.sh
    sh -n experiments/verify.sh
    ;;
aes128)
    aes128_build
    python3 tools/verify_archive.py
    # Small, fresh single-block proofs: generated and then verified in a second process.
    for variant in opcode paired; do
        "$CARGO_TARGET_DIR/release/aes128-instruction-experiment" prove "$variant" \
            000102030405060708090a0b0c0d0e0f 00112233445566778899aabbccddeeff \
            69c4e0d86a7b0430d8cdb78070b4c55a "out/$variant.$LEANFAEST_BUILD.proof.bin"
        "$CARGO_TARGET_DIR/release/aes128-instruction-experiment" check "$variant" \
            000102030405060708090a0b0c0d0e0f 00112233445566778899aabbccddeeff \
            69c4e0d86a7b0430d8cdb78070b4c55a "out/$variant.$LEANFAEST_BUILD.proof.bin"
    done
    ;;
aes128-full-proof)
    # MANUAL ONLY.  Regenerates the 343,440-byte complete-signature proof.  The published
    # run peaked at 17,695,096,832 bytes RSS and took 1,601.644901759 s (generic build,
    # Ryzen 9 PRO 8945HS, one thread): it does not fit a standard GitHub-hosted runner.
    # Asserts the deterministic outcome (proof size and bytes), never the timing.
    aes128_build
    mem_kib=$(awk '/MemTotal/ {print $2}' /proc/meminfo)
    if [ "$mem_kib" -lt 25165824 ]; then
        echo "need >= 24 GiB RAM for the full proof (have $((mem_kib / 1048576)) GiB)" >&2
        exit 2
    fi
    export RAYON_NUM_THREADS=1
    harness="$CARGO_TARGET_DIR/release/full-faest-proof-measurement"
    proof="out/full-opcode.$LEANFAEST_BUILD.proof"
    rm -f "$proof"
    start=$(date +%s)
    "$harness" prove full-exec/generated/opcode.py full-exec/generated/original.json "$proof"
    echo "proving wall seconds (this host, $LEANFAEST_BUILD build): $(( $(date +%s) - start ))"
    "$harness" check full-exec/generated/opcode.py full-exec/generated/original.json "$proof"
    "$harness" reject-proof full-exec/generated/opcode.py full-exec/generated/rebound.json "$proof"
    test "$(wc -c < "$proof")" -eq 343440
    echo "d423403401b0fdfb02b4c916b77be38c93158b6df4b37c546b62116fc46c4a59  $proof" | sha256sum -c -
    ;;
aes128-tests)
    venv
    toolchain
    cd "$here/aes128-instruction"
    flags "$profile"
    python3 tools/bootstrap.py
    cargo test --release --locked -- --test-threads=1
    cargo test --release --locked --manifest-path .deps/leanvm/Cargo.toml \
        -p stable_lean_vm_core -p verifier -p isa --lib -- --test-threads=1
    cargo clippy --release --locked --all-targets -- -D warnings
    cargo clippy --release --locked --manifest-path .deps/leanvm/Cargo.toml \
        -p stable_lean_vm_core -p verifier -p isa -p zkdsl_compiler --lib -- -D warnings
    cargo clippy --release --locked --manifest-path full-proof/harness/Cargo.toml \
        --target-dir "$CARGO_TARGET_DIR" -- -D warnings
    cargo fmt --manifest-path full-proof/harness/Cargo.toml -- --check
    ;;
em128f)
    venv
    toolchain
    cd "$here/em128f"
    flags "$profile"
    export RAYON_NUM_THREADS=1
    mkdir -p out logs guest
    python3 tools/bootstrap.py native
    build
    python3 tools/prepare_snapshot.py
    python3 -m unittest discover -s tools -p test_publication.py
    python3 tools/test_reference.py
    python3 tools/test_measure.py
    python3 tools/test_boundary_budget.py
    build/native-control verify inputs/kat
    build/native-control verify inputs/independent
    python3 tools/test_full.py --fixed
    python3 tools/test_bounds.py
    python3 tools/test_guests.py --exec-only
    python3 tools/test_published_proof.py
    python3 ../build_identity.py record --output "out/build-identity-$LEANFAEST_BUILD.json" \
        "$CARGO_TARGET_DIR/release/faest-run" "$CARGO_TARGET_DIR/release/boundary-run"
    ;;
controls)
    toolchain
    cd "$here/single-signature-controls"
    flags "$profile"
    mkdir -p .deps
    if [ ! -d .deps/leanvm/.git ]; then
        git init --quiet .deps/leanvm
        git -C .deps/leanvm fetch --quiet --depth=1 https://github.com/leanEthereum/leanVM.git "$PIN"
        git -C .deps/leanvm checkout --quiet --detach FETCH_HEAD
    fi
    test "$(git -C .deps/leanvm rev-parse HEAD)" = "$PIN"
    test -z "$(git -C .deps/leanvm status --porcelain)"
    build
    mkdir -p out
    python3 ../build_identity.py record --output "out/build-identity-$LEANFAEST_BUILD.json" \
        "$CARGO_TARGET_DIR/release/single-signature-controls"
    export RAYON_NUM_THREADS=1
    for scheme in xmss sphincs; do
        "$CARGO_TARGET_DIR/release/single-signature-controls" check "$scheme" "$scheme"
    done
    ;;
*)
    echo 'usage: sh experiments/verify.sh archives|aes128|aes128-tests|aes128-full-proof|em128f|controls [generic|native]' >&2
    exit 2
    ;;
esac
