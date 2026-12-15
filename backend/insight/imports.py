"""Durable import batches for the single-process API."""
import hashlib
import json
import logging
import shutil
from pathlib import Path
from uuid import UUID, uuid5
from zipfile import BadZipFile

import polars as pl

from . import ingestion, store

logger = logging.getLogger(__name__)
TERMINAL = ("completed", "cancelled", "failed")
BLOCK_SIZE = 256 * 1024


class ImportCancelled(ValueError):
    def __init__(self):
        super().__init__("Importação cancelada.")


def folder(job_id):
    return store.ROOT / "imports" / job_id


def _job(row):
    if row is None:
        return None
    result = dict(row)
    for key in ("options", "files", "results"):
        result[key] = json.loads(result[key])
    return result


def find(workspace, run_id):
    with store.database() as db:
        return _job(db.execute("SELECT * FROM import_jobs WHERE workspace_id=? AND run_id=?",
                               (workspace, run_id)).fetchone())


def list_jobs(workspace):
    with store.database() as db:
        return [snapshot(_job(row), include_results=False) for row in db.execute(
            "SELECT * FROM import_jobs WHERE workspace_id=? ORDER BY created_at DESC, rowid DESC LIMIT 20",
            (workspace,),
        )]


def reserve(workspace, run_id, total, options):
    with store.database() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = _job(db.execute("SELECT * FROM import_jobs WHERE workspace_id=? AND run_id=?",
                                   (workspace, run_id)).fetchone())
        if existing is not None:
            return existing, False
        if not db.execute("SELECT 1 FROM workspaces WHERE id=?", (workspace,)).fetchone():
            raise ValueError("Workspace não encontrado.")
        active = db.execute(
            "SELECT COUNT(*) FROM import_jobs WHERE stage NOT IN ('completed','cancelled','failed')"
        ).fetchone()[0]
        if active >= 2:
            raise ValueError("Há dois lotes em processamento. Tente novamente em instantes.")
        job_id = store.identifier()
        stamp = store.now()
        db.execute("""INSERT INTO import_jobs
            (id,workspace_id,run_id,stage,options,total,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)""",
                   (job_id, workspace, run_id, "staging", json.dumps(options), total, stamp, stamp))
        # Keep bounded history per workspace. Active jobs are always retained.
        db.execute("""
            DELETE FROM import_jobs WHERE workspace_id=? AND stage IN ('completed','cancelled','failed')
            AND id NOT IN (
                SELECT id FROM import_jobs WHERE workspace_id=? AND stage IN ('completed','cancelled','failed')
                ORDER BY created_at DESC, rowid DESC LIMIT 19
            )
        """, (workspace, workspace))
        return _job(db.execute("SELECT * FROM import_jobs WHERE id=?", (job_id,)).fetchone()), True


def snapshot(job, include_results=True):
    visible = {
        "run_id": job["run_id"], "total": job["total"], "completed": len(job["results"]),
        "filename": job["filename"], "stage": job["stage"], "preview": job["options"]["preview"],
        "cancel_requested": bool(job["cancel_requested"]),
        "updated_at": job["updated_at"],
    }
    if include_results:
        visible["results"] = job["results"]
    return visible


def check(job_id, db=None):
    if db is None:
        with store.database() as connection:
            return check(job_id, connection)
    row = db.execute("SELECT stage,cancel_requested FROM import_jobs WHERE id=?", (job_id,)).fetchone()
    if row is None or row["cancel_requested"] or row["stage"] == "cancelled":
        raise ImportCancelled()


def cancel(workspace, run_id):
    with store.database() as db:
        result = db.execute("""UPDATE import_jobs SET cancel_requested=1,updated_at=?
            WHERE workspace_id=? AND run_id=? AND stage NOT IN ('completed','cancelled','failed')""",
                            (store.now(), workspace, run_id))
        return bool(result.rowcount)


def error_record(name, message, cancelled=False):
    result = {"filename": name, "accepted": 0, "rejected": None, "error": message}
    if cancelled:
        result["cancelled"] = True
    return result


def mark(job_id, stage, filename=""):
    with store.database() as db:
        db.execute("UPDATE import_jobs SET stage=?, filename=?, updated_at=? WHERE id=?",
                   (stage, filename, store.now(), job_id))


