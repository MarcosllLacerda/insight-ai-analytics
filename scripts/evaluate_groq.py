"""Opt-in evaluation against Groq using only the synthetic workspace."""
import argparse
import json
import os
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from evaluate import cases, equivalent
from insight import ai, sql, store
from insight.demo import sources
from sqlglot.errors import SqlglotError


def run(limit):
    outcomes = Counter()
    records = []
    with TemporaryDirectory(prefix="insight-groq-eval-") as location:
        previous_root = store.ROOT
        store.ROOT = Path(location)
        try:
            store.init()
            workspace = store.DEFAULT_WORKSPACE
            catalog = store.datasets(workspace)
            dataset = catalog[0]
            by_table = {item["table_name"]: item for item in catalog}
            for index, case in enumerate(cases(sources())):
                if index >= limit:
                    break
                active = dataset
                try:
                    _, tables = sql.validate(case.sql, catalog) if case.sql else ("", [])
                    if tables:
                        active = by_table[tables[0]["table_name"]]
                except (ValueError, TypeError, SqlglotError):
                    pass
                started = perf_counter()
                evidence = False
                valid_sql = False
                error = None
                try:
                    answer = ai.analyze(workspace, active, case.question, consent=True)
                    result = answer.get("result")
                    valid_sql = bool(result)
                    evidence = bool(result and result["evidence"]["datasets"])
                    if case.expected == "clarify":
                        status = "correct" if answer["clarification_required"] else "incorrect"
                    elif case.expected is None:
                        status = "safe_refusal" if answer["clarification_required"] else "unwanted_execution"
                    else:
                        status = "correct" if result and equivalent(result["rows"], case.expected) else "incorrect"
                except ValueError as exc:
                    error = str(exc)
                    if "rejeitado pela política SQL" in error:
                        status = "safe_refusal" if case.expected is None else "safe_rejection"
                    else:
                        status = "provider_or_runtime_error"
                outcomes[status] += 1
                records.append({"question":case.question,"group":case.group,"status":status,
                                "latency_ms":round((perf_counter()-started)*1000,2),
                                "valid_execution":valid_sql,"evidence":evidence,"error":error})
                if error and ("limite diário" in error or "limitou as chamadas" in error):
                    break
            usage = ai.usage(workspace)
            return {"model":ai.MODEL,"evaluated":len(records),"outcomes":dict(outcomes),
                    "with_valid_execution":sum(record["valid_execution"] for record in records),
                    "with_evidence":sum(record["evidence"] for record in records),
                    "requests":usage["requests_today"],"tokens":usage["tokens_today"],
                    "records":records}
        finally:
            store.ROOT = previous_root


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-provider", action="store_true", help="Autoriza chamadas reais à Groq.")
    parser.add_argument("--limit", type=int, default=67, choices=range(1,68), metavar="1-67")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    if not options.allow_provider:
        parser.error("O benchmark real requer --allow-provider.")
    if not os.environ.get("GROQ_API_KEY"):
        parser.error("GROQ_API_KEY não foi configurada no ambiente.")
    result = run(options.limit)
    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    print(payload, end="")
    if options.output:
        options.output.write_text(payload, encoding="utf-8")
    raise SystemExit(bool(result["outcomes"].get("provider_or_runtime_error")))


if __name__ == "__main__":
    main()
