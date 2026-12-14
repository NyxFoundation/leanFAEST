#!/bin/sh
# Every build/test process and its children stay inside one bounded cgroup.
set -eu
cd "$(dirname "$0")"
export RAYON_NUM_THREADS=1
mkdir -p out logs guest
bounded() {
    stage=$1
    shift
    systemd-run --user --wait --pipe -p MemoryMax=8G -p MemorySwapMax=0 \
        -p OOMPolicy=continue -p RuntimeMaxSec=900 --working-directory="$PWD" \
        --setenv=RAYON_NUM_THREADS=1 --setenv="PATH=$PATH" \
        python3 tools/measure.py "$stage" "$@"
}
case "${1---help}" in
    setup)
        bounded publication-dependencies python3 tools/bootstrap.py dependencies
        bounded publication-native-build python3 tools/bootstrap.py native
        bounded publication-rust-build cargo build --release --locked -j1
        ;;
    prepare)
        bounded publication-prepare python3 tools/prepare_snapshot.py
        ;;
    test)
        bounded publication-unit python3 -m unittest discover -s tools -p 'test_publication.py'
        bounded publication-reference-unit python3 tools/test_reference.py
        bounded publication-measure-unit python3 tools/test_measure.py
        bounded publication-budget-unit python3 tools/test_boundary_budget.py
        ;;
    exec)
        bounded publication-native-kat build/native-control verify inputs/kat
        bounded publication-native-independent build/native-control verify inputs/independent
        bounded publication-full-tests python3 tools/test_full.py --fixed
        bounded publication-bounds-tests python3 tools/test_bounds.py
        bounded publication-shake-tests python3 tools/test_guests.py --exec-only
        ;;
    verify-partial)
        bounded publication-partial-check python3 tools/test_published_proof.py
        ;;
    lint)
        bounded publication-clippy cargo clippy --release --locked -j1 --all-targets -- -D warnings
        ;;
    --help)
        echo 'usage: sh reproduce.sh setup|prepare|test|exec|verify-partial|lint'
        echo 'No command generates a proof. See README.md for prerequisites and cost.'
        ;;
    *) echo 'Unknown command; use --help.' >&2; exit 2 ;;
esac
