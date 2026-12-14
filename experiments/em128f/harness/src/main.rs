use isa::Prover;
use serde::Deserialize;
use stable_lean_vm_core::StableProver;
use stable_primitives::field::F128;
use std::{collections::BTreeMap, error::Error, fs, time::Instant};
use verifier::E;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Witness = Vec<(String, Vec<Vec<E>>)>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    public_input: [String; 2],
    witness: BTreeMap<String, Vec<Vec<String>>>,
}

fn word(text: &str) -> Result<E> {
    let value: u128 = text.parse()?;
    Ok(E::new(value as u64, (value >> 64) as u64))
}

fn load(path: &str) -> Result<(Witness, [E; 2])> {
    let input: Input = serde_json::from_slice(&fs::read(path)?)?;
    let mut witness = Vec::new();
    for (name, entries) in input.witness {
        let entries = entries
            .iter()
            .map(|entry| {
                entry
                    .iter()
                    .map(|value| word(value))
                    .collect::<Result<Vec<_>>>()
            })
            .collect::<Result<Vec<_>>>()?;
        witness.push((name, entries));
    }
    Ok((
        witness,
        [word(&input.public_input[0])?, word(&input.public_input[1])?],
    ))
}

fn prove(program: &isa::Program, witness: &Witness, pi: [E; 2], output: &str) -> Result<()> {
    let started = Instant::now();
    let (proof, stats) = StableProver::prove(program, witness, pi, 1)?;
    let proving_ns = started.elapsed().as_nanos();
    let started = Instant::now();
    verifier::verify_execution(
        program.bytecode(),
        &verifier::Digest::from_halves(pi[0], pi[1]).0,
        &proof,
    )?;
    let checking_ns = started.elapsed().as_nanos();
    fs::write(output, &proof)?;
    println!(
        "{}",
        serde_json::json!({"kind": "proof", "verification": "accepted",
        "proving_includes_internal_execution": true, "proving_ns": proving_ns,
        "final_proof_check_ns": checking_ns, "proof_bytes": proof.len(),
        "cycles": stats.cycles, "total_committed": stats.total_committed,
        "memory_used": stats.memory_used, "rows": stats.table_heights})
    );
    Ok(())
}

fn execute(program: &isa::Program, witness: &Witness, pi: [E; 2]) -> Result<()> {
    let started = Instant::now();
    let core: Vec<_> = witness
        .iter()
        .map(|(name, entries)| {
            (
                name.clone(),
                entries
                    .iter()
                    .map(|entry| entry.iter().map(|v| F128::new(v.c0, v.c1)).collect())
                    .collect(),
            )
        })
        .collect();
    let pi = pi.map(|v| F128::new(v.c0, v.c1));
    let conversion_ns = started.elapsed().as_nanos();
    let started = Instant::now();
    let execution = stable_lean_vm_core::cpu::execute(program, &core, pi)
        .map_err(|error| format!("guest execution rejected: {error:?}"))?;
    let execution_ns = started.elapsed().as_nanos();
    if !execution.unconstrained_reads.is_empty() {
        return Err("guest read unwritten cells".into());
    }
    let layout = stable_lean_vm_core::cpu::layout_of(
        program.prog.len().ilog2() as usize,
        execution.mem.len().ilog2() as usize,
        execution.rows(),
    );
    println!(
        "{}",
        serde_json::json!({"kind": "execution", "accepted": true,
        "cycles": execution.cycles, "memory_used": execution.mem_used,
        "rows": execution.rows(), "unconstrained_reads": 0,
        "committed_words": layout.shape.committed_len(),
        "committed_stack_bytes": layout.shape.committed_len() * 8,
        "log_committed": layout.shape.mu,
        "witness_conversion_ns": conversion_ns, "execution_ns": execution_ns})
    );
    Ok(())
}

fn run() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() < 4 || args.len() > 5 || !["exec", "prove", "check"].contains(&args[1].as_str()) {
        return Err("usage: faest-run exec|prove|check guest.py input.json [proof.bin]".into());
    }
    let started = Instant::now();
    let source = fs::read_to_string(&args[2])?;
    let ast = zkdsl_compiler::parse_with_replacements(&source, &BTreeMap::new())?;
    let program = isa::Program::from(zkdsl_compiler::compile(&ast));
    let compile_ns = started.elapsed().as_nanos();
    let started = Instant::now();
    let (witness, pi) = load(&args[3])?;
    println!(
        "{}",
        serde_json::json!({"kind": "setup", "compile_ns": compile_ns,
        "witness_load_ns": started.elapsed().as_nanos(), "bytecode_len": program.bytecode().len(),
        "prover": "stable", "threads": 1, "log_inv_rate": 1})
    );
    if args[1] == "check" {
        let proof = fs::read(args.get(4).ok_or("missing proof path")?)?;
        let started = Instant::now();
        verifier::verify_execution(
            program.bytecode(),
            &verifier::Digest::from_halves(pi[0], pi[1]).0,
            &proof,
        )?;
        println!(
            "{}",
            serde_json::json!({"kind":"standalone_check", "verification":"accepted",
            "checking_ns":started.elapsed().as_nanos(), "proof_bytes":proof.len()})
        );
        return Ok(());
    }
    StableProver::set_num_threads(1);
    StableProver::set_low_memory(false);
    StableProver::init();
    execute(&program, &witness, pi)?;
    if args[1] == "prove" {
        prove(
            &program,
            &witness,
            pi,
            args.get(4).ok_or("missing proof path")?,
        )?;
    }
    Ok(())
}

fn main() {
    if std::env::var_os("FAEST_TRACE").is_some() {
        tracing_subscriber::fmt()
            .with_writer(std::io::stderr)
            .with_ansi(false)
            .with_timer(tracing_subscriber::fmt::time::Uptime::default())
            .with_span_events(
                tracing_subscriber::fmt::format::FmtSpan::NEW
                    | tracing_subscriber::fmt::format::FmtSpan::CLOSE,
            )
            .init();
    }
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(1);
    }
}
