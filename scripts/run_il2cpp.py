"""Run Unity's compiler and verify a completed Bee graph if its parent stalls at shutdown."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def finished(state, output, started):
    # Bee can leave the JSONL log partially buffered on shutdown. The profiler
    # records the final target and the state write before stopping its workers.
    if not output.is_file() or not (state / "TundraBuildState.state").is_file():
        return False
    for trace in state.glob("backend_profiler*.traceevents"):
        if trace.stat().st_mtime_ns >= started:
            data = trace.read_bytes()
            if b'"FinalProgram"' in data and b'"ProfilerWriteOutput"' in data:
                return True
    return False


def run(command, state, output, jobs):
    backend = Path(command[0]).parent / "bee_backend/linux-x64/bee_backend"
    started = time.time_ns()
    proc = subprocess.Popen(command, start_new_session=True)
    since = None
    try:
        while True:
            try:
                return proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                if not finished(state, output, started):
                    since = None
                    continue
                since = since or time.monotonic()
                if time.monotonic() - since >= 20:
                    break
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
    print("Compiler stalled after FinalProgram. Rechecking with Bee.", flush=True)
    return subprocess.run([backend, "--threads=" + jobs, "--dagfile=" + str(state / "bee.dag"),
                           "FinalProgram"], cwd=state, timeout=300, check=False).returncode


if __name__ == "__main__":
    sys.exit(run(sys.argv[3:], Path(sys.argv[1]) / "buildstate",
                 Path.cwd() / "libil2cpp.so", sys.argv[2]))
