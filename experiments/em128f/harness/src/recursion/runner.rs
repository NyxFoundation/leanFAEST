use super::{
    Result, SCOPE, TILE_COUNT,
    cells::count,
    envelope::Envelope,
    guest::unified_guest,
    prepare::{self, Prepared},
    tile_statement::{binding, hex},
};
use isa::Prover;
use lean_vm_core::{
    StableProver,
    cpu::{execute as execute_core, from_scalar, layout_of},
};
use std::{fs, time::Instant};

fn execute(prepared: &Prepared) -> Result<()> {
    let core: Vec<_> = prepared
        .witness
        .iter()
        .map(|(name, entries)| {
            (
                name.clone(),
                entries
                    .iter()
                    .map(|v| v.iter().copied().map(from_scalar).collect())
                    .collect(),
            )
        })
        .collect();
    let started = Instant::now();
    let run = execute_core(unified_guest(), &core, prepared.pi().map(from_scalar))
        .map_err(|e| format!("guest execution rejected: {e:?}"))?;
    let elapsed = started.elapsed().as_nanos();
    if !run.unconstrained_reads.is_empty() {
        return Err("guest read unwritten cells".into());
    }
    let layout = layout_of(
        unified_guest().prog.len().ilog2() as usize,
        run.mem.len().ilog2() as usize,
        run.rows(),
    );
    println!(
        "{}",
        serde_json::json!({"kind":"execution","scope":SCOPE,
        "accepted":true,"cycles":run.cycles,"execution_ns":elapsed,"rows":run.rows(),
        "memory_used":run.mem_used,"log_committed":layout.shape.mu,
        "committed_stack_bytes":layout.shape.committed_len()*8,"unconstrained_reads":0})
    );
    Ok(())
}

fn prove(prepared: Prepared, prefix: &str) -> Result<()> {
    let started = Instant::now();
    let (proof, stats) = StableProver::prove(unified_guest(), &prepared.witness, prepared.pi(), 1)?;
    let proving_ns = started.elapsed().as_nanos();
    let envelope = Envelope {
        header: prepared.header,
        defer: prepared.defer,
        proof,
    };
    let start = (0..TILE_COUNT)
        .find(|&i| count(i) == envelope.header[4])
        .ok_or("invalid start")?;
    let end = (1..=TILE_COUNT)
        .find(|&i| count(i) == envelope.header[5])
        .ok_or("invalid end")?;
    let checked = envelope.verify([envelope.header[0], envelope.header[1]], start, end)?;
    fs::write(format!("{prefix}.proof"), envelope.bytes())?;
    fs::write(format!("{prefix}.vmproof"), &envelope.proof)?;
    println!(
        "{}",
        serde_json::json!({"kind":"proof","scope":SCOPE,
        "full_signature":false,"proving_ns":proving_ns,"cycles":stats.cycles,
        "vm_proof_bytes":envelope.proof.len(),"final_envelope_bytes":envelope.bytes().len(),
        "proving_includes_internal_execution":true,"final_check":checked})
    );
    Ok(())
}

fn prepare_and_run(args: &[String]) -> Result<()> {
    let started = Instant::now();
    let (prepared, prefix) = match args[1].as_str() {
        "leaf-exec" | "leaf-prove" if args.len() == 4 => (prepare::leaf(&args[2])?, &args[3]),
        "node-exec" | "node-prove" if args.len() == 5 => {
            let children = [Envelope::read(&args[2])?, Envelope::read(&args[3])?];
            (prepare::node(&children)?, &args[4])
        }
        "witness-exec" if args.len() == 3 => {
            let prepared = Prepared::load(&args[2])?;
            return execute(&prepared);
        }
        _ => return Err("expected leaf-exec|leaf-prove INPUT PREFIX, node-exec|node-prove LEFT RIGHT PREFIX, or witness-exec PACKAGE".into()),
    };
    prepared.save(&format!("{prefix}.witness.json"))?;
    println!(
        "{}",
        serde_json::json!({"kind":"preparation","preparation_ns":started.elapsed().as_nanos()})
    );
    execute(&prepared)?;
    if args[1].ends_with("-prove") {
        prove(prepared, prefix)?;
    }
    Ok(())
}

pub fn run() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() < 3 {
        return Err(format!(
            "usage: {} leaf-exec|leaf-prove|node-exec|node-prove|witness-exec|check ...",
            super::PROGRAM_NAME
        )
        .into());
    }
    StableProver::set_num_threads(1);
    StableProver::set_low_memory(false);
    StableProver::init();
    let started = Instant::now();
    let program = unified_guest();
    println!(
        "{}",
        serde_json::json!({"kind":"setup","compile_ns":started.elapsed().as_nanos(),
        "prover":"stable","threads":1,"log_inv_rate":1,"bytecode_words":program.bytecode().len(),
        "bytecode_fiat_shamir_iv_hex":hex(&program.bytecode().fiat_shamir_iv())})
    );
    if args[1] == "check" {
        if args.len() != 6 {
            return Err(format!(
                "usage: {} check PROOF EXPECTED_BINDING_HEX START END",
                super::PROGRAM_NAME
            )
            .into());
        }
        let proof = Envelope::read(&args[2])?;
        println!(
            "{}",
            proof.verify(binding(&args[3])?, args[4].parse()?, args[5].parse()?)?
        );
        return Ok(());
    }
    prepare_and_run(&args)
}
