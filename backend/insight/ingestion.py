"""Prepare validated Parquet files from uploads without retaining whole tabular inputs."""
import csv
import json
from contextlib import contextmanager
from itertools import chain, islice
from pathlib import Path
from zipfile import ZipFile

import polars as pl
import pyarrow.parquet as pq
from openpyxl import load_workbook

from . import analytics

BATCH_ROWS = 4096
EXPANSION_LIMIT = 128 * 1024 * 1024
JSON_LIMIT = 1024 * 1024
INTEGER = r"^[+-]?\d+$"
DECIMAL = r"^[+-]?(?:\d+(?:[.,]\d+)?|\.\d+)$"
BOOLEAN = r"^(?:true|false)$"
DATE = r"^\d{4}-\d{2}-\d{2}$"
DATETIME = r"^\d{4}-\d{2}-\d{2}[ Tt]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?$"


def batches(rows):
    while batch := list(islice(rows, BATCH_ROWS)):
        yield batch


@contextmanager
def delimited(source, extension, delimiter, encoding, header):
    with source.open(encoding="utf-8-sig" if encoding == "utf-8" else encoding, newline="") as stream:
        separator = delimiter or ("\t" if extension == ".tsv" else None)
        if separator is None:
            try:
                separator = csv.Sniffer().sniff(stream.read(8192), delimiters=",;\t|").delimiter
            except csv.Error:
                separator = ","
            stream.seek(0)
        if separator not in {",", ";", "\t", "|"}:
            raise ValueError("Delimitador não suportado.")
        rows = csv.reader(stream, delimiter=separator, strict=True)
        first = next(rows, [])
        if header:
            names = analytics.column_names(first)
        else:
            names = analytics.column_names([f"column_{i + 1}" for i in range(len(first))])
            rows = chain([first], rows)
        yield names, rows


def text_frame(names, batch, start):
    for index, row in enumerate(batch, start):
        if len(row) != len(names):
            raise ValueError(f"Linha {index} com número inconsistente de colunas.")
        if any("\0" in value for value in row):
            raise ValueError("O conteúdo não é um arquivo de texto.")
    return pl.DataFrame(batch, schema=dict.fromkeys(names, pl.String), orient="row").with_columns(
        pl.all().replace("", None)
    )


def conversion(name, kind, strict=True):
    value = pl.col(name).str.strip_chars()
    if kind == "integer":
        return value.cast(pl.Int64, strict=strict)
    if kind == "decimal":
        return value.str.replace(",", ".").cast(pl.Float64, strict=strict)
    if kind == "boolean":
        lowered = value.str.to_lowercase()
        return lowered.replace_strict({"true": True, "false": False}, return_dtype=pl.Boolean)
    if kind == "date":
        return value.str.to_date("%Y-%m-%d", strict=strict)
    if kind == "datetime":
        return value.str.replace("[Tt]", " ").str.to_datetime("%Y-%m-%d %H:%M:%S%.f", strict=strict)
    return pl.col(name)


def infer_delimited(source, extension, options, check):
    patterns = {"integer": INTEGER, "decimal": DECIMAL, "boolean": BOOLEAN, "date": DATE, "datetime": DATETIME}
    open_args = (source, extension, options["delimiter"], options["encoding"], options["header"])
    with delimited(*open_args) as (names, records):
        candidates = {name: set(patterns) for name in names}
        seen = set()
        total = 0
        for batch in batches(records):
            check()
            frame = text_frame(names, batch, total + (2 if options["header"] else 1))
            total += frame.height
            analytics.check_shape(total, len(names))
            if total * len(names) > 2_000_000:
                raise ValueError("Tabela excede o limite de células.")
            for name in names:
                values = frame[name].drop_nulls()
                if values.is_empty():
                    continue
                seen.add(name)
                if values.str.contains(r"^0\d+$").any():
                    candidates[name].clear()
                    continue
                values = values.str.strip_chars().str.to_lowercase()
                integer_values = values.filter(values.str.contains(INTEGER))
                integers = integer_values.cast(pl.Int64, strict=False)
                if integers.null_count():
                    candidates[name].clear()
                    continue
                if ((integers > 2**53) | (integers < -(2**53))).any():
                    candidates[name].discard("decimal")
                for kind in tuple(candidates[name]):
                    if not values.str.contains(patterns[kind]).all():
                        candidates[name].remove(kind)
                        continue
                    try:
                        if frame.select(conversion(name, kind, strict=False)).to_series().null_count() > frame[name].null_count():
                            candidates[name].remove(kind)
                    except pl.exceptions.PolarsError:
                        candidates[name].remove(kind)
        analytics.check_shape(total, len(names))
    overrides = options["types"] or {}
    if any(name not in names or kind not in analytics.TYPES for name, kind in overrides.items()):
        raise ValueError("A conversão solicitada contém uma coluna ou um tipo inválido.")
    kinds = {name: overrides.get(name) or (
        next((kind for kind in patterns if kind in candidates[name]), "text") if name in seen else "text"
    ) for name in names}
    with delimited(*open_args) as (_, records):
        for batch in batches(records):
            check()
            frame = pl.DataFrame(batch, schema=dict.fromkeys(names, pl.String), orient="row")
            yield frame.with_columns(pl.all().replace("", None)).with_columns(
                conversion(name, kind).alias(name) for name, kind in kinds.items()
            )


