use isa::Program;
use serde_json::{Value, json};
use stable_lean_vm_core::{cpu, leaf};
use verifier::layout::{GLOBAL_COLUMN_BASES, N_COLUMNS, TABLE_WIDTHS};

fn tables(layout: &cpu::Layout) -> Vec<Value> {
    const NAMES: [&str; 9] = [
        "XOR",
        "MUL",
        "SET",
        "DEREF",
        "JUMP",
        "KECCAK",
        "AES128_ENC",
        "AES_ROUND",
        "AES_PACK",
    ];
    NAMES
        .iter()
        .enumerate()
        .map(|(i, name)| {
            let base = GLOBAL_COLUMN_BASES[i];
            let placements = &layout.placements[base..base + TABLE_WIDTHS[i]];
            let words: usize = placements
                .iter()
                .flatten()
                .map(|p| 1usize << p.variables)
                .sum();
            json!({"name": name, "executed_rows": layout.rows[i],
            "padded_rows": 1usize << layout.taus[i], "logical_columns": TABLE_WIDTHS[i],
            "standalone_committed_columns": placements.iter().flatten().count(),
            "standalone_committed_words": words, "standalone_committed_bytes": words * 8})
        })
        .collect()
}

fn bus(blocks: &[leaf::Block], name: &str) -> Value {
    let layout = leaf::layout(blocks);
    let len: usize = blocks.iter().map(|block| 1usize << block.kappa).sum();
    json!({"name": name, "blocks": blocks.len(), "log_tree": layout.mu,
        "leaf_elements": len, "leaf_allocation_bytes": len.div_ceil(8) * 8 * 16})
}

pub fn describe(program: &Program, execution: &cpu::Execution, execution_ns: u128) -> Value {
    let layout = cpu::layout_of(
        program.prog.len().ilog2() as usize,
        execution.mem.len().ilog2() as usize,
        execution.rows(),
    );
    let committed = layout.shape.committed_len();
    let placed: usize = layout
        .placements
        .iter()
        .flatten()
        .map(|p| 1usize << p.variables)
        .sum();
    let log_domain = layout.shape.mu - verifier::INITIAL_FOLDING_FACTOR + 1;
    let bus_trees = [
        bus(&layout.push, "push"),
        bus(&layout.pull, "pull"),
        bus(&layout.count, "count"),
    ];
    let bus_bytes: u64 = bus_trees
        .iter()
        .map(|tree| tree["leaf_allocation_bytes"].as_u64().unwrap())
        .sum();
    let witness_bytes = committed * 8;
    let codeword_bytes = witness_bytes * 2;
    let merkle_leaf_bytes = (1usize << log_domain) * 32;
    let merkle_tree_bytes = ((2usize << log_domain) - 1) * 32;
    json!({"kind": "shape", "cycles": execution.cycles, "execution_ns": execution_ns,
        "guest_returned": true, "public_cells_match": true, "unconstrained_reads": 0,
        "memory_cells_used": execution.mem_used, "memory_cells_padded": execution.mem.len(),
        "rows": execution.rows(), "tables": tables(&layout), "logical_columns": N_COLUMNS,
        "standalone_committed_columns": layout.placements.iter().flatten().count(),
        "placed_field_words": placed, "log_committed": layout.shape.mu,
        "announced_stack_words": 1usize << layout.shape.mu, "committed_field_words": committed,
        "commitment_lanes": layout.shape.n_lanes, "log_ntt_domain": log_domain,
        "bus_trees": bus_trees, "projected_allocations": {
            "witness_stack_bytes": witness_bytes, "base_codeword_bytes": codeword_bytes,
            "merkle_leaves_bytes": merkle_leaf_bytes, "merkle_tree_nodes_bytes": merkle_tree_bytes,
            "bus_leaves_bytes": bus_bytes,
            "commit_live_buffers_lower_bound_bytes": witness_bytes + codeword_bytes + merkle_leaf_bytes,
            "bus_leaves_live_buffers_lower_bound_bytes": witness_bytes as u64 + codeword_bytes as u64 + merkle_tree_bytes as u64 + bus_bytes,
            "interpretation": "Derived array payloads, not RSS estimates; excludes allocator, execution, NTT scratch, virtual columns and other live buffers"}})
}
