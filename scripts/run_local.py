from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the DataOS API and web application"
    )
    parser.add_argument("--no-seed", action="store_true")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--web-port", type=int, default=5173)
    return parser.parse_args()


def _stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def main() -> int:
    args = parse_args()
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if npm is None:
        raise RuntimeError("npm is required to run the frontend")
    if not args.no_seed:
        subprocess.run([sys.executable, "scripts/seed.py"], cwd=ROOT, check=True)

    backend = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--app-dir",
            "backend",
            "--host",
            "127.0.0.1",
            "--port",
            str(args.api_port),
            "--reload",
        ],
        cwd=ROOT,
    )
    frontend = subprocess.Popen(
        [npm, "--prefix", "frontend", "run", "dev", "--", "--port", str(args.web_port)],
        cwd=ROOT,
    )
    print(f"DataOS API: http://127.0.0.1:{args.api_port}/docs")
    print(f"DataOS Web: http://127.0.0.1:{args.web_port}")
    print("Press Ctrl+C to stop both processes.")
    try:
        while backend.poll() is None and frontend.poll() is None:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        _stop(frontend)
        _stop(backend)
    return backend.returncode or frontend.returncode or 0


if __name__ == "__main__":
    raise SystemExit(main())
