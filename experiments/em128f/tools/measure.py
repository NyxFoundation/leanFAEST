"""Run one command with monotonic timing and sampled process-tree RSS.

Call this inside systemd-run with MemoryMax/MemorySwapMax/RuntimeMaxSec.
wait4 records the kernel high-water RSS; sampled tree RSS is a lower bound.
"""
import json
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]


def child_pids(pid):
    children = set()
    for task in pathlib.Path(f"/proc/{pid}/task").glob("*/children"):
        try:
            children.update(map(int, task.read_text().split()))
        except (FileNotFoundError, ProcessLookupError):
            continue
    return children


def tree_rss(pid, seen=None):
    seen = set() if seen is None else seen
    if pid in seen:
        return 0
    seen.add(pid)
    try:
        status = pathlib.Path(f"/proc/{pid}/status").read_text()
        rss = next((int(x.split()[1]) * 1024 for x in status.splitlines()
                    if x.startswith("VmRSS:")), 0)
        return rss + sum(tree_rss(child, seen) for child in child_pids(pid))
    except (FileNotFoundError, ProcessLookupError):
        return 0


def cgroup_measurement():
    entry = next(line.split(":", 2)[2] for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::"))
    group = pathlib.Path("/sys/fs/cgroup") / entry.lstrip("/")
    return {"cgroup_path": entry, "cgroup_peak_bytes": int((group / "memory.peak").read_text()),
            "cgroup_swap_peak_bytes": int((group / "memory.swap.peak").read_text()),
            "cgroup_memory_max": (group / "memory.max").read_text().strip(),
            "cgroup_swap_max": (group / "memory.swap.max").read_text().strip()}


def main():
    name, *command = sys.argv[1:]
    if not name.replace("-", "").replace("_", "").isalnum() or not command:
        raise ValueError("expected a safe stage name and a command")
    metadata = ROOT / "out" / f"{name}.resources.json"
    result = {"stage": name, "command": command, "status": "started",
              "clock": "monotonic_ns", "tree_sample_interval_ms": 20}
    result.update(cgroup_measurement())
    metadata.write_text(json.dumps(result, indent=2) + "\n")
    start = time.monotonic_ns()
    with (ROOT / "logs" / f"{name}.stdout").open("wb") as out:
        with (ROOT / "logs" / f"{name}.stderr").open("wb") as err:
            process = subprocess.Popen(command, stdout=out, stderr=err, cwd=ROOT)
            peak = 0
            saved_at = start
            while True:
                peak = max(peak, tree_rss(process.pid))
                now = time.monotonic_ns()
                if now - saved_at >= 1_000_000_000:
                    result.update(elapsed_ns=now - start, sampled_peak_tree_rss_bytes=peak,
                                  monitor_pid=os.getpid(), command_pid=process.pid)
                    metadata.write_text(json.dumps(result, indent=2) + "\n")
                    saved_at = now
                waited, status, usage = os.wait4(process.pid, os.WNOHANG)
                if waited:
                    process.returncode = os.waitstatus_to_exitcode(status)
                    break
                time.sleep(0.02)
    result.update(status="completed", exit_code=process.returncode,
                  elapsed_ns=time.monotonic_ns() - start,
                  sampled_peak_tree_rss_bytes=peak, monitor_pid=os.getpid(),
                  kernel_peak_process_rss_bytes=usage.ru_maxrss * 1024,
                  user_cpu_seconds=usage.ru_utime, system_cpu_seconds=usage.ru_stime)
    result.update(cgroup_measurement())
    metadata.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    raise SystemExit(process.returncode)


if __name__ == "__main__":
    main()
