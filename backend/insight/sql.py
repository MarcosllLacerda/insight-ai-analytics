"""Read-only SQL policy and disposable DuckDB workers."""
import json
import multiprocessing as mp
import os
import threading
import time

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

from . import store
from .analytics import safe_json

TIMEOUT = float(os.environ.get("INSIGHT_SQL_TIMEOUT", "12"))
MEMORY = os.environ.get("INSIGHT_SQL_MEMORY", "256MB")
MAX_ROWS = 1000
LOCK = threading.Lock()
SLOTS = threading.BoundedSemaphore(2)
RUNNING = {}
FUNCTIONS = set("""
    ABS AVG CAST CEIL CEILING COALESCE CONCAT COUNT CURRENT_DATE CURRENT_TIMESTAMP DATE DATE_ADD
    DATE_DIFF DATE_PART DATE_TRUNC DATEDIFF DENSE_RANK EXTRACT FIRST_VALUE FLOOR GREATEST ILIKE
    LAG LAST_VALUE LEAD LEAST LEFT LENGTH LOWER LTRIM MAX MEDIAN MIN MONTH NULLIF NTILE
    PERCENTILE_CONT PERCENTILE_DISC POWER QUANTILE_CONT RANK REGEXP_REPLACE REPLACE RIGHT ROUND
    ROW_NUMBER RTRIM SQRT STDDEV STDDEV_POP STDDEV_SAMP STRFTIME SUBSTR SUBSTRING SUM TRIM TRY_CAST
    UPPER VAR_POP VAR_SAMP VARIANCE YEAR CORR COVAR_POP COVAR_SAMP
    AND OR NOT CASE IF BETWEEN IN IS LIKE FILTER EXISTS ORDER GROUP_CONCAT LOG LN EXP
    CONCAT_WS TIME_TO_STR TIMESTAMP_TRUNC DATE_STR_TO_DATE TIME_STR_TO_TIME STR_TO_DATE DATE_SUB
    TS_OR_DS_TO_DATE TIMESTAMP_ADD TIMESTAMP_DIFF DATE_FROM_PARTS UNIX_DATE ANY_VALUE
""".split())


def validate(query, datasets):
    if len(query) > 16_000:
        raise ValueError("Consulta excede 16.000 caracteres.")
    nodes = [node for node in sqlglot.parse(query, read="duckdb") if node is not None]
    if len(nodes) != 1 or not isinstance(nodes[0], (exp.Select, exp.SetOperation)):
        raise ValueError("Somente uma consulta analítica SELECT é permitida.")
    tree = nodes[0]
    schema = {item["table_name"]: {col["name"]: "UNKNOWN" for col in item["schema"]} for item in datasets}
    used = set()
    for node in tree.walk():
        if isinstance(node, exp.With) and node.args.get("recursive"):
            raise ValueError("CTEs recursivas estão desabilitadas.")
        if isinstance(node, (exp.Into, exp.Command, exp.Parameter, exp.Placeholder, exp.Pivot, exp.Unnest)):
            raise ValueError("A consulta contém uma operação não autorizada.")
        if isinstance(node, exp.Func):
            name = node.name.upper() if isinstance(node, exp.Anonymous) else node.sql_name().upper()
            if name not in FUNCTIONS:
                raise ValueError(f"Função não autorizada: {name}.")
        if isinstance(node, exp.Table) and (
            not isinstance(node.this, exp.Identifier) or node.args.get("db") or node.args.get("catalog")
        ):
            raise ValueError("Use apenas tabelas do catálogo deste workspace.")
    for scope in traverse_scope(tree):
        for source in scope.sources.values():
            if isinstance(source, exp.Table):
                name = source.name.lower()
                if name not in schema:
                    raise ValueError(f"Tabela fora do catálogo deste workspace: {name}.")
                used.add(name)
    resolved = qualify(tree, dialect="duckdb", schema=schema, validate_qualify_columns=True)
    return resolved.sql(dialect="duckdb"), [item for item in datasets if item["table_name"] in used]


