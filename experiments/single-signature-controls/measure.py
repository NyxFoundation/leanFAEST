"""Serial case runner. Must run inside the prescribed systemd service."""
import datetime
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
MEMORY_MAX = 32 * 1024**3
START_MIN = 40 * 1024**3


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def available_memory():
    return next(int(line.split()[1]) * 1024
                for line in Path("/proc/meminfo").read_text().splitlines()
                if line.startswith("MemAvailable:"))


def group_path():
    entry = next(line.split(":", 2)[2] for line in
                 Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::"))
    return Path("/sys/fs/cgroup") / entry.lstrip("/")


def group_values(group):
    names = ("memory.max", "memory.swap.max", "memory.peak",
             "memory.swap.peak", "memory.events", "pids.max", "pids.peak")
    return {name: (group / name).read_text().strip() for name in names}


def preflight(group, case):
    values = group_values(group)
    unit = group.name
    command = ["systemctl", "--user", "show", unit,
               "-p", "RuntimeMaxUSec", "-p", "TimeoutStopUSec",
               "-p", "KillMode", "-p", "MemoryMax", "-p", "MemorySwapMax"]
    props = dict(line.split("=", 1) for line in
                 subprocess.check_output(command, text=True).splitlines())
    result = {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "monotonic_ns": time.monotonic_ns(), "case": case,
              "host_available_bytes": available_memory(), "start_min_bytes": START_MIN,
              "cgroup": str(group), "cgroup_values": values, "systemd": props}
    if values["memory.max"] != str(MEMORY_MAX) or values["memory.swap.max"] != "0":
        raise RuntimeError("memory or swap cap not enforced")
    if values["pids.max"] != "2" or props["KillMode"] != "control-group":
        raise RuntimeError("process-tree constraints not enforced")
    if props["RuntimeMaxUSec"] != "15min" or props["TimeoutStopUSec"] != "1s":
        raise RuntimeError("runtime limit not enforced")
    if result["host_available_bytes"] < START_MIN:
        raise RuntimeError("available host memory is below 40 GiB")
    return result


def process_sample(pid):
    try:
        fields = dict(line.split(":", 1) for line in
                      Path(f"/proc/{pid}/status").read_text().splitlines())
        return {"rss": int(fields.get("VmRSS", "0 kB").split()[0]) * 1024,
                "hwm": int(fields.get("VmHWM", "0 kB").split()[0]) * 1024,
                "threads": int(fields.get("Threads", "0"))}
    except (FileNotFoundError, ProcessLookupError):
        return {"rss": 0, "hwm": 0, "threads": 0}


def monitor(process, group, resource_path, started):
    result = {"sampled_rss_peak_bytes": 0, "sampled_hwm_bytes": 0,
              "max_observed_threads": 0, "minimum_available_bytes": available_memory()}
    saved = started
    while True:
        sample = process_sample(process.pid)
        result["sampled_rss_peak_bytes"] = max(result["sampled_rss_peak_bytes"], sample["rss"])
        result["sampled_hwm_bytes"] = max(result["sampled_hwm_bytes"], sample["hwm"])
        result["max_observed_threads"] = max(result["max_observed_threads"], sample["threads"])
        result["minimum_available_bytes"] = min(result["minimum_available_bytes"], available_memory())
        now = time.monotonic_ns()
        if now - saved > 1_000_000_000:
            write_json(resource_path, {**result, "status": "running", "elapsed_ns": now-started,
                                       "cgroup": group_values(group)})
            saved = now
        waited, status, usage = os.wait4(process.pid, os.WNOHANG)
        if waited:
            process.returncode = os.waitstatus_to_exitcode(status)
            return {**result, "exit_code": process.returncode,
                    "wall_ns": time.monotonic_ns()-started,
                    "kernel_peak_rss_bytes": usage.ru_maxrss * 1024,
                    "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
                    "cgroup": group_values(group)}
        time.sleep(0.01)


def stage(scheme, mode, group):
    directory = ROOT / scheme
    before = preflight(group, f"{scheme}-{mode}")
    write_json(directory / f"{mode}.preflight.json", before)
    command = [str(ROOT / "target/release/single-signature-controls"), mode, scheme, str(directory)]
    resource_path = directory / f"{mode}.resources.json"
    started = time.monotonic_ns()
    with (directory / f"{mode}.stdout").open("xb") as out:
        with (directory / f"{mode}.stderr").open("xb") as err:
            process = subprocess.Popen(command, stdout=out, stderr=err, cwd=ROOT)
            result = monitor(process, group, resource_path, started)
    result.update(command=command, status="completed", started_monotonic_ns=started)
    write_json(resource_path, result)
    print(json.dumps({"scheme": scheme, "mode": mode, **result}), flush=True)
    if result["exit_code"] != 0 or result["max_observed_threads"] > 1:
        raise RuntimeError("stage failed or exceeded one thread")
    if int(result["cgroup"]["memory.swap.peak"]) != 0:
        raise RuntimeError("unexpected swap use")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("xmss", "sphincs"):
        raise ValueError("expected xmss or sphincs")
    scheme = sys.argv[1]
    with (ROOT / "serial.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        group = group_path()
        before = preflight(group, scheme)
        write_json(ROOT / scheme / "case.preflight.json", before)
        with (ROOT / scheme / "started.json").open("x") as marker:
            json.dump(before, marker)
        stage(scheme, "prove", group)
        stage(scheme, "check", group)


if __name__ == "__main__":
    main()
