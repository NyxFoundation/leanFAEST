#!/bin/sh
set -eu
cd "$(dirname "$0")"
case "${1-}" in xmss|sphincs) ;; *) echo 'usage: sh run-case.sh xmss|sphincs' >&2; exit 2 ;; esac
if test -e "$1/started.json"; then
    echo 'Use a fresh experiment directory; this case already has measurements.' >&2
    exit 2
fi
test "$(git -C .deps/leanvm rev-parse HEAD)" = 05d8a464e96ee79132fdfc3ca9323ea6b427f76f
test -z "$(git -C .deps/leanvm status --porcelain)"
systemd-run --user --wait --pipe --unit="lean-controls-$1-20261215" \
    -p MemoryMax=32G -p MemorySwapMax=0 -p RuntimeMaxSec=900 \
    -p TimeoutStopSec=1 -p KillMode=control-group -p OOMPolicy=continue \
    -p TasksMax=2 --working-directory="$PWD" \
    --setenv=PATH=/usr/local/bin:/usr/bin:/bin \
    --setenv=RAYON_NUM_THREADS=1 --setenv=OMP_NUM_THREADS=1 \
    --setenv=OPENBLAS_NUM_THREADS=1 \
    /usr/bin/python3 measure.py "$1"
