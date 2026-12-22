"""Print, per process role and for the test JVM's busiest threads, what sample.py saw of a run."""
import collections, json, sys

data = json.load(open(sys.argv[1]))
tests = int(sys.argv[2]) or 1
roles = collections.defaultdict(lambda: collections.Counter())
for thread in data["threads"].values():
    process = data["processes"][thread["pid"]]
    counter = roles[process["role"]]
    for key in ("cpu_ms", "wait_ms", "voluntary", "involuntary"):
        counter[key] += thread[key]
    counter["threads"] += 1
for name, counter in sorted(roles.items()):
    pids = sum(1 for p in data["processes"].values() if p["role"] == name)
    print(
        f"  {name:10} processes {pids:2} threads {counter['threads']:4} cpu {counter['cpu_ms'] / 1e3:7.2f} s"
        f" ({1e3 * counter['cpu_ms'] / tests:6.1f} us/test) run-queue wait {counter['wait_ms'] / 1e3:6.2f} s"
        f" voluntary {counter['voluntary']:8} involuntary {counter['involuntary']:7}"
    )
fork = [t for t in data["threads"].values() if data["processes"][t["pid"]]["role"] == "fork"]
groups = collections.defaultdict(lambda: collections.Counter())
for thread in fork:
    comm = thread["comm"]
    group = "main" if comm == "main" else comm.rstrip("0123456789#").strip()
    for key in ("cpu_ms", "wait_ms", "voluntary", "involuntary"):
        groups[group][key] += thread[key]
for group, counter in sorted(groups.items(), key=lambda item: -item[1]["cpu_ms"])[:8]:
    print(
        f"    fork {group:18} cpu {counter['cpu_ms'] / 1e3:7.2f} s wait {counter['wait_ms'] / 1e3:6.2f} s"
        f" voluntary {counter['voluntary']:8} involuntary {counter['involuntary']:7}"
    )
start, end = data["start"], data["end"]
cpu = [b - a for a, b in zip(start["cpu"], end["cpu"])]
total = sum(cpu) or 1
print(
    f"  system: {end['at'] - start['at']:.1f} s, busy {100 * (total - cpu[3] - cpu[4]) / total:.0f}%,"
    f" iowait {100 * cpu[4] / total:.1f}%, steal {100 * cpu[7] / total:.1f}%,"
    f" context switches {end['ctxt'] - start['ctxt']} ({(end['ctxt'] - start['ctxt']) / tests:.1f}/test)"
)
