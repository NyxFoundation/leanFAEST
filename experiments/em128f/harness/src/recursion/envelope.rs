use super::{
    DOMAIN, MAGIC, PHASE, Result, SCOPE, TILE_COUNT,
    cells::count,
    deferred::{DeferredBytecodeClaim, bytecode_vars},
    guest::unified_guest,
    tile_statement::{Header, digest},
};
use lean_vm_core::cpu::public_input_bytes;
use primitives::field::F128;
use std::{fs, time::Instant};

pub(super) struct Envelope {
    pub header: Header,
    pub defer: DeferredBytecodeClaim,
    pub proof: Vec<u8>,
}

impl Envelope {
    pub fn read(path: &str) -> Result<Self> {
        if fs::metadata(path)?.len() > 64 * 1024 * 1024 {
            return Err("tile proof exceeds the experiment input bound".into());
        }
        let data = fs::read(path)?;
        let word_count = 12 + bytecode_vars() + 1;
        let end = 8 + 16 * word_count;
        if data.len() <= end || data[..8] != MAGIC {
            return Err("invalid tile proof envelope".into());
        }
        let values: Vec<F128> = data[8..end]
            .as_chunks::<16>()
            .0
            .iter()
            .map(|b| F128::from(u128::from_le_bytes(*b)))
            .collect();
        Ok(Self {
            header: values[..12].try_into()?,
            defer: DeferredBytecodeClaim {
                bytecode_point: values[12..word_count - 1].to_vec(),
                bytecode_value: values[word_count - 1],
            },
            proof: data[end..].to_vec(),
        })
    }

    pub fn bytes(&self) -> Vec<u8> {
        let words = self.header.into_iter().chain(self.defer.to_words());
        MAGIC
            .iter()
            .copied()
            .chain(words.flat_map(|v| u128::from(v).to_le_bytes()))
            .chain(self.proof.iter().copied())
            .collect()
    }

    pub fn verify(
        &self,
        binding: [F128; 2],
        start: usize,
        end: usize,
    ) -> Result<serde_json::Value> {
        if start >= end
            || end > TILE_COUNT
            || self.header[..2] != binding
            || self.header[2] != F128::from(PHASE)
            || self.header[3] != count(TILE_COUNT)
            || self.header[4] != count(start)
            || self.header[5] != count(end)
            || self.header[10] != F128::ZERO
            || self.header[11] != F128::from(DOMAIN)
        {
            return Err(
                "partial BAVC proof does not match the expected statement and interval".into(),
            );
        }
        let started = Instant::now();
        let public_input = public_input_bytes(&digest(&self.header, &self.defer));
        verifier::verify_execution(unified_guest().bytecode(), &public_input, &self.proof)?;
        let vm_ns = started.elapsed().as_nanos();
        let started = Instant::now();
        if DeferredBytecodeClaim::recompute(self.defer.bytecode_point.clone()) != self.defer {
            return Err("deferred bytecode evaluation rejected".into());
        }
        Ok(serde_json::json!({"kind":"verification", "scope":SCOPE,
            "verification":"accepted", "vm_check_ns":vm_ns,
            "deferred_bytecode_check_ns":started.elapsed().as_nanos(),
                "deferred_bytecode_evaluation":true,"full_signature":false,
                "public_input_hex":super::tile_statement::hex(&public_input),
                "deferred_point_nonzero_coordinates":self.defer.bytecode_point.iter().filter(|&&x| x != F128::ZERO).count(),
            "start_tile":start,"end_tile":end,"final_envelope_bytes":self.bytes().len()}))
    }
}
