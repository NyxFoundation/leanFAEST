"""Preserve monotonic prover spans, including unfinished spans on failure."""
from decimal import Decimal
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
EVENT = re.compile(r"^\s*([\d.]+)s\s+INFO\s+(.*?):\s+[\w:]+:\s+(new|close.*)$")


def summarize(stage):
    events, spans, pending = [], [], []
    for line in (ROOT / "logs" / f"{stage}.stderr").read_text().splitlines():
        match = EVENT.fullmatch(line)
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
            span = pending.pop(index)
            spans.append({**span, "end_ns": timestamp, "wall_ns": timestamp - span["start_ns"]})
    resource = json.loads((ROOT / "out" / f"{stage}.resources.json").read_text())
    result = {"stage": stage, "timing": "tracing monotonic uptime in prover process",
              "process_exit_code": resource.get("exit_code", "not_recorded"),
              "resource_status": resource["status"], "last_event": events[-1] if events else None,
              "completed_spans": spans, "unfinished_spans": pending, "events": events}
    (ROOT / "out" / f"{stage}.trace-summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    for stage in sys.argv[1:]:
        if not stage.replace("-", "").replace("_", "").isalnum():
            raise ValueError("invalid stage name")
        result = summarize(stage)
        print(json.dumps({"stage": stage, "completed_spans": len(result["completed_spans"]),
                          "unfinished_spans": result["unfinished_spans"]}))
