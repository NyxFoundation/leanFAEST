use super::{
    Result, cells::cell_bytes, deferred::DeferredBytecodeClaim, guest::fiat_shamir_iv_scalars,
};
use fiat_shamir_prover::merkle::hash_to_scalars;
use primitives::field::F128;

pub(super) type Header = [F128; 12];

pub(super) fn hash_cells(values: impl IntoIterator<Item = F128>) -> [F128; 2] {
    hash_to_scalars(&keccak256::hash(&cell_bytes(values)))
}

pub(super) fn digest(header: &Header, defer: &DeferredBytecodeClaim) -> [F128; 2] {
    let cells = fiat_shamir_iv_scalars()
        .into_iter()
        .chain(hash_cells(*header))
        .chain([F128::ZERO; 4])
        .chain(defer.to_words());
    hash_cells(cells)
}

pub(super) fn words(values: &[String]) -> Result<Vec<F128>> {
    values
        .iter()
        .map(|v| Ok(F128::from(v.parse::<u128>()?)))
        .collect()
}

pub(super) fn strings(values: impl IntoIterator<Item = F128>) -> Vec<String> {
    values
        .into_iter()
        .map(|v| u128::from(v).to_string())
        .collect()
}

pub(super) fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

pub(super) fn binding(text: &str) -> Result<[F128; 2]> {
    if text.len() != 64 || !text.is_ascii() {
        return Err("binding must be 32 hexadecimal bytes".into());
    }
    let bytes: Vec<u8> = (0..32)
        .map(|i| u8::from_str_radix(&text[2 * i..2 * i + 2], 16))
        .collect::<std::result::Result<_, _>>()?;
    Ok(hash_to_scalars(
        &bytes.try_into().map_err(|_| "binding size")?,
    ))
}
