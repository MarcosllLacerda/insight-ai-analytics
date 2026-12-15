import asyncio
import json
import logging
import math
import os
import re
import shutil
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

import polars as pl
from fastapi import (
    APIRouter,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import ai, analytics, imports, semantic, sql, store
from . import statistics as analysis_stats

UPLOAD_LIMIT = int(os.environ.get("INSIGHT_MAX_UPLOAD_MB", "32")) * 1024 * 1024
logger = logging.getLogger(__name__)


def launch_import(app, job):
    async def execute():
        return await run_in_threadpool(imports.process, job)

    task = asyncio.create_task(execute())
    app.state.import_tasks.add(task)

    def finished(completed):
        app.state.import_tasks.discard(completed)
        if not completed.cancelled() and completed.exception() is not None:
            logger.error("Falha no processamento do lote %s", job["id"], exc_info=completed.exception())

    task.add_done_callback(finished)
    return task


@asynccontextmanager
async def lifespan(app):
    await run_in_threadpool(store.init)
    app.state.import_tasks = set()
    for job in await run_in_threadpool(imports.recover):
        launch_import(app, job)
    try:
        yield
    finally:
        if app.state.import_tasks:
            await asyncio.gather(*app.state.import_tasks, return_exceptions=True)


app = FastAPI(title="Insight AI Analytics", version="0.1.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json")
api = APIRouter(prefix="/api")


class UploadLimit:
    def __init__(self, wrapped):
        self.app = wrapped

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].endswith("/datasets/import"):
            await self.app(scope, receive, send)
            return
        limit = 2 * UPLOAD_LIMIT + 65536
        announced = dict(scope["headers"]).get(b"content-length", b"")
        message = "O lote de arquivos excedeu o tamanho total permitido."
        if announced.isdigit() and int(announced) > limit:
            response = JSONResponse({"detail": message}, 413, headers={"X-Request-ID": store.identifier()})
            await response(scope, receive, send)
            return
        received = 0

        async def receive_bounded():
            nonlocal received
            event = await receive()
            received += len(event.get("body", b""))
            if received > limit:
                raise HTTPException(413, message)
            return event

        await self.app(scope, receive_bounded, send)


app.add_middleware(UploadLimit)


@app.middleware("http")
async def request_id(request: Request, call_next):
    request_id = store.identifier()
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "Origem de navegador não autorizada."}, 403,
                            headers={"X-Request-ID": request_id})
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Falha interna em %s", request_id)
        response = JSONResponse({"detail": "Erro interno ao processar a operação."}, 500)
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(ValueError)
async def value_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, 400)


class WorkspaceBody(BaseModel):
    name: str = Field(min_length=1, max_length=90)
    description: str = Field(default="", max_length=500)


class Preferences(BaseModel):
    number_format: Literal["pt-BR", "en-US"] = "pt-BR"
    date_format: Literal["pt-BR", "ISO"] = "pt-BR"
    chart_color: str = Field(default="#8b6cf6", pattern=r"^#[0-9a-fA-F]{6}$")
    ai_cache: bool = True
    mask_previews: bool = False
    restricted_columns: list[str] = Field(default_factory=list, max_length=160)


class DatasetEdit(BaseModel):
    description: str = Field(default="", max_length=600)
    tags: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=12)


class Operation(BaseModel):
    action: Literal["rename", "drop", "cast", "sort", "deduplicate", "normalize",
                    "fill", "filter", "calculate", "aggregate", "join", "union"]
    column: str = Field(default="", max_length=160)
    value: str | int | float | bool | None = None
    operator: Literal["add", "subtract", "multiply", "divide", "sum", "mean", "min", "max", "count"] | None = None
    other_column: str | None = None
    dataset_id: str | None = None
    output: str | None = None


class TransformBody(BaseModel):
    name: str = Field(min_length=1, max_length=90)
    operations: list[Operation] = Field(min_length=1, max_length=20)
    preview: bool = False


