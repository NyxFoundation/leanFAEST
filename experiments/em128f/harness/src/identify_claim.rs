use std::{collections::BTreeMap, error::Error, fs};

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 3 {
        return Err("usage: identify-claim guest.py input.json".into());
    }
    let source = fs::read_to_string(&args[1])?;
    let ast = zkdsl_compiler::parse_with_replacements(&source, &BTreeMap::new())?;
    let program = isa::Program::from(zkdsl_compiler::compile(&ast));
    let input: serde_json::Value = serde_json::from_slice(&fs::read(&args[2])?)?;
    let halves = input["public_input"]
        .as_array()
        .ok_or("missing public input")?;
    if halves.len() != 2 {
        return Err("public input must have two halves".into());
    }
    let mut public_input = Vec::new();
    for half in halves {
        let value: u128 = half
            .as_str()
            .ok_or("public input half must be a string")?
            .parse()?;
        public_input.extend(value.to_le_bytes());
    }
    println!(
        "{}",
        serde_json::json!({"bytecode_words": program.bytecode().len(),
            "bytecode_fiat_shamir_iv_hex": hex(&program.bytecode().fiat_shamir_iv()),
            "public_input_hex": hex(&public_input),
            "identifier_source": "pinned verifier Bytecode::fiat_shamir_iv; input halves in little-endian"})
    );
    Ok(())
}
