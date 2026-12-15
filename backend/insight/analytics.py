import csv
import io
import json
from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import polars as pl
from openpyxl import load_workbook

MAX_ROWS = 500_000
MAX_COLUMNS = 160


def check_shape(rows, columns):
    if not rows or not columns:
        raise ValueError("O arquivo não contém registros tabulares.")
    if rows > MAX_ROWS or columns > MAX_COLUMNS:
        raise ValueError(f"Limite de {MAX_ROWS:,} linhas e {MAX_COLUMNS} colunas por tabela.")


def column_names(header):
    if not header or len(header) > MAX_COLUMNS:
        raise ValueError("Cabeçalho ausente ou muito largo.")
    names = [str(value).strip() if value is not None else "" for value in header]
    if len({name.casefold() for name in names}) != len(names) or not all(names):
        raise ValueError("O cabeçalho deve ter nomes únicos e preenchidos.")
    return names


TYPES = {"text": pl.String, "integer": pl.Int64, "decimal": pl.Float64,
         "date": pl.Date, "boolean": pl.Boolean}


def bounded_rows(rows, check=None):
    names = column_names(next(rows, None))
    records = []
    for index, row in enumerate(rows, 2):
        if check and index % 2048 == 0:
            check()
        if index > MAX_ROWS + 1 or (index * len(names)) > 2_000_000:
            raise ValueError("Planilha excede o limite de células.")
        if len(row) != len(names):
            raise ValueError(f"Linha {index} com número inconsistente de colunas.")
        records.append(tuple(row))
    check_shape(len(records), len(names))
    return pl.DataFrame(records, schema=names, orient="row", infer_schema_length=None, strict=False)


def parse_file(filename, payload, delimiter=None, encoding="utf-8", sheet=None, header=True, types=None, check=None):
    ext = Path(filename).suffix.lower()
    stream = io.BytesIO(payload)
    if not payload:
        raise ValueError("Arquivo vazio.")
    if ext in (".csv", ".tsv"):
        sample = payload.decode(encoding, errors="strict").lstrip("\ufeff")
        if "\0" in sample:
            raise ValueError("O conteúdo não é um arquivo de texto.")
        separator = delimiter or ("\t" if ext == ".tsv" else None)
        if separator is None:
            try:
                separator = csv.Sniffer().sniff(sample[:8192], delimiters=",;\t|").delimiter
            except csv.Error:
                separator = ","
        if separator not in {",", ";", "\t", "|"}:
            raise ValueError("Delimitador não suportado.")
        reader = csv.reader(io.StringIO(sample, newline=""), delimiter=separator, strict=True)
        if not header:
            first = next(reader, [])
            from itertools import chain
            reader = chain(([f"column_{i+1}" for i in range(len(first))], first), reader)
        frame = bounded_rows(reader, check)
        frame = frame.with_columns(pl.col(pl.String).replace("", None))
        for name in frame.columns:
            col = frame[name].drop_nulls()
            if col.is_empty():
                continue
            if col.str.contains(r"^0\d+$").any():
                continue
            stripped = pl.col(name).str.strip_chars()
            for pattern, expression in [
                (r"^[+-]?\d+$", stripped.cast(pl.Int64)),
                (r"^[+-]?(?:\d+(?:[.,]\d+)?|\.\d+)$", stripped.str.replace(",", ".").cast(pl.Float64)),
                (r"^(?:true|false)$", stripped.str.to_lowercase() == "true"),
                (r"^\d{4}-\d{2}-\d{2}$", stripped.str.to_date("%Y-%m-%d")),
                (r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}", stripped.str.to_datetime()),
            ]:
                if col.str.strip_chars().str.to_lowercase().str.contains(pattern).all():
                    try:
                        frame = frame.with_columns(expression.alias(name))
                    except pl.exceptions.PolarsError:
                        pass
                    break
    elif ext in (".json", ".jsonl", ".ndjson"):
        raw = payload.decode(encoding, errors="strict")
        rows = json.loads(raw) if ext == ".json" else [json.loads(line) for line in io.StringIO(raw) if line.strip()]
        if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
            raise ValueError("Use um array JSON de objetos ou um objeto por linha em JSON Lines.")
        names = {key for row in rows for key in row}
        check_shape(len(rows), len(names))
        frame = pl.from_dicts(rows, infer_schema_length=None, strict=False)
    elif ext == ".parquet":
        import pyarrow.parquet as pq
        file = pq.ParquetFile(stream)
        metadata = file.metadata
        check_shape(metadata.num_rows, metadata.num_columns)
        if sum(metadata.row_group(i).total_byte_size for i in range(metadata.num_row_groups)) > 128 * 1024 * 1024:
            raise ValueError("Parquet excede o limite de descompressão.")
        frame = pl.from_arrow(file.read())
    elif ext == ".xlsx":
        with ZipFile(stream) as archive:
            members = archive.infolist()
            if len(members) > 3000 or sum(item.file_size for item in members) > 128 * 1024 * 1024:
                raise ValueError("Planilha excede o limite de descompressão.")
            if any(item.filename.lower().endswith("vbaproject.bin") for item in members):
                raise ValueError("Planilhas com macros não são aceitas.")
        book = load_workbook(stream, read_only=True, data_only=True, keep_links=False)
        try:
            if sheet and sheet not in book.sheetnames:
                raise ValueError("Planilha não encontrada.")
            worksheet = book[sheet] if sheet else book.active
            check_shape(worksheet.max_row or 1, worksheet.max_column or 1)
            frame = bounded_rows(worksheet.values, check)
        finally:
            book.close()
    elif ext == ".xls":
        import xlrd
        book = xlrd.open_workbook(file_contents=payload, on_demand=True)
        try:
            worksheet = book.sheet_by_name(sheet) if sheet else book.sheet_by_index(0)
            check_shape(worksheet.nrows, worksheet.ncols)

            def row(index):
                return [xlrd.xldate_as_datetime(cell.value, book.datemode) if cell.ctype == xlrd.XL_CELL_DATE
                        else bool(cell.value) if cell.ctype == xlrd.XL_CELL_BOOLEAN
                        else None if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK)
                        else cell.value for cell in worksheet.row(index)]
            frame = bounded_rows((row(index) for index in range(worksheet.nrows)), check)
        finally:
            book.release_resources()
    else:
        raise ValueError("Formato não suportado. Use CSV, TSV, JSON, JSON Lines, Parquet, XLSX ou XLS.")
    check_shape(frame.height, frame.width)
    if check:
        check()
    if types:
        frame = frame.with_columns(pl.col(name).cast(TYPES[kind], strict=True) for name, kind in types.items())
    return frame


