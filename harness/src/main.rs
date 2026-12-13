//! Harness proving and executing leanVM guests for the FAEST spike.
//!
//! Modes:
//! - `exec <guest.py>`: compile, execute (no proof), print cycle stats.
//! - `prove <guest.py> [--prover stable|experimental] [--log-inv-rate N] [--repeat N] [--threads N]`
//!   compile, execute, prove and verify, print the benchmark row.

use std::path::PathBuf;
use std::time::Instant;

use experimental_dispatch::ExperimentalProver;
use stable_lean_vm_core::StableProver;
use verifier::E;
use stable_primitives::field::F128;

#[global_allocator]
static ALLOCATOR: allocator::Jemalloc = allocator::Jemalloc;

fn run<P: isa::Prover>(name: &'static str, args: &Args, program: &isa::Program, witness: &[(String, Vec<Vec<VerifierE>>)], pi: [VerifierE; 2]) {
    P::set_num_threads(args.threads);
    P::set_low_memory(args.low_memory);
    P::init();
    let pi_bytes = verifier::Digest::from_halves(pi[0], pi[1]).0;
    let (proof, stats) =
        P::prove(program, witness, pi, args.log_inv_rate).expect("the program proves");
    verifier::verify_execution(program.bytecode(), &pi_bytes, &proof)
        .expect("the proof verifies");
    let prove_time = args.watch_elapsed_or_reset().as_secs_f64();
    println!(
        "{}  cycles {}  prove {:.3} s  proof {:.1} KiB",
        name,
        stats.cycles,
        prove_time,
        proof.len() as f64 / 1024.0
    );
    println!(
        "    committed {} cells   memory-used {} cells   witness-bytes-at-32 {}",
        stats.total_committed,
        stats.memory_used,
        stats.total_committed * 32
    );
    println!(
        "    details {}",
        details(&stats, program.bytecode().len())
    );
}

/// Per-table rows and shares, memory, bytecode and committed-witness size.
type VerifierE = verifier::E;

/// verifier's E and stable_primitives' F128 are byte-identical field values from different crate paths.
fn to_verifier(v: F128) -> VerifierE {
    verifier::E::new(v.c0, v.c1)
}

fn to_core(v: VerifierE) -> F128 {
    F128::new(v.c0, v.c1)
}

fn details(stats: &isa::Stats, code_len: usize) -> String {
    let mut parts: Vec<String> = Vec::new();
    for (name, count) in isa::Stats::TABLES.iter().zip(&stats.table_heights) {
        if *count > 0 {
            parts.push(format!("{name} {} ({:.1}%)", count, 100.0 * *count as f64 / stats.cycles as f64));
        }
    }
    parts.push(format!("MEMORY {}", stats.memory_used));
    parts.push(format!("BYTECODE {}", code_len));
    parts.push(format!("TOTAL_COMMITTED {}", stats.total_committed));
    parts.join("  ")
}

struct Args {
    guest: PathBuf, watch_cell: std::cell::Cell<Instant>,
    prover: String,
    log_inv_rate: usize,
    threads: usize,
    low_memory: bool,
    repeat: usize,
    replacements: Vec<String>,
}

impl Args {
    /// Returns and restarts the stopwatch (Cell for interior mutability).
    fn watch_elapsed_or_reset(&self) -> std::time::Duration {
        let d = self.watch_cell.get().elapsed();
        self.watch_cell.set(Instant::now());
        d
    }
}

fn parse_args() -> Args {
    let mut a = std::env::args().skip(1);
    let guest = PathBuf::from(a.next().expect("guest path"));
    let (mut prover, mut log_inv_rate, mut threads, mut low_memory, mut repeat, mut replacements) =
        (String::from("experimental"), 1, 0, false, 1, Vec::new());
    while let Some(arg) = a.next() {
        match arg.as_str() {
            "--prover" => prover = a.next().expect("prover"),
            "--log-inv-rate" => log_inv_rate = a.next().expect("rate").parse().expect("rate"),
            "--threads" => threads = a.next().expect("threads").parse().expect("threads"),
            "--low-memory" => low_memory = true,
            "--repeat" => repeat = a.next().expect("repeat").parse().expect("repeat"),
            "--replace" => {
                // `--replace NAME=TEXT`, repeatable.
                replacements.push(a.next().expect("replacement"));
            }
            other => panic!("unknown flag {other}"),
        }
    }
    Args {
        guest,
        prover,
        log_inv_rate,
        threads,
        low_memory,
        repeat,
        replacements,
        watch_cell: std::cell::Cell::new(Instant::now()),
    }
}

