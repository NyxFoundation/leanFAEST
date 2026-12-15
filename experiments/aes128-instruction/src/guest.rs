use isa::Program;
use std::collections::BTreeMap;
use verifier::E;

pub fn compile(variant: &str, expected: E) -> Result<Program, String> {
    let expected = zkdsl_compiler::f128_literal(expected);
    let source = match variant {
        "opcode" => format!(
            "def main():\n    p = GEN ** 0\n    result = aes128_enc(p[1], p[GEN])\n    assert result == {expected}\n    return\n"
        ),
        "paired" => paired(&expected),
        _ => return Err("variant must be opcode or paired".into()),
    };
    let ast = zkdsl_compiler::parse_with_replacements(&source, &BTreeMap::new())?;
    Ok(zkdsl_compiler::compile(&ast).into())
}

fn paired(expected: &str) -> String {
    let source = include_str!(concat!(env!("OUT_DIR"), "/paired.py"))
        .replace("EXPECTED_CIPHERTEXT", expected);
    format!("{source}\n{UNPACK}")
}

const UNPACK: &str = "
@inline
def unpack(value):
    bits = StackBuf(128)
    hint_decompose_bits(bits, value, 128)
    words = StackBuf(4)
    for j in unroll(0, 128):
        bits[j] = bits[j] * bits[j]
    for word in unroll(0, 4):
        acc = 0
        for bit in unroll(0, 32):
            acc += bits[32 * word + bit] * const(2 ** bit)
        words[word] = acc
    rebuilt = words[0] + words[1] * 4294967296 + words[2] * 18446744073709551616 + words[3] * 79228162514264337593543950336
    assert rebuilt == value
    return words
";
