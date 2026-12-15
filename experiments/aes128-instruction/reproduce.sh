#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p out logs
bounded() {
    stage=$1
    shift
    systemd-run --user --wait --pipe -p MemoryMax=8G -p MemorySwapMax=0 \
        -p OOMPolicy=continue -p RuntimeMaxSec=900 --working-directory="$PWD" \
        --setenv="PATH=$PATH" python3 tools/measure.py "$stage" "$@"
}
case "${1---help}" in
    setup) bounded setup python3 tools/bootstrap.py ;;
    build) bounded build cargo build --release --locked -j1 ;;
    test) bounded guest-tests cargo test --release --locked -j1 -- --test-threads=1 ;;
    core-test) bounded core-tests cargo test --release --locked --manifest-path .deps/leanvm/Cargo.toml -p stable_lean_vm_core -p verifier -p isa --lib -- --test-threads=1 ;;
    prove)
        variant=${2-opcode}
        case "$variant" in opcode|paired) ;; *) exit 2 ;; esac
        bounded "$variant-proof" target/release/aes128-instruction-experiment prove "$variant" \
            000102030405060708090a0b0c0d0e0f 00112233445566778899aabbccddeeff \
            69c4e0d86a7b0430d8cdb78070b4c55a "out/$variant.proof.bin"
        ;;
    check)
        variant=${2-opcode}
        case "$variant" in opcode|paired) ;; *) exit 2 ;; esac
        bounded "$variant-check" target/release/aes128-instruction-experiment check "$variant" \
            000102030405060708090a0b0c0d0e0f 00112233445566778899aabbccddeeff \
            69c4e0d86a7b0430d8cdb78070b4c55a "out/$variant.proof.bin"
        ;;
    --help) echo 'usage: sh reproduce.sh setup|build|test|core-test|prove [opcode|paired]|check [opcode|paired]' ;;
    *) exit 2 ;;
esac
