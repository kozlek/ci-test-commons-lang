"""What a write to a pipe costs the writer when the reader wakes for each line, against the same lines written in 8 KB batches."""
import os, subprocess, sys, time

LINES = 300_000
line = b"x" * 139 + b"\n"
reader = "import sys\nfor line in sys.stdin.buffer:\n    pass\n"


def measure(batch):
    child = subprocess.Popen([sys.executable, "-c", reader], stdin=subprocess.PIPE)
    fd = child.stdin.fileno()
    chunk = line * batch
    before, start = os.times(), time.monotonic()
    for _ in range(LINES // batch):
        os.write(fd, chunk)
    after, end = os.times(), time.monotonic()
    child.stdin.close()
    child.wait()
    child_times = os.times()
    writes = LINES // batch
    print(
        f"{writes:7} writes of {batch:3} lines: writer user {1e6 * (after.user - before.user) / LINES:5.2f} us/line,"
        f" system {1e6 * (after.system - before.system) / LINES:5.2f} us/line, wall {1e6 * (end - start) / LINES:5.2f} us/line,"
        f" reader cpu {1e6 * (child_times.children_user + child_times.children_system - before.children_user - before.children_system) / LINES:5.2f} us/line"
    )


for batch in (1, 58, 1, 58):
    measure(batch)
