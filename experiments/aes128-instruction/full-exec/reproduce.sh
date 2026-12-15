#!/bin/sh
# Local full-signature execution only. No proof or publication entry point.
set -eu
cd "$(dirname "$0")/.."
bounded() {
    stage=$1
    shift
    systemd-run --user --wait --pipe -p MemoryMax=8G -p MemorySwapMax=0 \
        -p RuntimeMaxSec=600 --working-directory="$PWD" \
        --setenv=RAYON_NUM_THREADS=1 --setenv="PATH=$PATH" \
        python3 tools/measure.py "$stage" "$@"
}
case "${1---help}" in
    prepare)
        mkdir -p out logs
        bounded full-ab-prepare python3 full-exec/prepare.py --reference full-exec/support
        ;;
    build)
        mkdir -p out logs
        bounded full-ab-build cargo build --release --locked -j1 --bin full_faest_exec
        ;;
    run)
        python3 full-exec/run.py --evidence "${2-full-exec/evidence-rerun}"
        ;;
    analyze)
        python3 full-exec/analyze.py --evidence "${2-full-exec/evidence-rerun}"
        ;;
    --help)
        echo 'usage: sh full-exec/reproduce.sh prepare|build|run|analyze [evidence-directory]'
        ;;
    *) echo 'Unknown command; use --help.' >&2; exit 2 ;;
esac
