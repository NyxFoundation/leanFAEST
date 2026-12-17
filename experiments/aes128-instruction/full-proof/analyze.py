"""Summarize retained measurements, preserving nested and unfinished phases."""
import argparse
import csv
from decimal import Decimal
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
spec = importlib.util.spec_from_file_location("existing_trace", ROOT.parents[1] / "em128f/tools/summarize_trace.py")
existing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(existing)


def trace(name):
    events, completed, pending = [], [], []
    for line in (EVIDENCE / f"{name}.stderr").read_text().splitlines():
        match = existing.EVENT.fullmatch(line)
        if match is None:
            continue
        seconds, path, event = match.groups()
        timestamp = int(Decimal(seconds) * 1_000_000_000)
        events.append({"at_ns": timestamp, "span": path, "event": event})
        if event == "new":
            pending.append({"span": path, "start_ns": timestamp})
            continue
        index = next((i for i in reversed(range(len(pending))) if pending[i]["span"] == path), None)
        if index is not None:
            item = pending.pop(index)
            completed.append({**item, "end_ns": timestamp, "wall_ns": timestamp - item["start_ns"]})
    return {"completed_spans": completed, "unfinished_spans": pending, "events": events,
            "last_event": events[-1] if events else None}


def csv_file(name, rows):
    if not rows:
        return
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with (EVIDENCE / name).open("w") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def read_jsonlines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.startswith("{")]


def resource_row(resource, spans, output):
    group = resource["final_cgroup"]
    proof = next((item for item in output if item["kind"] == "proof"), {})
    check = next((item for item in output if item["kind"] == "standalone_check"), {})
    guest = next((item for item in output if item["kind"] == "negative_execution"), {})
    last = spans["unfinished_spans"][-1]["span"] if spans["unfinished_spans"] else "completed"
    return {"stage": resource["stage"], "status": "oom" if resource["oom_kill"] else
            "timeout" if resource["timed_out"] else "completed" if resource["exit_code"] == 0 else "failed",
            "wall_ns": resource["elapsed_ns"], "wall_limit_seconds": resource["wall_limit_seconds"],
            "proving_ns": proof.get("proving_ns"), "proof_bytes": proof.get("proof_bytes"),
            "verification_ns": check.get("verification_ns"), "verification_accepted": check.get("accepted"),
            "negative_guest_accepted": guest.get("accepted"), "negative_guest_site": guest.get("site"),
            "peak_rss_bytes": resource["kernel_peak_process_rss_bytes"],
            "cgroup_peak_bytes": group["memory.peak"], "memory_limit_bytes": group["memory.max"],
            "swap_peak_bytes": group["memory.swap.peak"], "oom_kill": resource["oom_kill"],
            "exit_code": resource["exit_code"], "stop_stage": last}


def layout_rows(name, shape):
    summary = {"variant": name, **{key: value for key, value in shape.items()
               if key not in {"kind", "tables", "rows", "bus_trees", "projected_allocations"}}}
    summary.update(shape["projected_allocations"])
    # Trace row counts are measured; these logical payload bytes are derived from the pinned structs.
    # X/D/J/AES rows are six u32, SET is four u32, KECCAK is 160 bytes plus 25 u64 inputs.
    rows = shape["rows"]
    trace_bytes = sum(rows[i] * 24 for i in [0, 1, 3, 4, 6]) + rows[2] * 16 + rows[5] * 360
    summary["derived_trace_rows_payload_bytes"] = trace_bytes
    summary["trace_payload_excludes"] = "Vec capacity, bytecode counts, memory cells, and allocator overhead"
    return summary


def main():
    results, phases, layouts, tables = [], [], [], []
    for path in sorted(EVIDENCE.glob("*.resources.json")):
        resource = json.loads(path.read_text())
        if resource["status"] != "completed":
            continue
        name = resource["stage"]
        spans = trace(name)
        (EVIDENCE / f"{name}.trace-summary.json").write_text(json.dumps(spans, indent=2) + "\n")
        output = read_jsonlines(EVIDENCE / f"{name}.stdout")
        results.append(resource_row(resource, spans, output))
        phases.extend({"stage": name, **item} for item in spans["completed_spans"])
        phases.extend({"stage": name, **item, "end_ns": None, "wall_ns": None}
                      for item in spans["unfinished_spans"])
        for shape in [item for item in output if item["kind"] == "shape"]:
            layouts.append(layout_rows(name, shape))
            tables.extend({"variant": name, **table} for table in shape["tables"])
    csv_file("results.csv", results)
    csv_file("phases.csv", phases)
    csv_file("layout.csv", layouts)
    csv_file("tables.csv", tables)
    (EVIDENCE / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True,
                        help="measurement output directory to summarize")
    EVIDENCE = parser.parse_args().evidence.resolve()
    if EVIDENCE == (ROOT / "evidence").resolve():
        raise ValueError("published evidence is read-only; analyze a fresh run directory")
    main()