def safe_json(value):
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json(v) for v in value]
    if isinstance(value, bytes):
        return value.hex()
    return value


def profile(frame):
    columns = []
    distribution = {}
    total_nulls = 0
    for name, dtype in frame.schema.items():
        series = frame[name]
        if dtype.is_float():
            series = series.set(~series.is_finite(), None)
        missing = series.null_count()
        total_nulls += missing
        valid = series.drop_nulls()
        unique = valid.n_unique()
        kind = ("numérico" if dtype.is_numeric() else "temporal" if dtype in (pl.Date, pl.Datetime)
                else "booleano" if dtype == pl.Boolean else "texto")
        distribution[kind] = distribution.get(kind, 0) + 1
        item = {"name": name, "type": str(dtype), "kind": kind, "missing": missing, "unique": unique,
                "completeness": round(100 * (1 - missing / frame.height), 2),
                "key_candidate": missing == 0 and unique == frame.height}
        if valid.len() and kind == "numérico":
            median = valid.median()
            q1, q3 = valid.quantile(.25), valid.quantile(.75)
            iqr = q3 - q1
            outliers = valid.filter((valid < q1 - 1.5 * iqr) | (valid > q3 + 1.5 * iqr)).len()
            item["stats"] = {"min": valid.min(), "max": valid.max(), "mean": valid.mean(),
                             "median": median, "std": valid.std(), "q1": q1, "q3": q3, "outliers": outliers}
            counts, bins = np.histogram(valid.to_numpy(), bins=12)
            item["histogram"] = [{"bin": f"{bins[i]:.2f}", "count": int(count)} for i, count in enumerate(counts)]
        elif valid.len() and kind == "temporal":
            item["stats"] = {"min": valid.min(), "max": valid.max()}
        elif valid.len() and kind in ("texto", "booleano") and (dtype == pl.String or dtype == pl.Boolean):
            item["top"] = valid.value_counts(sort=True).head(8).to_dicts()
            if dtype == pl.String:
                lengths = valid.str.len_chars()
                item["stats"] = {"min_length": lengths.min(), "max_length": lengths.max(),
                                 "mean_length": lengths.mean()}
        columns.append(item)
    duplicates = frame.height - frame.n_unique()
    cells = frame.height * frame.width
    return safe_json({"rows": frame.height, "columns": columns, "missing": total_nulls, "duplicates": duplicates,
                      "completeness": round(100 * (cells - total_nulls) / cells, 2),
                      "unique_rows": round(100 * (frame.height - duplicates) / frame.height, 2),
                      "distribution": distribution})


def overview(frame):
    dates = [name for name, dtype in frame.schema.items() if dtype in (pl.Date, pl.Datetime)]
    numeric = [name for name, dtype in frame.schema.items()
               if dtype.is_numeric() and name != "id" and not name.endswith("_id")]
    metric = "revenue" if "revenue" in numeric else numeric[0] if numeric else None
    date_field = dates[0] if dates else None
    series = []
    if date_field:
        groups = frame.filter(pl.col(date_field).is_not_null()).with_columns(
            pl.col(date_field).dt.strftime("%Y-%m").alias("period"))
        aggregate = pl.col(metric).sum().alias("value") if metric else pl.len().alias("value")
        series = groups.group_by("period").agg(aggregate, pl.len().alias("records")).sort("period").tail(24).to_dicts()
    return safe_json({"metric": metric, "date_field": date_field, "series": series,
                      "total": frame[metric].sum() if metric else frame.height})