def _worker(channel, query, table_paths, limit, offset):
    import duckdb

    try:
        with duckdb.connect(config={
            "threads": "1", "memory_limit": MEMORY, "enable_external_access": "false",
            "autoload_known_extensions": "false", "autoinstall_known_extensions": "false",
            "allow_unsigned_extensions": "false", "max_temp_directory_size": "0B",
        }) as connection:
            if table_paths:
                import pyarrow.parquet as pq
                available = 128 * 1024 * 1024
                for name, file in table_paths:
                    parquet = pq.ParquetFile(file)
                    available -= sum(parquet.metadata.row_group(i).total_byte_size
                                     for i in range(parquet.metadata.num_row_groups))
                    if available < 0:
                        raise ValueError("As tabelas da consulta excedem 128 MiB antes da descompressão em memória.")
                    connection.register(name, parquet.read(use_threads=False))
            result = connection.execute(f"SELECT * FROM ({query}) AS insight_result LIMIT {limit + 1} OFFSET {offset}")
            columns = [item[0] for item in result.description]
            rows = result.fetchall()
            result = {"columns": columns, "rows": safe_json(rows[:limit]), "has_more": len(rows) > limit,
                      "returned_rows": min(len(rows), limit), "offset": offset, "limit": limit}
            encoded = json.dumps(result, default=str, ensure_ascii=False)
            if len(encoded.encode("utf-8")) > 4 * 1024 * 1024:
                raise ValueError("Resultado excede 4 MiB. Limite as linhas ou selecione menos colunas.")
            channel.send((True, json.loads(encoded)))
    except Exception as exc:
        message = str(exc) if isinstance(exc, ValueError) else "Falha na execução SQL. Revise os tipos, colunas e limites da consulta."
        channel.send((False, message))
    finally:
        channel.close()


def cancel(workspace, run_id):
    with LOCK:
        running = RUNNING.get((workspace, run_id))
        if running:
            running[1].set()
            if running[0].is_alive():
                running[0].terminate()
    return bool(running)


def execute(workspace, query, run_id=None, limit=100, offset=0, origin="manual"):
    run_id = run_id or store.identifier()
    start = time.monotonic()
    status = "failed"
    data = None
    evidence = {"datasets": [], "timeout_seconds": TIMEOUT, "memory_limit": MEMORY}
    try:
        try:
            normalized, tables = validate(query, store.datasets(workspace))
        except sqlglot.errors.SqlglotError as exc:
            raise ValueError("SQL inválido ou referência a coluna inexistente/ambígua.") from exc
        evidence["datasets"] = [
            {"id": x["id"], "table": x["table_name"], "version": x["version"], "hash": x["hash"]}
            for x in tables
        ]
        if not SLOTS.acquire(blocking=False):
            raise ValueError("O motor está ocupado. Tente novamente em instantes.")
        try:
            ctx = mp.get_context("spawn")
            receiver, sender = ctx.Pipe(duplex=False)
            process = ctx.Process(target=_worker, args=(
                sender, normalized, [(x["table_name"], str(store.path(x["id"]))) for x in tables], limit, offset,
            ), daemon=True)
            aborted = threading.Event()
            with LOCK:
                if (workspace, run_id) in RUNNING:
                    receiver.close()
                    sender.close()
                    raise ValueError("Identificador de consulta já em uso.")
                try:
                    process.start()
                except BaseException:
                    receiver.close()
                    sender.close()
                    raise
                RUNNING[workspace, run_id] = (process, aborted)
            sender.close()
            try:
                if not receiver.poll(TIMEOUT):
                    raise ValueError("A consulta atingiu o limite de tempo.")
                try:
                    success, payload = receiver.recv()
                except EOFError as exc:
                    if aborted.is_set():
                        raise ValueError("Consulta cancelada.") from exc
                    raise ValueError("A consulta foi interrompida pelo motor.") from exc
                if aborted.is_set():
                    raise ValueError("Consulta cancelada.")
                if not success:
                    raise ValueError(payload)
                data = payload
                status = "ok"
            finally:
                with LOCK:
                    RUNNING.pop((workspace, run_id), None)
                    if process.is_alive():
                        process.terminate()
                process.join(2)
                if process.is_alive():
                    process.kill()
                    process.join()
                process.close()
                receiver.close()
        finally:
            SLOTS.release()
    finally:
        duration = round(1000 * (time.monotonic() - start))
        with store.database() as db:
            db.execute("INSERT OR IGNORE INTO activity VALUES (?,?,?,?,?,?,?,?,?)",
                       (run_id, workspace, query, origin, store.now(), duration, status,
                        data["returned_rows"] if data else 0, json.dumps(evidence)))
    return {**data, "sql": query, "id": run_id, "duration_ms": duration, "evidence": evidence}