fn main() {
    let args = parse_args();
    let src = std::fs::read_to_string(&args.guest).expect("guest source");
    let mut replacements = std::collections::BTreeMap::new();
    for r in &args.replacements {
        let (name, text) = r.split_once('=').expect("NAME=TEXT");
        replacements.insert(name.to_string(), text.to_string());
    }
    // The guest pins its own public input: an end-to-end FAEST guest publishes the digest of
    // everything it pins. The guest's KAT artifacts drive the witness; see scripts/.
    let ast = zkdsl_compiler::parse_with_replacements(&src, &replacements).expect("parse");
    let program = isa::Program::from(zkdsl_compiler::compile(&ast));
    let witness: Vec<(String, Vec<Vec<VerifierE>>)> = witness_from_annotations(&src);
    let witness_core: Vec<(String, Vec<Vec<F128>>)> = witness
        .iter()
        .map(|(name, entries)| {
            (
                name.clone(),
                entries.iter().map(|e| e.iter().map(|x| to_core(*x)).collect()).collect(),
            )
        })
        .collect();
    let pi = public_input(&src);
    let pi_core: [F128; 2] = [to_core(pi[0]), to_core(pi[1])];

    match args.prover.as_str() {
        "exec" => {
            let mut exec = stable_lean_vm_core::cpu::execute(&program, witness_core.as_slice(), pi_core).expect("the program executes");
            assert!(
                exec.unconstrained_reads.is_empty(),
                "the run read {} unconstrained cells",
                exec.unconstrained_reads.len()
            );
            println!(
                "exec  cycles {}  rows {:?}  memory-used {}",
                exec.cycles,
                exec.rows(),
                exec.mem_used
            );
            for i in 0..args.repeat {
                let t = Instant::now();
                exec = stable_lean_vm_core::cpu::execute(&program, witness_core.as_slice(), pi_core).expect("the program executes");
                println!("exec pass {}: {} ms, cycles {}", i, t.elapsed().as_millis(), exec.cycles);
            }
            let committed: usize = exec.rows().iter().sum();
            println!(
                "    details {}",
                details(
                    &isa::Stats {
                        cycles: exec.cycles,
                        table_heights: exec.rows(),
                        total_committed: committed,
                        memory_used: exec.mem_used,
                    },
                    program.bytecode().len()
                )
            );
            return;
        }
        "stable" => {
            for _ in 0..args.repeat.max(1) - 1 {
                run::<StableProver>("stable", &args, &program, &witness, pi);
            }
            run::<StableProver>("stable", &args, &program, &witness, pi);
        }
        "experimental" => {
            for _ in 0..args.repeat.max(1) - 1 {
                run::<ExperimentalProver>("experimental", &args, &program, &witness, pi);
            }
            run::<ExperimentalProver>("experimental", &args, &program, &witness, pi);
        }
        other => panic!("unknown prover {other} (exec | stable | experimental)"),
    }
}

/// `# public_input: <elt>, <elt>` on the guest's first lines. An element's integer is its
/// two K limbs, little-endian: limb 0 low.
fn public_input(src: &str) -> [VerifierE; 2] {
    from_annotation(src, "public_input", 2)
        .into_iter()
        .map(|w| VerifierE::new((w & 0xffff_ffff_ffff_ffff) as u64, (w >> 64) as u64))
        .collect::<Vec<_>>()
        .try_into()
        .expect("two public input words")
}

/// `# witness <name>: <elt>, ...` lines, in order; same name = successive entries.
fn witness_from_annotations(src: &str) -> Vec<(String, Vec<Vec<VerifierE>>)> {
    let mut streams: Vec<(String, Vec<Vec<VerifierE>>)> = Vec::new();
    for line in src.lines() {
        let Some(rest) = line.trim().strip_prefix("# witness ") else {
            continue;
        };
        let (name, vals) = rest.split_once(':').expect("`# witness` needs name: values");
        let entry: Vec<VerifierE> = vals
            .trim()
            .split(',')
            .filter(|v| !v.trim().is_empty())
            .map(|v| {
                let w = v.trim().parse::<u128>().expect("witness word as u128");
                VerifierE::new((w & 0xffff_ffff_ffff_ffff) as u64, (w >> 64) as u64)
            })
            .collect();
        match streams.iter_mut().find(|(s, _)| *s == name.trim()) {
            Some((_, entries)) => entries.push(entry),
            None => streams.push((name.trim().to_string(), vec![entry])),
        }
    }
    streams
}

fn from_annotation(src: &str, name: &str, want: usize) -> Vec<u128> {
    let prefix = format!("# {name}:");
    for line in src.lines() {
        if let Some(rest) = line.trim().strip_prefix(&prefix) {
            let v: Vec<u128> = rest
                .split(',')
                .map(|s| s.trim())
                .filter(|s| !s.is_empty())
                .map(|s| s.parse::<u128>().expect("annotation integer"))
                .collect();
            assert_eq!(v.len(), want, "{name} annotation");
            return v;
        }
    }
    Vec::new()
}
