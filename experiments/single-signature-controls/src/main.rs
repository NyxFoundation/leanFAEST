use aggregation::{AggregateClaims, AggregateProof, OutputClaims};
use isa::{Program, Prover, Stats};
use serde_json::json;
use stable_lean_vm_core::{StableProver, cpu};
use stable_primitives::field::F128;
use std::{error::Error, fs, path::Path, time::Instant};
use verifier::E;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Witness = [(String, Vec<Vec<E>>)];
type Xmss = (lean_xmss::LeanXmssPublicKey, lean_xmss::Message, lean_xmss::LeanXmssSignature);
type Sphincs = (lean_sphincs::LeanSphincsPublicKey, lean_sphincs::Message, lean_sphincs::LeanSphincsSignature);

struct Inputs {
    xmss: Vec<Xmss>,
    sphincs: Vec<Sphincs>,
    expected: AggregateClaims,
}

struct MeasuredStable;

fn execute(program: &Program, witness: &Witness, pi: [E; 2]) -> std::result::Result<(), String> {
    let started = Instant::now();
    let core: Vec<_> = witness.iter().map(|(name, entries)| {
        (name.clone(), entries.iter().map(|entry| {
            entry.iter().map(|v| F128::new(v.c0, v.c1)).collect()
        }).collect())
    }).collect();
    let conversion_ns = started.elapsed().as_nanos();
    let started = Instant::now();
    let execution = cpu::execute(program, &core, pi.map(|v| F128::new(v.c0, v.c1)))
        .map_err(|_| "standalone guest execution rejected".to_owned())?;
    let execution_ns = started.elapsed().as_nanos();
    if !execution.unconstrained_reads.is_empty() {
        return Err("guest read unwritten cells".to_owned());
    }
    let layout = cpu::layout_of(program.prog.len().ilog2() as usize,
        execution.mem.len().ilog2() as usize, execution.rows());
    println!("{}", json!({"kind":"execution", "accepted":true,
        "execution_ns":execution_ns, "witness_conversion_ns":conversion_ns,
        "cycles":execution.cycles, "unconstrained_reads":0,
        "memory_used":execution.mem_used, "padded_memory_cells":execution.mem.len(),
        "bytecode_instructions":program.code_len(), "padded_bytecode_rows":program.prog.len(),
        "rows":execution.rows(), "committed_words":layout.shape.committed_len(),
        "committed_stack_bytes":layout.shape.committed_len()*8,
        "log_committed":layout.shape.mu}));
    Ok(())
}

impl Prover for MeasuredStable {
    const NAME: &'static str = "stable";
    fn init() { StableProver::init(); }
    fn set_num_threads(n: usize) { StableProver::set_num_threads(n); }
    fn set_low_memory(on: bool) { StableProver::set_low_memory(on); }
    fn map_collect<T: Send>(n: usize, f: impl Fn(usize) -> T + Sync) -> Vec<T> {
        StableProver::map_collect(n, f)
    }
    fn combine_rows(rows: &[u64], weights: &[E]) -> Vec<E> {
        StableProver::combine_rows(rows, weights)
    }
    fn dot_rows(rows: &[u64], weights: &[E]) -> Vec<E> {
        StableProver::dot_rows(rows, weights)
    }
    fn prove(program: &Program, witness: &Witness, pi: [E; 2], rate: usize)
        -> std::result::Result<(Vec<u8>, Stats), String> {
        execute(program, witness, pi)?;
        let started = Instant::now();
        let result = StableProver::prove(program, witness, pi, rate)?;
        println!("{}", json!({"kind":"core_proof", "proving_ns":started.elapsed().as_nanos(),
            "core_proof_bytes":result.0.len(), "cycles":result.1.cycles,
            "proving_includes_internal_execution":true, "log_inv_rate":rate,
            "total_committed_unpadded":result.1.total_committed}));
        Ok(result)
    }
}

fn xmss_input(dir: &Path) -> Result<Inputs> {
    let bytes = fs::read(dir.join("fixture.bin"))?;
    let (pk, sig) = bytes.split_at_checked(lean_xmss::PUB_KEY_SIZE).ok_or("short fixture")?;
    let pk = lean_xmss::LeanXmssPublicKey::from_bytes(pk.try_into()?);
    let sig = lean_xmss::LeanXmssSignature::from_bytes(sig.try_into()?);
    let message: lean_xmss::Message = fs::read(dir.join("message.bin"))?.try_into()
        .map_err(|_| "wrong message length")?;
    if !lean_xmss::verify(&pk, &message, &sig) { return Err("invalid signature fixture".into()); }
    let mut bad_message = message;
    bad_message[0] ^= 1;
    if lean_xmss::verify(&pk, &bad_message, &sig) { return Err("native negative accepted".into()); }
    println!("{}", json!({"kind":"input", "scheme":"leanXMSS", "valid_signatures":1,
        "public_key_bytes":pk.to_bytes().len(), "signature_bytes":sig.to_bytes().len(),
        "message_bytes":message.len(), "leaf_index":sig.leaf_index(),
        "native_valid":true, "native_changed_message_rejected":true}));
    let expected = AggregateClaims { lean_xmss:vec![(pk, message)], ..Default::default() };
    Ok(Inputs { xmss:vec![(pk, message, sig)], sphincs:vec![], expected })
}