class SQLBody(BaseModel):
    sql: str = Field(min_length=1, max_length=16_000)
    id: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9-]{10,64}$")
    limit: int = Field(default=100, ge=1, le=1000)
    use_cache: bool = False
    offset: int = Field(default=0, ge=0, le=1_000_000)


class Question(BaseModel):
    dataset_id: str
    question: str = Field(min_length=3, max_length=1000)
    consent: bool = False


class Artifact(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    data: dict


ArtifactKind = Literal["query", "chart", "report", "metric", "rule", "conversation", "manifest"]


def require_workspace(workspace_id):
    found = store.workspace(workspace_id)
    if found is None:
        raise HTTPException(404, "Workspace não encontrado.")
    return found


def require_dataset(workspace_id, dataset_id):
    found = store.get_dataset(workspace_id, dataset_id)
    if found is None:
        raise HTTPException(404, "Dataset não encontrado neste workspace.")
    return found


def frame_for(dataset):
    return pl.read_parquet(store.path(dataset["id"]))


@lru_cache(maxsize=24)
def dataset_profile(dataset_id, digest):
    frame = pl.read_parquet(store.path(dataset_id))
    return {"profile": analytics.profile(frame), "overview": analytics.overview(frame)}


@api.get("/health")
def health():
    with store.database() as db:
        db.execute("SELECT 1").fetchone()
    return {"status": "ok", "engine": "DuckDB", "mode": "local"}


@api.get("/workspaces")
def list_workspaces():
    with store.database() as db:
        return [store.plain(row) for row in db.execute("SELECT * FROM workspaces ORDER BY created_at, rowid")]


@api.post("/workspaces", status_code=201)
def create_workspace(body: WorkspaceBody):
    workspace_id = store.identifier()
    with store.database() as db:
        db.execute("INSERT INTO workspaces (id,name,description,created_at) VALUES (?,?,?,?)",
                   (workspace_id, body.name, body.description, store.now()))
    return require_workspace(workspace_id)


@api.put("/workspaces/{wid}")
def update_workspace(wid: str, body: WorkspaceBody):
    require_workspace(wid)
    with store.database() as db:
        db.execute("UPDATE workspaces SET name=?, description=? WHERE id=?", (body.name, body.description, wid))
    return require_workspace(wid)


@api.delete("/workspaces/{wid}")
def delete_workspace(wid: str):
    require_workspace(wid)
    if wid == store.DEFAULT_WORKSPACE:
        raise ValueError("O workspace demonstrativo é preservado.")
    with store.database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("""SELECT 1 FROM import_jobs WHERE workspace_id=?
                      AND stage NOT IN ('completed','cancelled','failed') LIMIT 1""", (wid,)).fetchone():
            raise HTTPException(409, "Conclua ou cancele as importações antes de excluir o workspace.")
        ids = [row[0] for row in db.execute("SELECT id FROM datasets WHERE workspace_id=?", (wid,))]
        originals = [row[0] for row in db.execute(
            "SELECT o.id FROM dataset_originals o JOIN datasets d ON d.id=o.dataset_id WHERE d.workspace_id=?",
            (wid,),
        )]
        db.execute("DELETE FROM workspaces WHERE id=?", (wid,))
    for dataset_id in ids:
        store.path(dataset_id).unlink(missing_ok=True)
    for original_id in originals:
        store.original_path(original_id).unlink(missing_ok=True)
    return {"deleted": True}


@api.put("/workspaces/{wid}/preferences")
def update_preferences(wid: str, body: Preferences):
    require_workspace(wid)
    with store.database() as db:
        db.execute("UPDATE workspaces SET preferences=? WHERE id=?", (body.model_dump_json(), wid))
    return require_workspace(wid)


@api.get("/workspaces/{wid}/datasets")
def list_datasets(wid: str, search: str = ""):
    require_workspace(wid)
    search = search.casefold()
    return [item for item in store.datasets(wid) if search in " ".join(
        [item["name"], item["table_name"], item["description"], *item["tags"], *(x["name"] for x in item["schema"])]
    ).casefold()]


@api.post("/workspaces/{wid}/datasets/import")
async def import_datasets(
    wid: str, request: Request, files: Annotated[list[UploadFile], File()],
    preview: Annotated[bool, Form()] = False, delimiter: Annotated[str | None, Form()] = None,
    encoding: Annotated[str, Form()] = "utf-8", sheet: Annotated[str | None, Form()] = None,
    header: Annotated[bool, Form()] = True, column_types: Annotated[str | None, Form()] = None,
    run_id: Annotated[str | None, Form(pattern=r"^[a-zA-Z0-9-]{10,64}$")] = None,
    background: Annotated[bool, Form()] = False, retain_original: Annotated[bool, Form()] = False,
):
    require_workspace(wid)
    if len(files) > 10:
        raise ValueError("Envie no máximo 10 arquivos por lote.")
    types = json.loads(column_types) if column_types else None
    if types is not None and (not isinstance(types, dict) or not all(
        isinstance(kind, str) and kind in analytics.TYPES for kind in types.values()
    )):
        raise ValueError("Os tipos de coluna devem ser fornecidos como um objeto JSON com conversões válidas.")
    if encoding not in {"utf-8", "utf-8-sig", "latin-1", "cp1252"}:
        raise ValueError("Codificação não suportada.")

    options = {"preview": preview, "delimiter": delimiter, "encoding": encoding, "sheet": sheet,
               "header": header, "types": types, "retain_original": retain_original and not preview}
    job, created = await run_in_threadpool(imports.reserve, wid, run_id or store.identifier(), len(files), options)
    if not created:
        if background:
            return JSONResponse(imports.snapshot(job), status_code=202)
        if job["stage"] in imports.TERMINAL:
            return job["results"]
        raise HTTPException(409, "Identificador de importação em processamento.")
    try:
        job = await imports.stage(job, files, UPLOAD_LIMIT)
    except BaseException:
        await run_in_threadpool(imports.mark, job["id"], "failed")
        await run_in_threadpool(shutil.rmtree, imports.folder(job["id"]), True)
        raise
    finally:
        for file in files:
            await file.close()
    task = launch_import(request.app, job)
    if background:
        return JSONResponse(imports.snapshot(job), status_code=202)
    return await asyncio.shield(task)


@api.get("/workspaces/{wid}/imports")
def import_history(wid: str):
    require_workspace(wid)
    return imports.list_jobs(wid)


@api.get("/workspaces/{wid}/datasets/import/{run_id}/status")
def import_status(wid: str, run_id: str):
    require_workspace(wid)
    job = imports.find(wid, run_id)
    return imports.snapshot(job) if job else {"stage": "unavailable"}


@api.post("/workspaces/{wid}/datasets/import/{run_id}/cancel")
def cancel_import(wid: str, run_id: str):
    require_workspace(wid)
    return {"cancelled": imports.cancel(wid, run_id)}


@api.get("/workspaces/{wid}/datasets/{did}/originals")
def dataset_originals(wid: str, did: str):
    require_dataset(wid, did)
    return store.originals(wid, did)


@api.get("/workspaces/{wid}/datasets/{did}/originals/{oid}")
def download_original(wid: str, did: str, oid: str):
    require_dataset(wid, did)
    original = next((item for item in store.originals(wid, did) if item["id"] == oid), None)
    if original is None or not store.original_path(original["id"]).is_file():
        raise HTTPException(404, "Arquivo original não encontrado.")
    return FileResponse(store.original_path(original["id"]), filename=original["filename"],
                        media_type="application/octet-stream", headers={"X-Content-Type-Options": "nosniff"})


@api.delete("/workspaces/{wid}/datasets/{did}/originals/{oid}")
def delete_original(wid: str, did: str, oid: str):
    require_dataset(wid, did)
    with store.database() as db:
        removal = db.execute("DELETE FROM dataset_originals WHERE id=? AND dataset_id=?", (oid, did))
        if not removal.rowcount:
            raise HTTPException(404, "Arquivo original não encontrado.")
    store.original_path(oid).unlink(missing_ok=True)
    return {"deleted": True}


@api.patch("/workspaces/{wid}/datasets/{did}")
def update_dataset(wid: str, did: str, body: DatasetEdit):
    require_dataset(wid, did)
    with store.database() as db:
        db.execute("UPDATE datasets SET description=?, tags=? WHERE id=? AND workspace_id=?",
                   (body.description, json.dumps(body.tags), did, wid))
    return require_dataset(wid, did)


@api.delete("/workspaces/{wid}/datasets/{did}")
def delete_dataset(wid: str, did: str):
    dataset = require_dataset(wid, did)
    if dataset["synthetic"] and dataset["source"] == "demo":
        raise ValueError("Os datasets oficiais de demonstração são preservados.")
    with store.database() as db:
        db.execute("BEGIN IMMEDIATE")
        originals = [row[0] for row in db.execute("SELECT id FROM dataset_originals WHERE dataset_id=?", (did,))]
        db.execute("DELETE FROM datasets WHERE id=? AND workspace_id=?", (did, wid))
        db.execute("DELETE FROM sql_cache WHERE workspace_id=?", (wid,))
    store.path(did).unlink(missing_ok=True)
    for original_id in originals:
        store.original_path(original_id).unlink(missing_ok=True)
    return {"deleted": True}


@api.get("/workspaces/{wid}/datasets/{did}/preview")
def preview_dataset(wid: str, did: str, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                    search: str = Query("", max_length=120), sort: str = "", desc: bool = False):
    item = require_dataset(wid, did)
    prefs = require_workspace(wid)["preferences"]
    restricted = {name.casefold() for name in prefs.get("restricted_columns", [])}
    masked = {
        col["name"] for col in item["schema"]
        if prefs.get("mask_previews") and (col.get("potentially_sensitive") or col["name"].casefold() in restricted)
    }
    lazy = pl.scan_parquet(store.path(did))
    if search:
        predicates = [pl.col(x["name"]).cast(pl.String, strict=False).str.contains(search, literal=True)
                      for x in item["schema"] if x["name"] not in masked
                      and x["type"].startswith(("String", "Int", "Float", "Date"))]
        lazy = lazy.filter(pl.any_horizontal(*predicates) if predicates else pl.lit(False))
    if sort:
        if sort not in {x["name"] for x in item["schema"]} - masked:
            raise ValueError("Coluna indisponível para ordenação.")
        lazy = lazy.sort(sort, descending=desc, nulls_last=True)
    lazy = lazy.slice(offset, limit+1)
    if masked:
        lazy = lazy.with_columns(pl.lit("•••").alias(name) for name in masked)
    frame = lazy.collect()
    return {"columns": frame.columns, "rows": analytics.safe_json(frame.head(limit).rows()), "offset": offset,
            "total": item["rows"] if not search else None, "has_more": frame.height > limit,
            "masked_columns": sorted(masked)}


@api.get("/workspaces/{wid}/datasets/{did}/relationships")
def relationships(wid: str, did: str, suggest: bool = False):
    dataset = require_dataset(wid, did)
    confirmed = [item for item in semantic.saved_relationships(wid)
                 if did in (item["data"]["child_id"], item["data"]["parent_id"])]
    return {"confirmed": confirmed, "suggestions": semantic.suggestions(wid, dataset) if suggest else []}


@api.post("/workspaces/{wid}/relationships", status_code=201)
def create_relationship(wid: str, body: semantic.Relationship):
    child = require_dataset(wid, body.child_id)
    parent = require_dataset(wid, body.parent_id)
    spec = semantic.validate_relationship(child, parent, body.model_dump())
    with store.database() as db:
        db.execute("BEGIN IMMEDIATE")
        for dataset in (child, parent):
            if not db.execute("SELECT 1 FROM datasets WHERE workspace_id=? AND id=?",
                              (wid, dataset["id"])).fetchone():
                raise HTTPException(409, "Uma das fontes do relacionamento foi removida.")
        existing = db.execute("""
            SELECT * FROM artifacts WHERE workspace_id=? AND kind='relationship'
            AND json_extract(data,'$.child_id')=? AND json_extract(data,'$.child_column')=?
            AND json_extract(data,'$.parent_id')=? AND json_extract(data,'$.parent_column')=?
        """, (wid, *semantic.fingerprint(spec))).fetchone()
        if existing is not None:
            return store.plain(existing)
        return store.add_artifact(wid, "relationship", "Relacionamento validado", spec, db=db)


@api.delete("/workspaces/{wid}/relationships/{rid}")
def delete_relationship(wid: str, rid: str):
    require_workspace(wid)
    with store.database() as db:
        deleted = db.execute("DELETE FROM artifacts WHERE workspace_id=? AND id=? AND kind='relationship'",
                             (wid, rid))
        if not deleted.rowcount:
            raise HTTPException(404, "Relacionamento não encontrado.")
    return {"deleted": True}


@api.get("/workspaces/{wid}/datasets/{did}/profile")
def profile_dataset(wid: str, did: str):
    item = require_dataset(wid, did)
    return dataset_profile(did, item["hash"])


@api.get("/workspaces/{wid}/datasets/{did}/statistics")
def statistics(wid: str, did: str):
    item = require_dataset(wid, did)
    frame = frame_for(item)
    return {"correlations": analytics.correlations(frame), "temporal": analytics.overview(frame)}


@api.get("/workspaces/{wid}/datasets/{did}/statistics/compare")
def compare_statistics(wid: str, did: str, method: Literal["pearson", "spearman", "covariance",
                       "welch", "mann_whitney", "chi_square"], x: str, y: str,
                       group_a: str | None = None, group_b: str | None = None):
    return analysis_stats.compare(frame_for(require_dataset(wid, did)), method, x, y, group_a, group_b)


@api.get("/workspaces/{wid}/datasets/{did}/anomalies")
def anomalies(wid: str, did: str, column: str, method: Literal["iqr", "z_score", "modified_z"],
              sensitivity: float = Query(1.5, gt=0, le=10)):
    return analysis_stats.outliers(frame_for(require_dataset(wid, did)), column, method, sensitivity)


@api.get("/workspaces/{wid}/datasets/{did}/temporal")
def temporal(wid: str, did: str, date_column: str, metric: str | None = None,
             grain: Literal["day", "week", "month", "quarter", "year"] = "month"):
    return analysis_stats.temporal(frame_for(require_dataset(wid, did)), date_column, metric, grain)


@api.get("/workspaces/{wid}/datasets/{did}/quality")
def quality(wid: str, did: str):
    item = require_dataset(wid, did)
    rules = [x for x in store.artifacts(wid, "rule") if x["data"].get("dataset_id") == did]
    return analytics.quality(frame_for(item), rules)


@api.post("/workspaces/{wid}/datasets/{did}/transform")
def transform_dataset(wid: str, did: str, body: TransformBody):
    item = require_dataset(wid, did)
    joins = {op.dataset_id: require_dataset(wid, op.dataset_id)
             for op in body.operations if op.action in {"join", "union"} and op.dataset_id}
    if any(op.action in {"join", "union"} and op.dataset_id is None for op in body.operations):
        raise ValueError("Selecione a segunda tabela.")
    try:
        frame = analytics.transform(frame_for(item), body.operations,
                                    {key: frame_for(value) for key, value in joins.items()})
    except (KeyError, TypeError, pl.exceptions.PolarsError) as exc:
        raise ValueError("Transformação incompatível com as colunas ou os tipos selecionados.") from exc
    if body.preview:
        return {"columns": frame.columns, "rows": analytics.safe_json(frame.head(15).rows()), "total": frame.height}
    trace = {"source_id": did, "source_version": item["version"], "source_hash": item["hash"],
             "operations": [x.model_dump() for x in body.operations], "execution_id": store.identifier(),
             "executed_at": store.now(),
             "additional_sources": [{"id": x["id"], "version": x["version"], "hash": x["hash"]}
                                    for x in joins.values()]}
    return store.save_frame(wid, body.name, body.name, frame, "transform", item["synthetic"], trace)


@api.post("/workspaces/{wid}/sql")
def execute_sql(wid: str, body: SQLBody):
    require_workspace(wid)
    return sql.execute(wid, body.sql, body.id, body.limit, body.offset, use_cache=body.use_cache)


@api.post("/workspaces/{wid}/sql/{run_id}/cancel")
def cancel_sql(wid: str, run_id: str):
    require_workspace(wid)
    return {"cancelled": sql.cancel(wid, run_id)}


@api.get("/workspaces/{wid}/history")
def history(wid: str, limit: int = Query(25, ge=1, le=150)):
    require_workspace(wid)
    with store.database() as db:
        return [store.plain(x) for x in db.execute(
            "SELECT * FROM activity WHERE workspace_id=? ORDER BY created_at DESC,rowid DESC LIMIT ?", (wid, limit),
        )]


@api.get("/workspaces/{wid}/artifacts/{kind}")
def list_artifacts(wid: str, kind: ArtifactKind):
    require_workspace(wid)
    items = store.artifacts(wid, kind)
    if kind not in {"query", "chart", "report", "conversation"}:
        return items
    datasets = {item["id"]: item for item in store.datasets(wid)}
    for item in items:
        data = item["data"]
        sources = data.get("sources")
        if kind == "conversation":
            sources = (data.get("result") or {}).get("evidence", {}).get("datasets")
        item["source_status"] = source_status(sources, datasets)
    return items


def source_status(sources, datasets):
    if not isinstance(sources, list):
        return "untracked"
    for source in sources:
        if not isinstance(source, dict) or not isinstance(source.get("id"), str):
            return "untracked"
        current = datasets.get(source["id"])
        if current is None or current["hash"] != source.get("hash") or current["version"] != source.get("version"):
            return "stale"
    return "current"


def validate_artifact(wid, kind, data):
    data.pop("sources", None)
    if len(json.dumps(data).encode()) > 20_000:
        raise ValueError("O documento excede o tamanho permitido.")
    dataset_id = data.get("dataset_id")
    if kind == "chart" and not dataset_id:
        raise ValueError("Informe o dataset da visualização.")
    if dataset_id:
        dataset = require_dataset(wid, dataset_id)
        if kind == "chart":
            chart_columns = {item["name"] for item in dataset["schema"]}
            if data.get("x") not in chart_columns or data.get("metric") not in chart_columns | {"*"}:
                raise ValueError("Eixos inválidos para este dataset.")
            if data.get("type") not in {"bar", "line", "area", "pie"} or data.get("aggregation") not in {"count", "sum", "avg"}:
                raise ValueError("Configuração de gráfico inválida.")
            if not isinstance(data.get("color"), str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", data["color"]):
                raise ValueError("Informe uma cor hexadecimal válida.")
            if data["metric"] == "*" and data["aggregation"] != "count":
                raise ValueError("A métrica Registros admite apenas contagem.")
            data["sources"] = [{"id": dataset["id"], "version": dataset["version"], "hash": dataset["hash"]}]
    if kind == "report" and "sections" in data:
        sections = data["sections"]
        if not isinstance(sections, list) or len(sections) > 12 or not all(
            isinstance(section, dict) and set(section) == {"title", "body"}
            and isinstance(section["title"], str) and 1 <= len(section["title"].strip()) <= 120
            and isinstance(section["body"], str) and len(section["body"]) <= 2400
            for section in sections
        ):
            raise ValueError("Use até 12 seções com título e texto válidos.")
    if kind in {"query", "report"} and data.get("sql"):
        try:
            _, tables = sql.validate(data["sql"], store.datasets(wid))
        except Exception as exc:
            raise ValueError("O documento contém uma consulta inválida.") from exc
        data["sources"] = [{"id": item["id"], "version": item["version"], "hash": item["hash"]} for item in tables]
    if kind == "metric":
        if not dataset_id:
            raise ValueError("Selecione o dataset da métrica.")
        semantic.validate_metric(data, dataset)
    if kind == "rule":
        rule = data.get("rule")
        column = data.get("column")
        if not dataset_id or not isinstance(column, str) or column not in semantic.columns(dataset):
            raise ValueError("Selecione uma coluna válida para a regra.")
        if not isinstance(rule, str) or rule not in {"not_null", "unique", "range", "allowed_values", "pattern"}:
            raise ValueError("Regra inválida.")
        dtype = semantic.columns(dataset)[column]["type"]
        if rule == "range":
            low, high = data.get("min"), data.get("max")
            if not re.match(r"^(?:U?Int|Float|Decimal)", dtype):
                raise ValueError("Intervalo exige uma coluna numérica.")
            if any(type(value) not in (int, float) or not math.isfinite(value) for value in (low, high)) or low > high:
                raise ValueError("Informe um intervalo numérico válido.")
        if rule in {"allowed_values", "pattern"} and dtype != "String":
            raise ValueError("Esta regra exige uma coluna textual.")
        if rule == "allowed_values":
            values = data.get("values")
            if not isinstance(values, list) or not 1 <= len(values) <= 100 or not all(
                isinstance(value, str) and len(value) <= 160 for value in values
            ):
                raise ValueError("Informe de um a 100 valores textuais permitidos.")
        if rule == "pattern":
            pattern = data.get("pattern")
            if not isinstance(pattern, str) or not 1 <= len(pattern) <= 200:
                raise ValueError("Informe uma expressão regular de até 200 caracteres.")
            try:
                pl.Series([""]).str.contains(pattern)
            except pl.exceptions.PolarsError as exc:
                raise ValueError("Expressão regular inválida.") from exc


@api.post("/workspaces/{wid}/artifacts/{kind}", status_code=201)
def create_artifact(wid: str, kind: ArtifactKind, body: Artifact):
    require_workspace(wid)
    if kind in {"conversation", "manifest"}:
        raise HTTPException(405, "Tipo de documento somente para leitura.")
    validate_artifact(wid, kind, body.data)
    return store.add_artifact(wid, kind, body.title, body.data)


@api.put("/workspaces/{wid}/artifacts/{kind}/{aid}")
def update_artifact(wid: str, kind: ArtifactKind, aid: str, body: Artifact):
    require_workspace(wid)
    if kind in {"conversation", "manifest"}:
        raise HTTPException(405, "Tipo de documento somente para leitura.")
    validate_artifact(wid, kind, body.data)
    with store.database() as db:
        result = db.execute("UPDATE artifacts SET title=?,data=? WHERE id=? AND workspace_id=? AND kind=?",
                            (body.title, json.dumps(body.data), aid, wid, kind))
        if not result.rowcount:
            raise HTTPException(404, "Documento não encontrado.")
        return store.plain(db.execute("SELECT * FROM artifacts WHERE id=?", (aid,)).fetchone())


@api.post("/workspaces/{wid}/metrics/{mid}/execute")
def execute_metric(wid: str, mid: str):
    require_workspace(wid)
    with store.database() as db:
        metric = store.plain(db.execute("SELECT * FROM artifacts WHERE workspace_id=? AND id=? AND kind='metric'",
                                        (wid, mid)).fetchone())
    if metric is None:
        raise HTTPException(404, "Métrica não encontrada.")
    dataset = require_dataset(wid, metric["data"]["dataset_id"])
    return sql.execute(wid, semantic.metric_sql(metric, dataset), limit=1, origin="metric")


@api.get("/workspaces/{wid}/ai/status")
def ai_status(wid: str):
    require_workspace(wid)
    return ai.usage(wid)


@api.post("/workspaces/{wid}/ai")
def ai_analysis(wid: str, body: Question):
    dataset = require_dataset(wid, body.dataset_id)
    return ai.analyze(wid, dataset, body.question, body.consent)


app.include_router(api)

frontend_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if frontend_dir.is_dir():
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
