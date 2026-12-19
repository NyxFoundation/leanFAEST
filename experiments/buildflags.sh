# Source this file; do not execute it.  Usage:  . ../buildflags.sh [generic|native]
#
# Makes the Rust code-generation flags of every experiment build explicit.  Cargo
# reads .cargo/config.toml only from the working directory upwards, never from a path
# dependency: the target-cpu=native line in the pinned leanVM checkout
# (.deps/leanvm/.cargo/config.toml) therefore never applied to builds under
# experiments/.  Those builds were generic x86-64 (SSE2) builds.  RUSTFLAGS in the
# environment overrides every config file, so nothing ambient can change the profile.
#
#   generic  -C target-cpu=x86-64   portable baseline; the profile of all historical
#                                   numbers published before 2026-12-19.  Default.
#   native   -C target-cpu=native   what leanVM's own config intends; fast, but the
#                                   binary only runs on CPUs like the build host.
#
# Each profile has its own target directory so one checkout can hold both builds.
LEANFAEST_BUILD="${1:-${LEANFAEST_BUILD:-generic}}"
case "$LEANFAEST_BUILD" in
    generic) RUSTFLAGS="-C target-cpu=x86-64"; _lf_target=target ;;
    native) RUSTFLAGS="-C target-cpu=native"; _lf_target=target-native ;;
    *) echo "unknown build profile: $LEANFAEST_BUILD (use generic or native)" >&2; return 2 ;;
esac
unset CARGO_ENCODED_RUSTFLAGS CARGO_BUILD_RUSTFLAGS RUSTC_WRAPPER
CARGO_TARGET_DIR="$(pwd)/$_lf_target"
export LEANFAEST_BUILD RUSTFLAGS CARGO_TARGET_DIR
unset _lf_target
