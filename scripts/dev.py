"""Portable local launcher. Keep the backend and optional frontend in one terminal."""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-only", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default="3000")
    parser.add_argument("--api-port", default="8004")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    app_env = {**os.environ, "PYTHONPATH": str(root / "backend")}
    commands = [([sys.executable, "-m", "uvicorn", "insight.api:app",
                  "--host", args.host, "--port", args.api_port], root)]
    if not args.api_only:
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            parser.error("Instale Node.js e npm ou use --api-only.")
        app_env["INSIGHT_API_URL"] = f"http://127.0.0.1:{args.api_port}"
        commands.append(([npm, "run", "dev", "--", "--host", args.host,
                         "--port", args.port, "--strictPort"], root / "frontend"))
    processes = []
    try:
        for command, cwd in commands:
            processes.append(subprocess.Popen(command, cwd=cwd, env=app_env))
        while all(process.poll() is None for process in processes):
            time.sleep(.2)
        return next((process.returncode for process in processes if process.returncode), 0)
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
