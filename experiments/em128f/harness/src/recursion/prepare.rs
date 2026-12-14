use super::{
    DOMAIN, PHASE, Result, STATE_WORDS, TILE_COUNT,
    cells::count,
    child::gen_verify,
    deferred::{DeferredBytecodeClaim, aggregate_deferred_claims, bytecode_sums},
    envelope::Envelope,
    guest::{fiat_shamir_iv_scalars, unified_guest},
    hints::Hints,
    tile_statement::{Header, digest, hash_cells, strings, words},
};
use lean_vm_core::{
    StableProver,
    cpu::{from_scalar, public_input_bytes, to_scalar},
};
use primitives::field::F128;
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, fs};

type Witness = Vec<(String, Vec<Vec<verifier::E>>)>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct LeafInput {
    index: usize,
    binding: [String; 2],
    expected_after: Vec<String>,
    witness: BTreeMap<String, Vec<Vec<String>>>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Package {
    header: Vec<String>,
    deferred: Vec<String>,
    witness: BTreeMap<String, Vec<Vec<String>>>,
}

pub(super) struct Prepared {
    pub header: Header,
    pub defer: DeferredBytecodeClaim,
    pub witness: Witness,
}

fn input_hints(streams: BTreeMap<String, Vec<Vec<String>>>) -> Result<Hints> {
    let mut hints = Hints::default();
    for (name, entries) in streams {
        for entry in entries {
            hints.push(&name, words(&entry)?);
        }
    }
    Ok(hints)
}

pub(super) fn leaf(path: &str) -> Result<Prepared> {
    let input: LeafInput = serde_json::from_slice(&fs::read(path)?)?;
    if input.index >= TILE_COUNT || input.expected_after.len() != STATE_WORDS {
        return Err("invalid BAVC tile index or state length".into());
    }
    let before = input
        .witness
        .get("state_in")
        .and_then(|v| v.first())
        .ok_or("missing input state")?;
    if before.len() != STATE_WORDS {
        return Err("invalid input state length".into());
    }
    let in_hash = hash_cells(words(before)?);
    let out_hash = hash_cells(words(&input.expected_after)?);
    let binding = words(&input.binding)?;
    let header = [
        binding[0],
        binding[1],
        F128::from(PHASE),
        count(TILE_COUNT),
        count(input.index),
        count(input.index + 1),
        in_hash[0],
        in_hash[1],
        out_hash[0],
        out_hash[1],
        F128::ZERO,
        F128::from(DOMAIN),
    ];
    let defer = DeferredBytecodeClaim::leaf();
    let mut hints = input_hints(input.witness)?;
    hints.push("node_mode", vec![F128::ZERO]);
    hints.push("tile_header", header.to_vec());
    hints.push("fiat_shamir_iv", fiat_shamir_iv_scalars().to_vec());
    hints.push("leaf_defer", vec![defer.bytecode_value]);
    Ok(Prepared {
        header,
        defer,
        witness: hints.witness(),
    })
}

pub(super) fn node(children: &[Envelope; 2]) -> Result<Prepared> {
    let carried_points: Vec<_> = children
        .iter()
        .map(|c| c.defer.bytecode_point.clone())
        .collect();
    let carried_sums = bytecode_sums::<StableProver>(&carried_points);
    let pis: Vec<_> = children
        .iter()
        .map(|c| digest(&c.header, &c.defer))
        .collect();
    let summaries = child_summaries(children, &pis)?;
    let fresh_points: Vec<Vec<F128>> = summaries
        .iter()
        .map(|s| s.bytecode_point.iter().copied().map(from_scalar).collect())
        .collect();
    let fresh_sums = bytecode_sums::<StableProver>(&fresh_points);
    let claims: Vec<_> = fresh_points
        .into_iter()
        .zip(&fresh_sums)
        .zip(children)
        .flat_map(|((point, sums), child)| {
            [
                DeferredBytecodeClaim::from_sums(point, sums),
                child.defer.clone(),
            ]
        })
        .collect();
    let sums = fresh_sums
        .into_iter()
        .zip(carried_sums)
        .flat_map(|(a, b)| [a, b])
        .collect();
    let (batch, defer) = aggregate_deferred_claims::<StableProver>(&pis, &claims, sums);
    let mut header = children[0].header;
    header[5] = children[1].header[5];
    header[8..10].copy_from_slice(&children[1].header[8..10]);
    let mut hints = node_hints(children, &summaries, &header)?;
    hints.extend(batch);
    Ok(Prepared {
        header,
        defer,
        witness: hints.witness(),
    })
}

fn child_summaries(children: &[Envelope; 2], pis: &[[F128; 2]]) -> Result<Vec<verifier::Summary>> {
    Ok(children
        .iter()
        .zip(pis)
        .map(|(child, pi)| {
            verifier::replay_unchecked(
                unified_guest().bytecode(),
                &public_input_bytes(pi),
                &child.proof,
            )
        })
        .collect::<std::result::Result<Vec<_>, _>>()?)
}

fn node_hints(
    children: &[Envelope; 2],
    summaries: &[verifier::Summary],
    header: &Header,
) -> Result<Hints> {
    let mut hints = Hints::default();
    hints.push("node_mode", vec![F128::ONE]);
    hints.push("tile_header", header.to_vec());
    hints.push("fiat_shamir_iv", fiat_shamir_iv_scalars().to_vec());
    for child in children {
        hints.push("child_header", child.header.to_vec());
    }
    let kbc = unified_guest().prog.len().ilog2() as usize;
    for (child, summary) in children.iter().zip(summaries) {
        hints.push("child_defer", child.defer.to_words());
        hints.extend(gen_verify(kbc, summary)?);
    }
    Ok(hints)
}

impl Prepared {
    pub fn pi(&self) -> [verifier::E; 2] {
        digest(&self.header, &self.defer).map(|value| to_scalar(&value))
    }

    pub fn save(&self, path: &str) -> Result<()> {
        let witness = self
            .witness
            .iter()
            .map(|(name, entries)| {
                (
                    name.clone(),
                    entries
                        .iter()
                        .map(|v| strings(v.iter().copied().map(from_scalar)))
                        .collect(),
                )
            })
            .collect();
        let package = Package {
            header: strings(self.header),
            deferred: strings(self.defer.to_words()),
            witness,
        };
        fs::write(path, serde_json::to_vec(&package)?)?;
        Ok(())
    }

    pub fn load(path: &str) -> Result<Self> {
        let package: Package = serde_json::from_slice(&fs::read(path)?)?;
        let header = words(&package.header)?
            .try_into()
            .map_err(|_| "invalid header size")?;
        let mut deferred = words(&package.deferred)?;
        if deferred.len() != super::deferred::bytecode_vars() + 1 {
            return Err("invalid deferred claim size".into());
        }
        let value = deferred.pop().ok_or("missing deferred value")?;
        let defer = DeferredBytecodeClaim {
            bytecode_point: deferred,
            bytecode_value: value,
        };
        Ok(Self {
            header,
            defer,
            witness: input_hints(package.witness)?.witness(),
        })
    }
}
