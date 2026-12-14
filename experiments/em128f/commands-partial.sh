#!/bin/sh
# Explicit opt-in: nine conditional partial proof calls, never a full FAEST proof.
set -eu
cd "$(dirname "$0")"
export RAYON_NUM_THREADS=1
if [ "${1-}" != --prove-partial ] || [ -e out/boundary-budget.json ]; then
    echo 'usage: sh commands-partial.sh --prove-partial (fresh prepared copy only)' >&2
    exit 2
fi
bounded() { python3 tools/boundary_budget.py "$@"; }
bounded partial-prepare python3 tools/boundary_guest.py
for index in 34 35 36 37; do
    bounded "boundary-$index-proof" env FAEST_TRACE=1 target/release/boundary-run \
        leaf-prove "inputs/boundary-$index.json" "out/boundary-$index"
done
bounded boundary-left-proof env FAEST_TRACE=1 target/release/boundary-run \
    node-prove out/boundary-34.proof out/boundary-35.proof out/boundary-left
bounded boundary-right-proof env FAEST_TRACE=1 target/release/boundary-run \
    node-prove out/boundary-36.proof out/boundary-37.proof out/boundary-right
bounded boundary-level2-proof env FAEST_TRACE=1 target/release/boundary-run \
    node-prove out/boundary-left.proof out/boundary-right.proof out/boundary-level2
bounded boundary-mixed-proof env FAEST_TRACE=1 target/release/boundary-run \
    leaf-prove inputs/boundary-mixed-36.json out/boundary-mixed-36
bounded boundary-forged-proof env FAEST_TRACE=1 target/release/boundary-run \
    leaf-prove inputs/boundary-forged-36.json out/boundary-forged-36
bounded boundary-tests python3 tools/test_boundary.py