def correlations(frame):
    cols = [n for n, t in frame.schema.items() if t.is_numeric() and n != "id" and not n.endswith("_id")][:16]
    pairs = []
    for i, x in enumerate(cols):
        for y in cols[i+1:]:
            pair = frame.select(x, y).drop_nulls().filter(pl.col(x).is_finite() & pl.col(y).is_finite())
            if pair.height > 2 and pair[x].n_unique() > 1 and pair[y].n_unique() > 1:
                pairs.append({"x": x, "y": y, "n": pair.height, "pearson": round(pair.select(pl.corr(x, y)).item(), 4)})
    return safe_json(pairs)


def transform(frame, operations, related=None):
    related = related or {}
    types = {"text": pl.String, "integer": pl.Int64, "decimal": pl.Float64, "date": pl.Date,
             "boolean": pl.Boolean}
    for operation in operations:
        action = operation.action
        column = operation.column
        value = operation.value
        expr = pl.col(column)
        if action == "rename":
            if not isinstance(value, str) or not value.strip() or value in frame.columns:
                raise ValueError("Informe um novo nome de coluna único.")
            frame = frame.rename({column: value})
        elif action == "drop":
            frame = frame.drop(column)
        elif action == "cast":
            frame = frame.with_columns(expr.cast(types[value], strict=True))
        elif action == "sort":
            frame = frame.sort(column, descending=value == "desc", nulls_last=True)
        elif action == "deduplicate":
            frame = frame.unique(maintain_order=True)
        elif action == "normalize":
            frame = frame.with_columns(expr.cast(pl.String).str.strip_chars().str.to_lowercase())
        elif action == "fill":
            frame = frame.with_columns(expr.fill_null(pl.lit(value).cast(frame.schema[column], strict=True)))
        elif action == "filter":
            frame = frame.filter(expr == pl.lit(value).cast(frame.schema[column], strict=True))
        elif action == "calculate":
            calculated = {
                "add": lambda x, y: x + y, "subtract": lambda x, y: x - y, "multiply": lambda x, y: x * y,
                "divide": lambda x, y: pl.when(y != 0).then(x / y).otherwise(None),
            }[operation.operator](expr, pl.col(operation.other_column))
            if not operation.output or operation.output in frame.columns:
                raise ValueError("Informe um nome de saída único.")
            frame = frame.with_columns(calculated.alias(operation.output))
        elif action == "aggregate":
            method = operation.operator or "sum"
            aggregate = getattr(pl.col(operation.other_column), method)()
            frame = frame.group_by(column, maintain_order=True).agg(aggregate.alias(operation.output or method))
        elif action == "join":
            other = related[operation.dataset_id]
            right = operation.other_column or column
            if other[right].drop_nulls().n_unique() != other[right].drop_nulls().len():
                raise ValueError("A chave da segunda tabela deve ser única para evitar multiplicar registros.")
            frame = frame.join(other, left_on=column, right_on=right, how="left", validate="m:1")
        elif action == "union":
            other = related[operation.dataset_id]
            if frame.schema != other.schema:
                raise ValueError("As duas tabelas devem ter o mesmo esquema para serem combinadas.")
            frame = pl.concat([frame, other])
        if frame.height > MAX_ROWS or frame.width > MAX_COLUMNS:
            raise ValueError("A transformação excedeu o limite de tamanho.")
    check_shape(frame.height, frame.width)
    return frame


def quality(frame, rules):
    result = []
    for rule in rules:
        spec = rule["data"]
        name = spec["column"]
        kind = spec["rule"]
        violations = evaluated = None
        if name in frame.columns:
            series = frame[name]
            present = series.drop_nulls()
            if kind == "not_null":
                violations, evaluated = series.null_count(), series.len()
            elif kind == "unique":
                violations, evaluated = present.len() - present.n_unique(), present.len()
            elif kind == "range" and series.dtype.is_numeric():
                mask = (present < spec["min"]) | (present > spec["max"])
                if series.dtype.is_float():
                    mask = mask | ~present.is_finite()
                violations, evaluated = mask.sum(), present.len()
            elif kind == "allowed_values" and series.dtype == pl.String:
                violations, evaluated = (~present.is_in(spec["values"])).sum(), present.len()
            elif kind == "pattern" and series.dtype == pl.String:
                violations, evaluated = (~present.str.contains(spec["pattern"])).sum(), present.len()
        result.append({**rule, "violations": violations if evaluated else None, "evaluated": evaluated or 0,
                       "status": "not_applicable" if not evaluated else "pass" if violations == 0 else "fail"})
    return result
