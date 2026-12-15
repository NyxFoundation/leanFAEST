use super::*;
use aes::{
    Aes128,
    cipher::{BlockEncrypt, KeyInit},
};

const KEY: &str = "000102030405060708090a0b0c0d0e0f";
const BLOCK: &str = "00112233445566778899aabbccddeeff";
const CIPHERTEXT: &str = "69c4e0d86a7b0430d8cdb78070b4c55a";

fn reference(key: E, plaintext: E) -> E {
    let cipher = Aes128::new(&isa::aes128::bytes(key).into());
    let mut block = isa::aes128::bytes(plaintext).into();
    cipher.encrypt_block(&mut block);
    isa::aes128::word(block.into())
}

#[test]
fn should_execute_fips_vector_with_one_dedicated_opcode() {
    let pi = [word(KEY).unwrap(), word(BLOCK).unwrap()];
    let program = guest::compile("opcode", word(CIPHERTEXT).unwrap()).unwrap();
    assert_eq!(
        program
            .prog
            .iter()
            .filter(|op| matches!(op, isa::Op::Aes128Enc { .. }))
            .count(),
        1
    );
    execute(&program, pi).unwrap();
    for lane in 0..2 {
        let mut changed = pi;
        changed[lane].c0 ^= 1;
        assert!(execute(&program, changed).is_err());
    }
    let wrong = guest::compile("opcode", E::ZERO).unwrap();
    assert!(execute(&wrong, pi).is_err());
}

#[test]
fn should_match_current_paired_guest_on_differential_vectors() {
    let vectors = [
        (word(KEY).unwrap(), word(BLOCK).unwrap()),
        (E::ZERO, E::ZERO),
        (E::new(u64::MAX, u64::MAX), E::new(u64::MAX, u64::MAX)),
        (E::new(0, 1 << 63), E::new(1, 0)),
    ];
    for (key, block) in vectors {
        let expected = reference(key, block);
        for variant in ["opcode", "paired"] {
            execute(&guest::compile(variant, expected).unwrap(), [key, block]).unwrap();
        }
    }
}

#[test]
fn should_reject_auxiliary_tables_as_guest_opcodes() {
    use verifier::layout::*;
    for opcode in [OP_AES_ROUND, OP_AES_PACK] {
        let mut code = vec![0; 16];
        code[3] = 1 << opcode;
        assert!(verifier::Bytecode::new(&code).is_err());
    }
}

#[test]
fn should_reject_malformed_hex_and_wrong_instruction_arity() {
    for text in [
        "",
        "00",
        "zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz",
        "000102030405060708090a0b0c0d0e0f00",
    ] {
        assert!(word(text).is_err());
    }
    let ast = zkdsl_compiler::parse("def main():\n    x = aes128_enc(0)\n    return\n").unwrap();
    assert!(std::panic::catch_unwind(|| zkdsl_compiler::compile(&ast)).is_err());
}

#[test]
fn should_keep_padding_rows_valid_and_existing_parameter_limits() {
    for kind in 0..3 {
        let table = verifier::layout::aes128::spec(kind);
        assert!(
            table
                .constraints
                .iter()
                .all(|f| f.evaluate(&table.padding) == E::ZERO)
        );
    }
    assert_eq!(verifier::MAX_STACKED_CLAIMS, 512);
    assert_eq!(verifier::BATCH_GRINDING_BITS, 13);
}
