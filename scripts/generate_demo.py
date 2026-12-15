"""Generate the public synthetic tables and their reproducibility manifest."""
import argparse
import json
from pathlib import Path

from insight.demo import manifest, sources


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", nargs="?", type=Path, default=Path(".insight/demo"))
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    frames = sources()
    for name, frame in frames.items():
        frame.write_parquet(options.output / f"{name}.parquet")
        frame.write_csv(options.output / f"{name}.csv")
    (options.output / "manifest.json").write_text(
        json.dumps(manifest(frames), ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()
