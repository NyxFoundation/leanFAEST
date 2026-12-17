"""Measure a child inside its cgroup; retain OOM and timeout evidence."""
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("existing_measure", ROOT.parents[1] / "em128f/tools/measure.py")
existing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(existing)


def group_path():
    entry = next(line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::"))
    return Path("/sys/fs/cgroup") / entry.lstrip("/")


def group_stats(group):
    scalar = {name: int((group / name).read_text()) for name in
              ["memory.current", "memory.peak", "memory.swap.current", "memory.swap.peak"]}
    events = {key: int(value) for key, value in
              (line.split() for line in (group / "memory.events").read_text().splitlines())}
    return {**scalar, "memory.events": events,
            "memory.max": (group / "memory.max").read_text().strip(),
            "memory.swap.max": (group / "memory.swap.max").read_text().strip()}


def process_stats(pid):
    try:
        lines = Path(f"/proc/{pid}/status").read_text().splitlines()
    except (FileNotFoundError, ProcessLookupError):
        return {}
    names = {"VmRSS:": "rss_bytes", "VmHWM:": "hwm_bytes", "VmSwap:": "swap_bytes"}
    result = {names[parts[0]]: int(parts[1]) * 1024 for line in lines
              if (parts := line.split()) and parts[0] in names}
    result["threads"] = next(int(line.split()[1]) for line in lines if line.startswith("Threads:"))
    return result


def save(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def watch(process, limit, result, output, group, samples):
    start, saved = time.monotonic_ns(), 0
    timed_out, peak = False, 0
    while True:
        now = time.monotonic_ns()
        peak = max(peak, existing.tree_rss(process.pid))
        if now - start >= limit * 1_000_000_000 and not timed_out:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
        waited, status, usage = os.wait4(process.pid, os.WNOHANG)
        if waited:
            process.returncode = os.waitstatus_to_exitcode(status)
            return {"exit_code": process.returncode, "elapsed_ns": time.monotonic_ns() - start,
                    "timed_out": timed_out, "kernel_peak_process_rss_bytes": usage.ru_maxrss * 1024,
                    "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
                    "sampled_peak_tree_rss_bytes": peak}
        if now - saved >= 1_000_000_000:
            sample = {"elapsed_ns": now - start, "process": process_stats(process.pid),
                      "cgroup": group_stats(group)}
            samples.write(json.dumps(sample) + "\n")
            samples.flush()
            result.update(elapsed_ns=now - start, latest_sample=sample,
                          sampled_peak_tree_rss_bytes=peak)
            save(output, result)
            saved = now
        time.sleep(0.02)


def main():
    destination, name, seconds, *command = sys.argv[1:]
    if not name.replace("-", "").isalnum() or not command:
        raise ValueError("invalid measurement arguments")
    limit = int(seconds)
    if not 0 < limit <= 3600:
        raise ValueError("wall limit outside approved range")
    evidence = Path(destination)
    output = evidence / f"{name}.resources.json"
    if output.exists():
        raise ValueError("refusing to overwrite measurement")
    group = group_path()
    result = {"stage": name, "command": command, "status": "started", "wall_limit_seconds": limit,
              "cgroup_path": str(group), "initial_cgroup": group_stats(group),
              "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "tree_sample_interval_ms": 20, "cgroup_sample_interval_ms": 1000}
    save(output, result)
    with (evidence / f"{name}.stdout").open("xb") as out, \
         (evidence / f"{name}.stderr").open("xb") as err, \
         (evidence / f"{name}.samples.jsonl").open("x") as samples:
        process = subprocess.Popen(command, stdout=out, stderr=err, start_new_session=True)
        result.update(command_pid=process.pid, monitor_pid=os.getpid())
        result.update(watch(process, limit, result, output, group, samples))
    result.update(status="completed", final_cgroup=group_stats(group))
    result["oom_kill"] = (result["final_cgroup"]["memory.events"]["oom_kill"]
                          - result["initial_cgroup"]["memory.events"]["oom_kill"])
    save(output, result)
    print(json.dumps(result), flush=True)
    raise SystemExit(0 if process.returncode == 0 else 1)


if __name__ == "__main__":
    main()
