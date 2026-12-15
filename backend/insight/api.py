import csv
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from zipfile import BadZipFile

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
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import ai, analytics, imports, sql, store
from . import statistics as analysis_stats

UPLOAD_LIMIT = int(os.environ.get("INSIGHT_MAX_UPLOAD_MB", "32")) * 1024 * 1024
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app):
    await run_in_threadpool(store.init)
    yield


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
        ids = [row[0] for row in db.execute("SELECT id FROM datasets WHERE workspace_id=?", (wid,))]
        db.execute("DELETE FROM workspaces WHERE id=?", (wid,))
    for dataset_id in ids:
        store.path(dataset_id).unlink(missing_ok=True)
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
    wid: str, files: Annotated[list[UploadFile], File()], preview: Annotated[bool, Form()] = False,
    delimiter: Annotated[str | None, Form()] = None, encoding: Annotated[str, Form()] = "utf-8",
    sheet: Annotated[str | None, Form()] = None, header: Annotated[bool, Form()] = True,
    column_types: Annotated[str | None, Form()] = None,
    run_id: Annotated[str | None, Form(pattern=r"^[a-zA-Z0-9-]{10,64}$")] = None,
):
    require_workspace(wid)
    if len(files) > 10:
        raise ValueError("Envie no máximo 10 arquivos por lote.")
    types = json.loads(column_types) if column_types else None
    if types is not None and not isinstance(types, dict):
        raise ValueError("Os tipos de coluna devem ser fornecidos como um objeto JSON.")
    if encoding not in {"utf-8", "utf-8-sig", "latin-1", "cp1252"}:
        raise ValueError("Codificação não suportada.")
    run_id = run_id or store.identifier()
    job = imports.register(wid, run_id, len(files))
    results = []
    try:
        for file in files:
            name = Path((file.filename or "dataset").replace("\\", "/")).name[:180]
            job.filename = name
            job.stage = "reading"
            try:
                job.check()
                raw = await file.read(UPLOAD_LIMIT + 1)
                if len(raw) > UPLOAD_LIMIT:
                    raise ValueError(f"Arquivo excede {UPLOAD_LIMIT // 1024 // 1024} MiB.")
                job.stage = "parsing"
                frame = await run_in_threadpool(analytics.parse_file, name, raw, delimiter, encoding,
                                                sheet, header, types, job.check)
                job.check()
                record = {"filename": name, "accepted": frame.height, "rejected": 0,
                          "transformed": frame.height if types else 0,
                          "schema": {key: str(value) for key, value in frame.schema.items()},
                          "sample": analytics.safe_json(frame.head(12).to_dicts())}
                if not preview:
                    job.stage = "saving"
                    record["dataset"] = await run_in_threadpool(
                        job.publish, wid, Path(name).stem, Path(name).stem, frame, "upload",
                    )
                results.append(record)
            except imports.ImportCancelled as exc:
                results.append({"filename": name, "accepted": 0, "rejected": None, "error": str(exc),
                                "cancelled": True})
                break
            except (ValueError, KeyError, TypeError, csv.Error, BadZipFile, OSError, pl.exceptions.PolarsError) as exc:
                message = str(exc) if type(exc) is ValueError else "Formato inválido ou tipos incompatíveis."
                results.append({"filename": name, "accepted": 0, "rejected": None, "error": message})
            except Exception:
                results.append({"filename": name, "accepted": 0, "rejected": None,
                                "error": "O arquivo não pôde ser interpretado no formato informado."})
            job.completed += 1
        return results
    finally:
        imports.finish(wid, run_id)
        for file in files:
            await file.close()


@api.get("/workspaces/{wid}/datasets/import/{run_id}/status")
def import_status(wid: str, run_id: str):
    require_workspace(wid)
    job = imports.find(wid, run_id)
    return job.snapshot() if job else {"stage": "unavailable"}


@api.post("/workspaces/{wid}/datasets/import/{run_id}/cancel")
def cancel_import(wid: str, run_id: str):
    require_workspace(wid)
    job = imports.find(wid, run_id)
    if job:
        job.cancel()
    return {"cancelled": job is not None}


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
        db.execute("DELETE FROM datasets WHERE id=? AND workspace_id=?", (did, wid))
    store.path(did).unlink(missing_ok=True)
    return {"deleted": True}


@api.get("/workspaces/{wid}/datasets/{did}/preview")
def preview_dataset(wid: str, did: str, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                    search: str = Query("", max_length=120), sort: str = "", desc: bool = False):
    item = require_dataset(wid, did)
    lazy = pl.scan_parquet(store.path(did))
    if search:
        predicates = [pl.col(x["name"]).cast(pl.String, strict=False).str.contains(search, literal=True)
                      for x in item["schema"] if x["type"].startswith(("String", "Int", "Float", "Date"))]
        if predicates:
            lazy = lazy.filter(pl.any_horizontal(*predicates))
    if sort:
        if sort not in {x["name"] for x in item["schema"]}:
            raise ValueError("Coluna de ordenação desconhecida.")
        lazy = lazy.sort(sort, descending=desc, nulls_last=True)
    frame = lazy.slice(offset, limit+1).collect()
    return {"columns": frame.columns, "rows": analytics.safe_json(frame.head(limit).rows()), "offset": offset,
            "total": item["rows"] if not search else None, "has_more": frame.height > limit}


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
    return sql.execute(wid, body.sql, body.id, body.limit, body.offset)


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
    return store.artifacts(wid, kind)


def validate_artifact(wid, kind, data):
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
    if kind in {"query", "report"} and data.get("sql"):
        try:
            _, tables = sql.validate(data["sql"], store.datasets(wid))
        except Exception as exc:
            raise ValueError("O documento contém uma consulta inválida.") from exc
        data["sources"] = [{"id": item["id"], "version": item["version"], "hash": item["hash"]} for item in tables]
    if kind == "metric" and (not dataset_id or not isinstance(data.get("definition"), str)
                             or not data["definition"].strip() or len(data["definition"]) > 500):
        raise ValueError("Informe uma definição semântica de até 500 caracteres.")
    if kind == "rule":
        if not dataset_id or data.get("rule") not in {"not_null", "unique", "range"}:
            raise ValueError("Regra inválida.")
        if data.get("rule") == "range":
            low, high = data.get("min"), data.get("max")
            if not isinstance(low, (int, float)) or not isinstance(high, (int, float)) or low > high:
                raise ValueError("Informe um intervalo numérico válido.")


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