fn sphincs_input(dir: &Path) -> Result<Inputs> {
    let bytes = fs::read(dir.join("fixture.bin"))?;
    let (pk, sig) = bytes.split_at_checked(lean_sphincs::PUB_KEY_SIZE).ok_or("short fixture")?;
    let pk = lean_sphincs::LeanSphincsPublicKey::from_bytes(pk.try_into()?);
    let sig = lean_sphincs::LeanSphincsSignature::from_bytes(sig.try_into()?);
    let message: lean_sphincs::Message = fs::read(dir.join("message.bin"))?.try_into()
        .map_err(|_| "wrong message length")?;
    if !lean_sphincs::verify(&pk, &message, &sig) { return Err("invalid signature fixture".into()); }
    let mut bad_message = message;
    bad_message[0] ^= 1;
    if lean_sphincs::verify(&pk, &bad_message, &sig) { return Err("native negative accepted".into()); }
    println!("{}", json!({"kind":"input", "scheme":"leanSPHINCS", "valid_signatures":1,
        "public_key_bytes":pk.to_bytes().len(), "signature_bytes":sig.to_bytes().len(),
        "message_bytes":message.len(), "native_valid":true, "native_changed_message_rejected":true}));
    let expected = AggregateClaims { lean_sphincs:vec![(pk, message)], ..Default::default() };
    Ok(Inputs { xmss:vec![], sphincs:vec![(pk, message, sig)], expected })
}

fn prove(input: Inputs, dir: &Path) -> Result<()> {
    if dir.join("proof.bin").exists() { return Err("refusing to overwrite a proof".into()); }
    fs::write(dir.join("expected-claims.bin"), input.expected.to_bytes())?;
    let started = Instant::now();
    let (claims, proof, stats) = aggregation::aggregate::<MeasuredStable>(
        &[], input.xmss, input.sphincs, None, OutputClaims::All, 1)?;
    let aggregate_with_execution_ns = started.elapsed().as_nanos();
    if claims != input.expected || claims.num_signature_claims() != 1 {
        return Err("unexpected aggregate claim".into());
    }
    let bytes = proof.to_bytes();
    fs::write(dir.join("proof.bin"), &bytes)?;
    println!("{}", json!({"kind":"saved_proof", "proof_bytes":bytes.len(),
        "claims_bytes":claims.to_bytes().len(), "cycles":stats.cycles,
        "aggregate_with_standalone_execution_ns":aggregate_with_execution_ns,
        "xmss_claims":claims.lean_xmss.len(), "sphincs_claims":claims.lean_sphincs.len(),
        "child_proofs":0, "blobs":0, "proof_calls":1, "warmup_proofs":0}));
    Ok(())
}

fn check(input: Inputs, dir: &Path) -> Result<()> {
    let persisted = fs::read(dir.join("expected-claims.bin"))?;
    if persisted != input.expected.to_bytes() { return Err("persisted claim mismatch".into()); }
    let bytes = fs::read(dir.join("proof.bin"))?;
    let proof = AggregateProof::from_bytes(&bytes).ok_or("invalid proof encoding")?;
    let started = Instant::now();
    let accepted = proof.verify(&input.expected);
    let verification_ns = started.elapsed().as_nanos();
    if !accepted { return Err("saved proof rejected".into()); }
    let mut bad_claim = input.expected;
    if let Some((_, message)) = bad_claim.lean_xmss.first_mut() { message[0] ^= 1; }
    if let Some((_, message)) = bad_claim.lean_sphincs.first_mut() { message[0] ^= 1; }
    let changed_claim_rejected = !proof.verify(&bad_claim);
    let mut bad_proof = bytes.clone();
    let changed_offset = bad_proof.len()-1;
    bad_proof[changed_offset] ^= 1;
    let claims = AggregateClaims::from_bytes(&persisted).ok_or("invalid claims")?;
    let changed_proof_rejected = AggregateProof::from_bytes(&bad_proof)
        .is_none_or(|p| !p.verify(&claims));
    if !changed_claim_rejected || !changed_proof_rejected { return Err("negative control accepted".into()); }
    println!("{}", json!({"kind":"saved_proof_verification", "accepted":accepted,
        "verification_ns":verification_ns, "proof_bytes":bytes.len(),
        "changed_claim_rejected":changed_claim_rejected,
        "changed_proof_rejected":changed_proof_rejected, "changed_proof_offset":changed_offset,
        "includes_deferred_bytecode_check":true}));
    Ok(())
}

fn run() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 4 || !["prove", "check"].contains(&args[1].as_str()) {
        return Err("usage: single-signature-controls prove|check xmss|sphincs case-directory".into());
    }
    StableProver::set_num_threads(1);
    StableProver::set_low_memory(false);
    StableProver::init();
    let dir = Path::new(&args[3]);
    let input = match args[2].as_str() {
        "xmss" => xmss_input(dir)?,
        "sphincs" => sphincs_input(dir)?,
        _ => return Err("unknown scheme".into()),
    };
    let started = Instant::now();
    let guest = aggregation::unified_guest();
    println!("{}", json!({"kind":"setup", "guest_compile_ns":started.elapsed().as_nanos(),
        "prover":"stable", "threads":1, "log_inv_rate":1,
        "protocol_version":aggregation::PROTOCOL_VERSION, "bytecode_len":guest.bytecode().len(),
        "bytecode_id":guest.bytecode().fiat_shamir_iv().iter()
            .map(|byte| format!("{byte:02x}")).collect::<String>()}));
    match args[1].as_str() {
        "prove" => prove(input, dir),
        "check" => check(input, dir),
        _ => unreachable!(),
    }
}

fn main() {
    tracing_subscriber::fmt().with_writer(std::io::stderr).with_ansi(false)
        .with_timer(tracing_subscriber::fmt::time::Uptime::default())
        .with_span_events(tracing_subscriber::fmt::format::FmtSpan::NEW
            | tracing_subscriber::fmt::format::FmtSpan::CLOSE).init();
    if run().is_err() {
        eprintln!("measurement failed; inspect stage records");
        std::process::exit(1);
    }
}
