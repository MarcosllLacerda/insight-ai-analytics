"""Benchmark synthetic columnar processing in one subprocess per dataset size."""
import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import duckdb
import polars as pl
import pyarrow.parquet as pq
from insight import store
from insight.api import dataset_profile


def elapsed(call):
    begin = perf_counter()
    output = call()
    return output, round((perf_counter()-begin)*1000, 2)


def run(rows):
    with TemporaryDirectory(prefix="insight-bench-") as directory:
        store.ROOT = Path(directory)
        file = store.path("benchmark")
        file.parent.mkdir()
        identifiers = pl.int_range(0, rows, eager=True)
        frame = pl.DataFrame({
            "id": identifiers, "region": identifiers % 5, "units": (identifiers % 13) + 1,
            "revenue": ((identifiers % 407) * 1.31).round(2),
        })
        _, ingestion = elapsed(lambda source=frame: source.write_parquet(file))
        size = file.stat().st_size
        del frame
        profile, cold = elapsed(lambda: dataset_profile("benchmark", "seed-42017"))
        _, warm = elapsed(lambda: dataset_profile("benchmark", "seed-42017"))
        table, arrow = elapsed(lambda: pq.read_table(file, use_threads=False))
        with duckdb.connect(config={"threads":"1", "enable_external_access":"false"}) as db:
            db.register("benchmark", table)
            count, query = elapsed(lambda: db.execute("SELECT COUNT(*) FROM benchmark WHERE region=0").fetchone()[0])
            groups, aggregation = elapsed(lambda: db.execute(
                "SELECT region,SUM(revenue) FROM benchmark GROUP BY region ORDER BY region",
            ).fetchall())
        assert count == (rows+4)//5 and len(groups) == 5 and profile["profile"]["rows"] == rows
        rss = None
        if sys.platform != "win32":
            import resource
            raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            rss = round(raw/(1024**2 if sys.platform == "darwin" else 1024), 2)
        return {"rows":rows,"parquet_bytes":size,"write_ms":ingestion,"arrow_read_ms":arrow,
                "profile_cold_ms":cold,"profile_cache_hit_ms":warm,"filter_ms":query,
                "aggregation_ms":aggregation,"peak_process_rss_mib":rss}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.rows:
        print(json.dumps(run(args.rows)))
        return
    results = [
        json.loads(subprocess.check_output([sys.executable,__file__,"--rows",str(size)], text=True))
        for size in (10_000, 100_000, 1_000_000)
    ]
    result = {"platform":platform.platform(),"python":platform.python_version(),"duckdb":duckdb.__version__,
              "polars":pl.__version__,"engine_threads":1,
              "scope":"Parquet e operadores em processo. O benchmark não usa HTTP ou upload.",
              "results":results}
    output = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    print(output,end="")
    if args.output:
        args.output.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
