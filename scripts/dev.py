from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def forward_output(name: str, stream, color: str) -> None:
    prefix = f"{color}[{name}]\033[0m"
    for line in iter(stream.readline, ""):
        sys.stdout.write(f"{prefix} {line}")
    stream.close()


def spawn(name: str, command: list[str], color: str) -> tuple[subprocess.Popen[str], threading.Thread]:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    process = subprocess.Popen(
        command,
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        start_new_session=True,
    )

    assert process.stdout is not None
    thread = threading.Thread(
        target=forward_output,
        args=(name, process.stdout, color),
        daemon=True,
    )
    thread.start()
    return process, thread


def terminate_process(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return


def kill_process(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return

    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        return


def shutdown(processes: list[subprocess.Popen[str]]) -> None:
    for process in processes:
        terminate_process(process)

    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if all(process.poll() is not None for process in processes):
            return
        time.sleep(0.1)

    for process in processes:
        kill_process(process)


def main() -> int:
    api, api_thread = spawn("api", ["uv", "run", "agent-cad-api"], "\033[34m")
    web, web_thread = spawn("web", ["npm", "--prefix", "frontend", "run", "dev"], "\033[35m")
    processes = [api, web]
    threads = [api_thread, web_thread]

    stopping = False
    requested_stop = False

    def request_stop(_signum: int, _frame) -> None:
        nonlocal requested_stop, stopping
        if stopping:
            return

        requested_stop = True
        stopping = True
        shutdown(processes)

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    exit_code = 0
    try:
        while True:
            if requested_stop:
                break

            for process in processes:
                return_code = process.poll()
                if return_code is None:
                    continue

                if not stopping:
                    stopping = True
                    exit_code = return_code
                    shutdown(processes)
                raise SystemExit(exit_code)

            time.sleep(0.1)
    except SystemExit as exc:
        exit_code = int(exc.code) if isinstance(exc.code, int) else 0
    except KeyboardInterrupt:
        requested_stop = True
        exit_code = 0
    finally:
        shutdown(processes)
        for thread in threads:
            thread.join(timeout=1)

    return 0 if requested_stop else exit_code


if __name__ == "__main__":
    raise SystemExit(main())
