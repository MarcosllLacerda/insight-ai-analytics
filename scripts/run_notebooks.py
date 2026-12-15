"""Execute the notebooks in dedicated kernels and retain outputs outside Git."""
import argparse
import sys
from pathlib import Path

import nbformat
from jupyter_client.kernelspec import KernelSpec
from nbclient import NotebookClient


def local_kernel():
    from jupyter_client import KernelManager

    manager = KernelManager(kernel_name="python3")
    manager._kernel_spec = KernelSpec(
        argv=[sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        display_name="Insight Analytics", language="python",
    )
    return manager


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(".insight/notebooks"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    paths = sorted(Path("notebooks").glob("*.ipynb"))
    if len(paths) != 10:
        raise SystemExit(f"Esperava 10 notebooks, encontrei {len(paths)}.")
    for path in paths:
        notebook = nbformat.read(path, as_version=4)
        manager = local_kernel()
        try:
            NotebookClient(notebook, km=manager, timeout=120).execute()
        finally:
            if manager.has_kernel:
                manager.shutdown_kernel(now=True)
        nbformat.write(notebook, args.output / path.name)
        print(f"OK {path.name}", flush=True)


if __name__ == "__main__":
    main()
