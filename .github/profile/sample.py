"""Sample, until a stop file appears, the CPU, run-queue wait and context switches of each thread of the run's JVMs and mergify processes."""
import json, os, sys, time

out, stop = sys.argv[1], sys.argv[2]
threads = {}
processes = {}


def role(argv):
    joined = " ".join(argv)
    if "_internal" in argv and "ci-test-hook" in joined:
        return "hook"
    if os.path.basename(argv[0]) == "mergify":
        return "mergify"
    if "surefire" in joined and "booter" in joined.lower():
        return "fork"
    if "plexus.classworlds" in joined:
        return "maven"
    return "other-java"


def system():
    with open("/proc/stat") as stat:
        lines = stat.read().splitlines()
    cpu = [int(x) for x in lines[0].split()[1:]]
    ctxt = next(int(line.split()[1]) for line in lines if line.startswith("ctxt "))
    return {"cpu": cpu, "ctxt": ctxt, "at": time.monotonic()}


start = system()
while not os.path.exists(stop):
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as cmdline:
                argv = [part.decode(errors="replace") for part in cmdline.read().split(b"\0") if part]
        except OSError:
            continue
        if not argv or os.path.basename(argv[0]) not in ("java", "mergify"):
            continue
        if pid not in processes:
            processes[pid] = {"role": role(argv), "argv": " ".join(argv)[:300], "first": time.monotonic()}
        processes[pid]["last"] = time.monotonic()
        try:
            tids = os.listdir(f"/proc/{pid}/task")
        except OSError:
            continue
        for tid in tids:
            try:
                with open(f"/proc/{pid}/task/{tid}/stat") as stat:
                    raw = stat.read()
                comm = raw[raw.index("(") + 1 : raw.rindex(")")]
                fields_after = raw[raw.rindex(")") + 2 :].split()
                user_ticks, system_ticks = int(fields_after[11]), int(fields_after[12])
                with open(f"/proc/{pid}/task/{tid}/schedstat") as schedstat:
                    on_cpu, waited, slices = (int(x) for x in schedstat.read().split())
                with open(f"/proc/{pid}/task/{tid}/status") as status:
                    fields = dict(line.split(":\t", 1) for line in status.read().splitlines() if ":\t" in line)
            except (OSError, ValueError):
                continue
            threads[f"{pid}/{tid}"] = {
                "pid": pid,
                "comm": comm,
                "cpu_ms": on_cpu / 1e6,
                "wait_ms": waited / 1e6,
                "slices": slices,
                "user_ms": user_ticks * 1000 / os.sysconf("SC_CLK_TCK"),
                "system_ms": system_ticks * 1000 / os.sysconf("SC_CLK_TCK"),
                "voluntary": int(fields.get("voluntary_ctxt_switches", "0")),
                "involuntary": int(fields.get("nonvoluntary_ctxt_switches", "0")),
            }
    time.sleep(0.25)
end = system()
with open(out, "w") as file:
    json.dump({"start": start, "end": end, "processes": processes, "threads": threads}, file)