def attach_original(db, dataset_id, source, item, cleanup):
    existing = db.execute("SELECT 1 FROM dataset_originals WHERE dataset_id=? AND hash=?",
                          (dataset_id, item["hash"])).fetchone()
    if existing:
        return
    original_id = uuid5(UUID(dataset_id), item["hash"]).hex
    target = store.original_path(original_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    try:
        shutil.copyfile(source, temporary)
        temporary.replace(target)
        cleanup.append(target)
        db.execute("INSERT INTO dataset_originals VALUES (?,?,?,?,?,?)",
                   (original_id, dataset_id, item["name"], item["hash"], item["bytes"], store.now()))
    finally:
        temporary.unlink(missing_ok=True)


def save_progress(job, previous_results, record, item=None, prepared=None, schema=None):
    cleanup = []
    try:
        with store.database() as db:
            db.execute("BEGIN IMMEDIATE")
            check(job["id"], db)
            if prepared is not None:
                name = Path(item["name"]).stem
                # The prepared file is moved only when the catalog publishes a new dataset.
                dataset_id = uuid5(UUID(job["id"]), item["file"]).hex
                dataset = store.save_prepared(db, job["workspace_id"], name, name, prepared, schema,
                                              record["accepted"], "upload", dataset_id=dataset_id)
                if not prepared.exists():
                    cleanup.append(store.path(dataset["id"]))
                if job["options"]["retain_original"]:
                    attach_original(db, dataset["id"], folder(job["id"]) / item["file"], item, cleanup)
                record["dataset"] = dataset
                record["original_retained"] = job["options"]["retain_original"]
            results = [*previous_results, record]
            db.execute("UPDATE import_jobs SET results=?,updated_at=? WHERE id=?",
                       (json.dumps(results, ensure_ascii=False, default=str), store.now(), job["id"]))
            return results
    except BaseException:
        for path in cleanup:
            path.unlink(missing_ok=True)
        raise


def process(job):
    job_id = job["id"]
    options = job["options"]
    results = job["results"]
    location = folder(job_id)
    name = ""
    outcome = "completed"
    try:
        check(job_id)
        for item in job["files"][len(results):]:
            name = item["name"]
            target = location / "prepared.parquet"
            check(job_id)
            mark(job_id, "parsing", name)
            try:
                if item.get("error"):
                    raise ValueError(item["error"])
                destination = None if options["preview"] else target
                record, schema = ingestion.prepare(location / item["file"], destination, name, options,
                                                   lambda: check(job_id))
            except ImportCancelled:
                raise
            except (ValueError, KeyError, TypeError, BadZipFile, OSError, pl.exceptions.PolarsError) as exc:
                message = str(exc) if type(exc) is ValueError else "Formato inválido ou tipos incompatíveis."
                record, schema, destination = error_record(name, message), None, None
            except Exception:
                record = error_record(name, "O arquivo não pôde ser interpretado no formato informado.")
                schema, destination = None, None
            try:
                mark(job_id, "saving", name)
                results = save_progress(job, results, record, item, destination, schema)
            finally:
                target.unlink(missing_ok=True)
    except ImportCancelled as exc:
        if name:
            results.append(error_record(name, str(exc), cancelled=True))
        outcome = "cancelled"
    except Exception:
        logger.exception("Falha na publicação do lote %s", job_id)
        results.append(error_record(name, "Falha ao publicar a importação."))
        outcome = "failed"
    with store.database() as db:
        db.execute("UPDATE import_jobs SET stage=?, filename='', results=?, updated_at=? WHERE id=?",
                   (outcome, json.dumps(results, ensure_ascii=False, default=str), store.now(), job_id))
    shutil.rmtree(location, ignore_errors=True)
    return results


def recover():
    with store.database() as db:
        # A stage with no committed upload manifest needs a new submission.
        db.execute("UPDATE import_jobs SET stage='failed', results=?, updated_at=? WHERE stage='staging'",
                   (json.dumps([error_record("", "O envio foi interrompido. Selecione os arquivos novamente.")]),
                    store.now()))
        pending = [_job(row) for row in db.execute(
            "SELECT * FROM import_jobs WHERE stage IN ('queued','parsing','saving') ORDER BY created_at, rowid"
        )]
        finished = [row[0] for row in db.execute(
            "SELECT id FROM import_jobs WHERE stage IN ('completed','cancelled','failed')"
        )]
    for job_id in finished:
        shutil.rmtree(folder(job_id), ignore_errors=True)
    return pending


def queue(job_id, files):
    with store.database() as db:
        db.execute("UPDATE import_jobs SET stage='queued', files=?, updated_at=? WHERE id=?",
                   (json.dumps(files, ensure_ascii=False), store.now(), job_id))
        return _job(db.execute("SELECT * FROM import_jobs WHERE id=?", (job_id,)).fetchone())


async def stage(job, uploads, limit):
    location = folder(job["id"])
    location.mkdir(parents=True, exist_ok=True)
    files = []
    for index, file in enumerate(uploads):
        name = Path((file.filename or "dataset").replace("\\", "/")).name[:180]
        filename = f"{index}.upload"
        target = location / filename
        digest = hashlib.sha256()
        size = 0
        with target.open("wb") as out:
            while data := await file.read(BLOCK_SIZE):
                size += len(data)
                if size > limit:
                    break
                digest.update(data)
                out.write(data)
        if size > limit:
            target.unlink(missing_ok=True)
            files.append({"name": name, "error": f"Arquivo excede {limit // 1024 // 1024} MiB."})
        else:
            files.append({"name": name, "file": filename, "hash": digest.hexdigest(), "bytes": size})
    return queue(job["id"], files)
