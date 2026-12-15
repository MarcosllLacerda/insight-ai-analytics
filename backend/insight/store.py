import hashlib
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import polars as pl

from .demo import LABELS, manifest, sources

DEFAULT_WORKSPACE = "demo"
ROOT = Path(os.environ.get("INSIGHT_DATA_DIR", ".insight")).resolve()


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def identifier():
    return uuid4().hex


def slug(value):
    return re.sub(r"[^a-z0-9_]+", "_", value.lower()).strip("_")[:42] or "dataset"


@contextmanager
def database():
    ROOT.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(ROOT / "metadata.db", timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init():
    with database() as db:
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS workspaces (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
                preferences TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS datasets (
                id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                name TEXT NOT NULL, table_name TEXT NOT NULL, source TEXT NOT NULL,
                synthetic INTEGER NOT NULL, version INTEGER NOT NULL, rows INTEGER NOT NULL,
                schema TEXT NOT NULL, bytes INTEGER NOT NULL, hash TEXT NOT NULL,
                created_at TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
                tags TEXT NOT NULL DEFAULT '[]', lineage TEXT,
                UNIQUE(workspace_id, table_name), UNIQUE(workspace_id, hash)
            );
            CREATE TABLE IF NOT EXISTS artifacts (
                id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                kind TEXT NOT NULL, title TEXT NOT NULL, data TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS artifact_lookup ON artifacts(workspace_id, kind, created_at);
            CREATE TABLE IF NOT EXISTS activity (
                id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                sql TEXT NOT NULL, origin TEXT NOT NULL, created_at TEXT NOT NULL, duration_ms INTEGER NOT NULL,
                status TEXT NOT NULL, returned_rows INTEGER NOT NULL, evidence TEXT NOT NULL
            );
        """)
        db.execute("INSERT OR IGNORE INTO workspaces (id,name,description,created_at) VALUES (?,?,?,?)",
                   (DEFAULT_WORKSPACE, "Workspace Demo", "Ambiente local com dados sintéticos", now()))
        seeded = db.execute("SELECT 1 FROM artifacts WHERE id='demo-seeded'").fetchone()
        if not seeded:
            frames = sources()
            for name, frame in frames.items():
                save_frame(DEFAULT_WORKSPACE, LABELS[name], name, frame, "demo", True, db=db)
            add_artifact(DEFAULT_WORKSPACE, "report", "Resumo de vendas", {
                "description": "Relatório demonstrativo com dados sintéticos.",
                "sql": "SELECT category, COUNT(*) AS records, ROUND(SUM(revenue),2) AS revenue FROM retail_sales GROUP BY category ORDER BY revenue DESC",
            }, db=db)
            demo = manifest(frames)
            db.execute("INSERT INTO artifacts VALUES (?,?,?,?,?,?)",
                       ("demo-seeded", DEFAULT_WORKSPACE, "manifest", "Dados sintéticos", json.dumps(demo), now()))


def plain(row):
    if row is None:
        return None
    result = dict(row)
    for key in ("schema", "tags", "lineage", "preferences", "data", "evidence"):
        if result.get(key) is not None:
            result[key] = json.loads(result[key])
    if "synthetic" in result:
        result["synthetic"] = bool(result["synthetic"])
    return result


def workspace(workspace_id):
    with database() as db:
        return plain(db.execute("SELECT * FROM workspaces WHERE id=?", (workspace_id,)).fetchone())


def datasets(workspace_id):
    with database() as db:
        return [plain(r) for r in db.execute(
            "SELECT * FROM datasets WHERE workspace_id=? ORDER BY created_at, rowid", (workspace_id,)
        )]


def get_dataset(workspace_id, dataset_id):
    with database() as db:
        return plain(db.execute("SELECT * FROM datasets WHERE workspace_id=? AND id=?", (workspace_id, dataset_id)).fetchone())


def path(dataset_id):
    return ROOT / "parquet" / f"{dataset_id}.parquet"


def save_frame(workspace_id, name, table_name, frame, source, synthetic=False, lineage=None, db=None):
    if db is None:
        with database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            return save_frame(workspace_id, name, table_name, frame, source, synthetic, lineage, connection)
    dataset_id = identifier()
    target = path(dataset_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    try:
        frame.write_parquet(tmp)
        with tmp.open("rb") as handle:
            file_hash = hashlib.file_digest(handle, "sha256").hexdigest()
        if not lineage:
            existing = db.execute(
                "SELECT * FROM datasets WHERE workspace_id=? AND hash=?", (workspace_id, file_hash)
            ).fetchone()
            if existing:
                return plain(existing)
        digest = hashlib.sha256(f"{file_hash}:{dataset_id}".encode()).hexdigest() if lineage else file_hash
        proposed = slug(table_name)
        normalized = proposed if not proposed[0].isdigit() else "data_" + proposed
        counter = 1
        candidate = normalized
        while db.execute("SELECT 1 FROM datasets WHERE workspace_id=? AND table_name=?",
                         (workspace_id, candidate)).fetchone():
            counter += 1
            candidate = f"{normalized}_{counter}"
        sensitive_names = re.compile(r"(?:email|e_mail|telefone|phone|password|secret|api_key|cpf|cnpj|address|endere[cç]o|card_number)")
        schema = [
            {"name": col, "type": str(dtype), "potentially_sensitive": bool(sensitive_names.search(col.casefold())),
             "role": "identifier" if col == "id" or col.endswith("_id") else
                     "temporal" if dtype in (pl.Date, pl.Datetime) else
                     "numeric" if dtype.is_numeric() else "categorical"}
            for col, dtype in frame.schema.items()
        ]
        record = (dataset_id, workspace_id, name, candidate, source, int(synthetic),
                  lineage["source_version"] + 1 if lineage else 1, frame.height,
                  json.dumps(schema), tmp.stat().st_size, digest, now(),
                  json.dumps(lineage) if lineage else None)
        tmp.replace(target)
        db.execute("""INSERT INTO datasets
            (id,workspace_id,name,table_name,source,synthetic,version,rows,schema,bytes,hash,created_at,lineage)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", record)
        return plain(db.execute("SELECT * FROM datasets WHERE id=?", (dataset_id,)).fetchone())
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    finally:
        tmp.unlink(missing_ok=True)


def add_artifact(workspace_id, kind, title, data, db=None):
    if db is None:
        with database() as connection:
            return add_artifact(workspace_id, kind, title, data, connection)
    item = {"id": identifier(), "workspace_id": workspace_id, "kind": kind,
            "title": title, "data": data, "created_at": now()}
    db.execute("INSERT INTO artifacts VALUES (?,?,?,?,?,?)",
               (item["id"], workspace_id, kind, title, json.dumps(data, default=str), item["created_at"]))
    return item


def artifacts(workspace_id, kind):
    with database() as db:
        return [plain(row) for row in db.execute(
            "SELECT * FROM artifacts WHERE workspace_id=? AND kind=? ORDER BY created_at DESC, rowid DESC LIMIT 150",
            (workspace_id, kind)
        )]
