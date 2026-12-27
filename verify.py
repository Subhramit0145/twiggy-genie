"""Run all checks against a disposable, loopback-only test service."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx


def run(*args):
    subprocess.run([sys.executable, *args], check=True)


def main():
    with tempfile.TemporaryDirectory() as scratch:
        os.environ["DB_PATH"] = str(Path(scratch) / "test.db")
        os.environ["STEP_SECONDS"] = "3"
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        os.environ["BASE_URL"] = url
        run("-m", "pytest", "-q", "--tb=short")
        with subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app:app",
                "--port",
                str(port),
                "--log-level",
                "warning",
                "--no-access-log",
            ],
            stderr=subprocess.DEVNULL,
        ) as server:
            try:
                with httpx.Client(trust_env=False) as client:
                    for _ in range(100):
                        if server.poll() is not None:
                            raise RuntimeError("Server startup failed")
                        try:
                            if client.get(url + "/healthz").is_success:
                                break
                        except httpx.ConnectError:
                            pass
                        time.sleep(0.2)
                    else:
                        raise TimeoutError("Server not ready")
                run("client_check.py")
                run("audit.py")
                run("browser_check.py")
                run("evaluate.py")
                summary = json.loads(Path("results.json").read_text())["summary"]
                assert summary["tasks"] == 40 and summary["violations"] == 0
                current = json.loads(Path("results.json").read_text())["rows"]
                baseline = json.loads(Path("baseline.json").read_text())["rows"]
                previously_passed = {row["id"] for row in baseline if row["passed"]}
                passed = {row["id"] for row in current if row["passed"]}
                assert previously_passed <= passed, (
                    f"Regressed intents: {previously_passed - passed}"
                )
                print("No regressions among previously passing sample intents.")
            finally:
                if server.poll() is None:
                    server.terminate()


if __name__ == "__main__":
    main()
