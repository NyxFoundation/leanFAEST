//! Local full-statement measurement using the unchanged pinned VM.
mod shape;

use isa::{Program, Prover};
use serde_json::{Value, json};
use stable_lean_vm_core::{StableProver, cpu};
use stable_primitives::field::F128;
use std::{collections::BTreeMap, error::Error, fs, io::Write, time::Instant};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Witness = Vec<(String, Vec<Vec<F128>>)>;
const BINDING: &str = "fb0e121a0ca310ff3254935ec514098df1dc10d6e830dcfbad700549e878f825";
const REBOUND: &str = "8c4214175ee4edb34a74fa6c088bfa4151740ac666223def1177b51b3f95efc3";

fn emit(value: Value) {
    println!("{value}");
    std::io::stdout()
        .flush()
        .expect("measurement output failed");
}

fn word(value: &Value) -> Result<F128> {
    let raw: u128 = value.as_str().ok_or("expected decimal string")?.parse()?;
    Ok(F128::new(raw as u64, (raw >> 64) as u64))
}

fn load(path: &str) -> Result<(Witness, [F128; 2])> {
    let value: Value = serde_json::from_slice(&fs::read(path)?)?;
    let object = value.as_object().ok_or("expected input object")?;
    if object.len() != 2 || !object.contains_key("public_input") || !object.contains_key("witness")
    {
        return Err("unexpected input fields".into());
    }
    let public = value["public_input"]
        .as_array()
        .ok_or("expected public array")?;
    if public.len() != 2 {
        return Err("expected two public cells".into());
    }
    let mut witness = Vec::new();
    for (name, entries) in value["witness"]
        .as_object()
        .ok_or("expected witness object")?
    {
        let entries = entries
            .as_array()
            .ok_or("expected witness entries")?
            .iter()
            .map(|entry| {
                entry
                    .as_array()
                    .ok_or("expected witness words")?
                    .iter()
                    .map(word)
                    .collect::<Result<Vec<_>>>()
            })
            .collect::<Result<Vec<_>>>()?;
        witness.push((name.clone(), entries));
    }
    Ok((witness, [word(&public[0])?, word(&public[1])?]))
}

fn setup(source: &str, input: &str, expected: &str) -> Result<(Program, Witness, [F128; 2])> {
    let started = Instant::now();
    let source = fs::read_to_string(source)?;
    let ast = zkdsl_compiler::parse_with_replacements(&source, &BTreeMap::new())?;
    let program = Program::from(zkdsl_compiler::compile(&ast));
    let compile_ns = started.elapsed().as_nanos();
    let started = Instant::now();
    let (witness, public) = load(input)?;
    let binding: String = cpu::public_input_bytes(&public)
        .iter()
        .map(|v| format!("{v:02x}"))
        .collect();
    if binding != expected {
        return Err("unexpected public binding".into());
    }
    let streams: Vec<_> = witness
        .iter()
        .map(|(name, entries)| {
            json!({
                "name": name, "entries": entries.len(),
                "field_words": entries.iter().map(Vec::len).sum::<usize>()
            })
        })
        .collect();
    emit(json!({"kind": "setup", "compile_ns": compile_ns,
        "witness_load_ns": started.elapsed().as_nanos(), "threads": 1,
        "prover": "stable", "low_memory": false, "log_inv_rate": 1,
        "public_binding": binding, "bytecode_len": program.bytecode().len(),
        "witness_streams": streams}));
    Ok((program, witness, public))
}

fn inspect(program: &Program, witness: &Witness, public: [F128; 2], reject: bool) -> Result<()> {
    let started = Instant::now();
    let execution = match cpu::execute(program, witness, public) {
        Ok(execution) => execution,
        Err(error) if reject => {
            emit(json!({"kind": "negative_execution", "accepted": false,
                "execution_ns": started.elapsed().as_nanos(), "pc": error.pc,
                "site": error.site, "fault": format!("{:?}", error.fault)}));
            return Ok(());
        }
        Err(_) => return Err("guest rejected".into()),
    };
    if reject
        || !execution.unconstrained_reads.is_empty()
        || !(0..2).all(|i| execution.mem.word(i) == public[i])
    {
        return Err("unexpected execution result".into());
    }
    let execution_ns = started.elapsed().as_nanos();
    emit(shape::describe(program, &execution, execution_ns));
    Ok(())
}

fn prove(program: &Program, witness: &Witness, public: [F128; 2], output: &str) -> Result<()> {
    if std::path::Path::new(output).exists() {
        return Err("refusing to overwrite proof".into());
    }
    let started = Instant::now();
    let (proof, stats) = cpu::prove(program, witness, public, 1)?;
    let proving_ns = started.elapsed().as_nanos();
    fs::write(output, &proof)?;
    emit(
        json!({"kind": "proof", "proving_ns": proving_ns, "proof_bytes": proof.len(),
        "cycles": stats.cycles, "rows": stats.table_heights,
        "total_committed": stats.total_committed, "verification": "pending_separate_process"}),
    );
    Ok(())
}

fn check(program: &Program, public: [F128; 2], path: &str, reject: bool) -> Result<()> {
    let proof = fs::read(path)?;
    let started = Instant::now();
    let accepted = cpu::verify(program, &public, &proof).is_ok();
    emit(json!({"kind": "standalone_check", "accepted": accepted,
        "verification_ns": started.elapsed().as_nanos(), "proof_bytes": proof.len()}));
    if accepted == reject {
        return Err("unexpected proof verification result".into());
    }
    Ok(())
}

fn run() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() == 2 && args[1] == "--help" {
        println!(
            "usage: full-faest-proof-measurement inspect|prove|check|reject-exec|reject-proof GUEST.py INPUT.json [PROOF.bin]"
        );
        return Ok(());
    }
    if !(4..=5).contains(&args.len()) {
        return Err("invalid arguments".into());
    }
    let mode = args[1].as_str();
    if !["inspect", "prove", "check", "reject-exec", "reject-proof"].contains(&mode) {
        return Err("unknown measurement mode".into());
    }
    let expected = if mode.starts_with("reject-") {
        REBOUND
    } else {
        BINDING
    };
    let (program, witness, public) = setup(&args[2], &args[3], expected)?;
    if ["check", "reject-proof"].contains(&mode) {
        return check(
            &program,
            public,
            args.get(4).ok_or("missing proof")?,
            mode == "reject-proof",
        );
    }
    StableProver::set_num_threads(1);
    StableProver::set_low_memory(false);
    StableProver::init();
    match mode {
        "inspect" | "reject-exec" => inspect(&program, &witness, public, mode == "reject-exec"),
        "prove" => prove(
            &program,
            &witness,
            public,
            args.get(4).ok_or("missing proof")?,
        ),
        _ => unreachable!(),
    }
}

fn main() {
    tracing_subscriber::fmt()
        .with_writer(std::io::stderr)
        .with_ansi(false)
        .with_timer(tracing_subscriber::fmt::time::Uptime::default())
        .with_span_events(
            tracing_subscriber::fmt::format::FmtSpan::NEW
                | tracing_subscriber::fmt::format::FmtSpan::CLOSE,
        )
        .init();
    if run().is_err() {
        eprintln!("Full FAEST measurement failed");
        std::process::exit(1);
    }
}
