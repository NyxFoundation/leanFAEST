//! Local FAEST statements over unchanged pinned recursion-verifier machinery.
#![allow(dead_code, clippy::needless_range_loop, clippy::too_many_arguments)]

#[path = "../../../.deps/leanvm/crates/aggregation/src/cells.rs"]
mod cells;
#[path = "../../../.deps/leanvm/crates/aggregation/src/child.rs"]
mod child;
#[path = "../../../.deps/leanvm/crates/aggregation/src/claim_pool.rs"]
mod claim_pool;
#[path = "../../../.deps/leanvm/crates/aggregation/src/deferred.rs"]
mod deferred;
#[path = "../../../.deps/leanvm/crates/aggregation/src/error.rs"]
mod error;
#[path = "../../../.deps/leanvm/crates/aggregation/src/hints.rs"]
mod hints;
#[path = "../../../.deps/leanvm/crates/aggregation/src/placeholders.rs"]
mod placeholders;
#[path = "../../../.deps/leanvm/crates/aggregation/src/statement.rs"]
mod statement;

#[path = "../recursion/envelope.rs"]
mod envelope;
#[path = "../recursion/guest.rs"]
mod guest;
#[path = "../recursion/prepare.rs"]
mod prepare;
#[path = "../recursion/runner.rs"]
mod runner;
#[path = "../recursion/tile_statement.rs"]
mod tile_statement;

pub use claims::{AggregateClaims, LeanSphincsClaim, LeanXmssClaim};
pub type OutputClaims<'a> = claims::OutputClaims<'a>;
pub use verifier::{MAX_LOG_INV_RATE, MIN_LOG_INV_RATE};
pub const MAX_RECURSIONS: usize = 2;
pub use runner::run;
const DOMAIN: u128 = u128::from_le_bytes(*b"FAEST-BAVC-v2\0\0\0");
const PHASE: u128 = 2;
const TILE_COUNT: usize = 72;
const STATE_WORDS: usize = 9215;
const MAGIC: [u8; 8] = *b"FSTILE02";
const GUEST_NAME: &str = "bavc-boundary-recursive.py";
const SCOPE: &str = "partial_BAVC_seed_tree_and_leaf_commitments";
const PROGRAM_NAME: &str = "boundary-run";

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
