mod guest;

use isa::{Program, Prover};
use stable_lean_vm_core::{StableProver, cpu};
use stable_primitives::field::F128;
use std::{error::Error, fs, time::Instant};
use verifier::E;

type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn word(text: &str) -> Result<E> {
    if text.len() != 32 || !text.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("AES values must be exactly 32 hexadecimal characters".into());
    }
    let value = u128::from_str_radix(text, 16)?.swap_bytes();
    Ok(E::new(value as u64, (value >> 64) as u64))
}

fn shape(program: &Program) -> serde_json::Value {
    let tables = verifier::layout::tables();
    let columns: usize = tables.iter().map(|t| t.width()).sum();
    let committed: usize = (verifier::layout::NUM_GLOBAL_COLUMNS..verifier::layout::N_COLUMNS)
        .filter(|&c| !verifier::layout::keccak_column(c).is_some_and(|k| k.is_virtual()))
        .count();
    serde_json::json!({"table_widths": tables.iter().map(|t| t.width()).collect::<Vec<_>>(),
        "table_constraints": tables.iter().map(|t| t.n_constraints()).collect::<Vec<_>>(),
        "total_table_columns": columns, "non_virtual_table_claims": committed,
        "max_stacked_claims": verifier::MAX_STACKED_CLAIMS,
        "batch_grinding_bits": verifier::BATCH_GRINDING_BITS,
        "bytecode_instructions": program.prog.len(),
        "dedicated_opcodes": program.prog.iter().filter(|op| matches!(op, isa::Op::Aes128Enc { .. })).count()})
}

fn execute(program: &Program, pi: [E; 2]) -> Result<()> {
    let start = Instant::now();
    let exec = cpu::execute(program, &[], pi.map(|e| F128::new(e.c0, e.c1)))?;
    if !exec.unconstrained_reads.is_empty() {
        return Err("execution read unwritten cells".into());
    }
    let layout = cpu::layout_of(
        program.prog.len().ilog2() as usize,
        exec.mem.len().ilog2() as usize,
        exec.rows(),
    );
    println!(
        "{}",
        serde_json::json!({"kind":"execution", "steps":exec.cycles,
        "rows":exec.rows(), "execution_ns":start.elapsed().as_nanos(),
        "memory_cells":exec.mem_used, "log_committed":layout.shape.mu,
        "unconstrained_reads":0})
    );
    Ok(())
}

fn check(program: &Program, pi: [E; 2], proof: &[u8]) -> Result<(u128, usize)> {
    let start = Instant::now();
    let summary = verifier::verify_execution(
        program.bytecode(),
        &verifier::Digest::from_halves(pi[0], pi[1]).0,
        proof,
    )?;
    Ok((start.elapsed().as_nanos(), summary.stacked_claims))
}

fn prove(program: &Program, pi: [E; 2], path: &str) -> Result<()> {
    let start = Instant::now();
    let (proof, stats) = StableProver::prove(program, &[], pi, 1)?;
    let proving_ns = start.elapsed().as_nanos();
    let (verification_ns, stacked_claims) = check(program, pi, &proof)?;
    fs::write(path, &proof)?;
    println!(
        "{}",
        serde_json::json!({"kind":"proof", "verification":"accepted",
        "steps":stats.cycles, "rows":stats.table_heights, "proof_bytes":proof.len(),
        "proving_ns":proving_ns, "verification_ns":verification_ns, "stacked_claims":stacked_claims,
        "proving_includes_execution":true, "total_committed":stats.total_committed})
    );
    Ok(())
}

fn run() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.get(1).is_some_and(|a| a == "--help") {
        println!(
            "usage: aes128-instruction-experiment shape|exec|prove|check opcode|paired KEY_HEX BLOCK_HEX CIPHERTEXT_HEX [PROOF_PATH]"
        );
        return Ok(());
    }
    if !(6..=7).contains(&args.len()) {
        return Err("invalid arguments; use --help".into());
    }
    let pi = [word(&args[3])?, word(&args[4])?];
    let start = Instant::now();
    let program = guest::compile(&args[2], word(&args[5])?)?;
    println!(
        "{}",
        serde_json::json!({"kind":"setup", "compile_ns":start.elapsed().as_nanos(),
        "shape":shape(&program), "prover":"stable", "threads":1, "log_inv_rate":1})
    );
    let path = || args.get(6).map(String::as_str).ok_or("missing proof path");
    if args[1] == "check" {
        let proof = fs::read(path()?)?;
        let (verification_ns, stacked_claims) = check(&program, pi, &proof)?;
        println!(
            "{}",
            serde_json::json!({"kind":"standalone_check", "verification":"accepted", "verification_ns":verification_ns, "stacked_claims":stacked_claims})
        );
        return Ok(());
    }
    StableProver::set_num_threads(1);
    StableProver::init();
    match args[1].as_str() {
        "shape" => Ok(()),
        "exec" => execute(&program, pi),
        "prove" => {
            execute(&program, pi)?;
            prove(&program, pi, path()?)
        }
        _ => Err("unknown operation".into()),
    }
}

fn main() {
    if run().is_err() {
        eprintln!("AES experiment failed; invalid input, execution or proof");
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests;
