//! Execution-only full FAEST measurement; deliberately exposes no proving command.
use isa::{Program, Prover};
use serde_json::{Value, json};
use stable_lean_vm_core::{StableProver, cpu};
use stable_primitives::field::F128;
use std::{collections::BTreeMap, error::Error, fs, time::Instant};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Witness = Vec<(String, Vec<Vec<F128>>)>;

fn word(value: &Value) -> Result<F128> {
    let raw: u128 = value.as_str().ok_or("expected decimal string")?.parse()?;
    Ok(F128::new(raw as u64, (raw >> 64) as u64))
}

fn load(path: &str) -> Result<(Witness, [F128; 2])> {
    let value: Value = serde_json::from_slice(&fs::read(path)?)?;
    let object = value.as_object().ok_or("expected input object")?;
    if object.len() != 2 || !object.contains_key("public_input") || !object.contains_key("witness")
    {
        return Err("expected only public_input and witness".into());
    }
    let public = value["public_input"]
        .as_array()
        .ok_or("expected public array")?;
    if public.len() != 2 {
        return Err("expected two public cells".into());
    }
    let streams = value["witness"]
        .as_object()
        .ok_or("expected witness object")?;
    let mut witness = Vec::new();
    for (name, entries) in streams {
        let mut converted = Vec::new();
        for entry in entries.as_array().ok_or("expected witness entries")? {
            converted.push(
                entry
                    .as_array()
                    .ok_or("expected witness words")?
                    .iter()
                    .map(word)
                    .collect::<Result<Vec<_>>>()?,
            );
        }
        witness.push((name.clone(), converted));
    }
    Ok((witness, [word(&public[0])?, word(&public[1])?]))
}

fn setup(source: &str, input: &str) -> Result<(Program, Witness, [F128; 2])> {
    let started = Instant::now();
    let source = fs::read_to_string(source)?;
    let ast = zkdsl_compiler::parse_with_replacements(&source, &BTreeMap::new())?;
    let program = Program::from(zkdsl_compiler::compile(&ast));
    let compile_ns = started.elapsed().as_nanos();
    let started = Instant::now();
    let (witness, public) = load(input)?;
    let aes_sites: Vec<_> = program
        .prog
        .iter()
        .enumerate()
        .filter(|(_, op)| matches!(op, isa::Op::Aes128Enc { .. }))
        .map(|(pc, _)| json!({"pc": pc, "site": program.site_at(pc as u32)}))
        .collect();
    println!(
        "{}",
        json!({"kind": "setup", "compile_ns": compile_ns,
        "witness_load_ns": started.elapsed().as_nanos(), "threads": 1,
        "prover": "stable", "low_memory": false, "log_inv_rate": 1,
        "bytecode_len": program.bytecode().len(), "aes_sites": aes_sites})
    );
    Ok((program, witness, public))
}

fn execute(program: &Program, witness: &Witness, public: [F128; 2]) -> Result<bool> {
    let started = Instant::now();
    let execution = match cpu::execute(program, witness, public) {
        Ok(execution) => execution,
        Err(error) => {
            println!(
                "{}",
                json!({"kind": "execution", "accepted": false,
                "guest_returned": false, "execution_ns": started.elapsed().as_nanos(),
                "pc": error.pc, "site": error.site, "fault": format!("{:?}", error.fault)})
            );
            return Ok(false);
        }
    };
    let execution_ns = started.elapsed().as_nanos();
    if !execution.unconstrained_reads.is_empty() {
        return Err("guest read unwritten cells".into());
    }
    let rows = execution.rows();
    if rows[..7].iter().sum::<usize>() != execution.cycles {
        return Err("instruction rows disagree with cycles".into());
    }
    let public_matches = (0..2).all(|i| execution.mem.word(i) == public[i]);
    if !public_matches {
        return Err("public binding mismatch".into());
    }
    println!(
        "{}",
        json!({"kind": "execution", "accepted": true,
        "guest_returned": true, "cycles": execution.cycles, "rows": rows,
        "dynamic_aes128_enc": rows[6], "execution_ns": execution_ns,
        "memory_cells": execution.mem_used, "unconstrained_reads": 0,
        "public_cells_match": public_matches})
    );
    Ok(true)
}

fn run() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() == 2 && args[1] == "--help" {
        println!("usage: full_faest_exec GUEST.py INPUT.json accept|reject");
        return Ok(());
    }
    if args.len() != 4 || !["accept", "reject"].contains(&args[3].as_str()) {
        return Err("invalid arguments; use --help".into());
    }
    let (program, witness, public) = setup(&args[1], &args[2])?;
    StableProver::set_num_threads(1);
    StableProver::set_low_memory(false);
    StableProver::init();
    let accepted = execute(&program, &witness, public)?;
    if accepted != (args[3] == "accept") {
        return Err("unexpected guest result".into());
    }
    Ok(())
}

fn main() {
    if run().is_err() {
        eprintln!("Full FAEST execution check failed");
        std::process::exit(1);
    }
}