def parquet_batches(source, options, check):
    with pq.ParquetFile(source) as file:
        metadata = file.metadata
        analytics.check_shape(metadata.num_rows, metadata.num_columns)
        expanded = sum(metadata.row_group(i).total_byte_size for i in range(metadata.num_row_groups))
        if expanded > EXPANSION_LIMIT:
            raise ValueError("Parquet excede o limite de descompressão.")
        for batch in file.iter_batches(batch_size=BATCH_ROWS, use_threads=False):
            check()
            frame = pl.from_arrow(batch)
            if options["types"]:
                frame = frame.with_columns(pl.col(name).cast(analytics.TYPES[kind], strict=True)
                                           for name, kind in options["types"].items())
            yield frame


def json_array(stream):
    decoder = json.JSONDecoder()
    buffer = ""

    def fill(force=False):
        nonlocal buffer
        if not force:
            buffer = buffer.lstrip()
        while force or not buffer:
            chunk = stream.read(65536)
            if not chunk:
                return False
            buffer += chunk
            if force:
                return True
            buffer = buffer.lstrip()
        return True

    if not fill() or not buffer.startswith("["):
        raise ValueError("Use um array JSON de objetos.")
    buffer = buffer[1:]
    if fill() and buffer.startswith("]"):
        buffer = buffer[1:]
    else:
        while True:
            if not fill() or not buffer.startswith("{"):
                raise ValueError("O array JSON deve conter objetos tabulares.")
            while True:
                try:
                    row, end = decoder.raw_decode(buffer)
                except json.JSONDecodeError:
                    if len(buffer) > JSON_LIMIT or not fill(force=True):
                        raise ValueError("Objeto JSON inválido ou acima do limite.") from None
                else:
                    if end > JSON_LIMIT:
                        raise ValueError("Objeto JSON acima do limite.")
                    break
            yield row
            buffer = buffer[end:]
            if not fill():
                raise ValueError("Array JSON incompleto.")
            delimiter = buffer[0]
            buffer = buffer[1:]
            if delimiter == "]":
                break
            if delimiter != ",":
                raise ValueError("Separador inválido no array JSON.")
    if fill():
        raise ValueError("Há dados após o fechamento do array JSON.")


def json_batches(source, extension, encoding):
    with source.open(encoding="utf-8-sig" if encoding == "utf-8" else encoding) as stream:
        def records():
            if extension == ".json":
                yield from json_array(stream)
                return
            while line := stream.readline(JSON_LIMIT + 1):
                if len(line) > JSON_LIMIT:
                    raise ValueError("Linha JSON acima do limite.")
                if line.strip():
                    item = json.loads(line)
                    if not isinstance(item, dict):
                        raise ValueError("Use um objeto por linha em JSON Lines.")
                    yield item

        for batch in batches(records()):
            names = list(dict.fromkeys(key for row in batch for key in row))
            if not names:
                # Empty objects contribute rows when later batches contain actual columns.
                yield pl.DataFrame({"": [None] * len(batch)}), True
                continue
            analytics.column_names(names)
            try:
                frame = pl.from_dicts(batch, infer_schema_length=None, strict=False)
            except pl.exceptions.PolarsError as exc:
                raise ValueError("Estruturas JSON incompatíveis na mesma coluna.") from exc
            yield frame, False


