use super::placeholders::placeholder_map;
use fiat_shamir_prover::merkle::hash_to_scalars;
use isa::Program;
use primitives::field::F128;
use std::{collections::BTreeMap, fs, sync::OnceLock};

pub fn unified_guest() -> &'static Program {
    static GUEST: OnceLock<Program> = OnceLock::new();
    GUEST.get_or_init(|| {
        let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("guest")
            .join(super::GUEST_NAME);
        let source = fs::read_to_string(path).expect("generated common guest exists");
        let mut guess = 19;
        for _ in 0..8 {
            let replacements: BTreeMap<_, _> = placeholder_map(guess);
            let ast = zkdsl_compiler::parse_with_replacements(&source, &replacements)
                .expect("common guest parses");
            let compiled = zkdsl_compiler::compile(&ast);
            let actual = compiled.prog.len().ilog2() as usize;
            if actual == guess {
                return Program::from(compiled);
            }
            guess = actual;
        }
        panic!("common guest bytecode-size fixed point did not converge");
    })
}

pub(super) fn fiat_shamir_iv_scalars() -> [F128; 2] {
    hash_to_scalars(&unified_guest().bytecode().fiat_shamir_iv())
}