def spreadsheet_batches(source, options):
    with ZipFile(source) as archive:
        members = archive.infolist()
        if len(members) > 3000 or sum(item.file_size for item in members) > EXPANSION_LIMIT:
            raise ValueError("Planilha excede o limite de descompressão.")
        if any(item.filename.lower().endswith("vbaproject.bin") for item in members):
            raise ValueError("Planilhas com macros não são aceitas.")
    with source.open("rb") as stream:
        book = load_workbook(stream, read_only=True, data_only=True, keep_links=False)
        try:
            sheet = options["sheet"]
            if sheet and sheet not in book.sheetnames:
                raise ValueError("Planilha não encontrada.")
            worksheet = book[sheet] if sheet else book.active
            if worksheet.max_row is not None and worksheet.max_column is not None:
                analytics.check_shape(max(1, worksheet.max_row - 1), worksheet.max_column)
            rows = iter(worksheet.values)
            first = next(rows, [])
            if options["header"]:
                names = analytics.column_names(first)
            else:
                names = analytics.column_names([f"column_{i + 1}" for i in range(len(first))])
                rows = chain([first], rows)
            for batch in batches(rows):
                yield pl.DataFrame(batch, schema=names, orient="row",
                                   infer_schema_length=None, strict=False), False
        finally:
            book.close()


def harmonize(read_batches, options, check):
    schema = pl.Schema()
    total = 0
    for frame, empty in read_batches():
        check()
        total += frame.height
        if not empty:
            try:
                schema = pl.concat(
                    [pl.DataFrame(schema=schema), pl.DataFrame(schema=frame.schema)], how="diagonal_relaxed"
                ).schema
            except pl.exceptions.PolarsError as exc:
                raise ValueError("O tipo da coluna varia de forma incompatível entre os lotes.") from exc
        if total > analytics.MAX_ROWS or len(schema) > analytics.MAX_COLUMNS or total * len(schema) > 2_000_000:
            raise ValueError("Tabela excede o limite de linhas, colunas ou células.")
    analytics.check_shape(total, len(schema))
    analytics.column_names(schema.names())
    target = schema.copy()
    for col, kind in (options["types"] or {}).items():
        if col not in schema:
            raise ValueError("A conversão solicitada contém uma coluna inválida.")
        target[col] = analytics.TYPES[kind]
    for frame, empty in read_batches():
        check()
        yield frame.select([
            pl.col(name).cast(inferred, strict=True).cast(target[name], strict=True)
            if not empty and name in frame else pl.repeat(None, pl.len(), dtype=target[name]).alias(name)
            for name, inferred in schema.items()
        ])


def frames(source, name, options, check):
    extension = Path(name).suffix.lower()
    if extension in {".csv", ".tsv"}:
        yield from infer_delimited(source, extension, options, check)
    elif extension == ".parquet":
        yield from parquet_batches(source, options, check)
    elif extension in {".json", ".jsonl", ".ndjson"}:
        yield from harmonize(lambda: json_batches(source, extension, options["encoding"]), options, check)
    elif extension == ".xlsx":
        yield from harmonize(lambda: spreadsheet_batches(source, options), options, check)
    else:
        yield analytics.parse_file(name, source.read_bytes(), options["delimiter"], options["encoding"],
                                   options["sheet"], options["header"], options["types"], check)


def prepare(source, destination, name, options, check):
    writer = None
    schema = None
    sample = []
    total = 0
    try:
        for frame in frames(source, name, options, check):
            check()
            table = frame.to_arrow() if destination is not None else None
            if schema is None:
                analytics.check_shape(frame.height, frame.width)
                analytics.column_names(frame.columns)
                schema = frame.schema
                if table is not None:
                    writer = pq.ParquetWriter(destination, table.schema, compression="zstd")
            total += frame.height
            analytics.check_shape(total, len(schema))
            if len(sample) < 12:
                sample.extend(frame.head(12 - len(sample)).to_dicts())
            if writer is not None:
                writer.write_table(table)
    finally:
        if writer is not None:
            writer.close()
    analytics.check_shape(total, len(schema or {}))
    check()
    record = {
        "filename": name, "accepted": total, "rejected": 0,
        "transformed": total if options["types"] else 0,
        "schema": {col: str(dtype) for col, dtype in schema.items()},
        "sample": bounded_sample(sample),
    }
    return record, schema


def bounded_sample(records):
    # Preview limits also cap the amount of uploaded content retained in job history.
    def value(item, depth=0):
        if isinstance(item, str) and len(item) > 192:
            return item[:192] + "…"
        if isinstance(item, bytes) and len(item) > 96:
            return item[:96].hex() + "…"
        if isinstance(item, dict):
            return "…" if depth >= 2 else {
                key: value(entry, depth + 1) for key, entry in list(item.items())[:8]
            }
        if isinstance(item, (list, tuple)):
            return "…" if depth >= 2 else [value(entry, depth + 1) for entry in item[:8]]
        return analytics.safe_json(item)

    response = []
    remaining = 64 * 1024
    for row in records:
        summary = {key: value(entry) for key, entry in row.items()}
        remaining -= len(json.dumps(summary, default=str, ensure_ascii=False).encode())
        if remaining < 0:
            break
        response.append(summary)
    return response
