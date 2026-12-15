"""Evidence-backed catalog relationships and executable metric definitions."""
import re

import polars as pl
from pydantic import BaseModel, ConfigDict, Field

from . import store

AGGREGATIONS = {"count", "count_distinct", "sum", "avg", "min", "max"}


class Relationship(BaseModel):
    model_config = ConfigDict(extra="forbid")
    child_id: str = Field(max_length=64)
    child_column: str = Field(min_length=1, max_length=160)
    parent_id: str = Field(max_length=64)
    parent_column: str = Field(min_length=1, max_length=160)


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def columns(dataset):
    return {column["name"]: column for column in dataset["schema"]}


def fingerprint(spec):
    return tuple(spec[key] for key in ("child_id", "child_column", "parent_id", "parent_column"))


def saved_relationships(workspace, datasets=None):
    scoped = {item["id"]: item for item in (store.datasets(workspace) if datasets is None else datasets)}
    result = []
    for item in store.artifacts(workspace, "relationship"):
        spec = item["data"]
        child = scoped.get(spec["child_id"])
        parent = scoped.get(spec["parent_id"])
        if child and parent and [child["hash"], parent["hash"]] == spec["hashes"]:
            result.append({**item, "child_table": child["table_name"], "parent_table": parent["table_name"]})
    return result


def validate_relationship(child, parent, spec):
    if child["id"] == parent["id"]:
        raise ValueError("Selecione dois datasets diferentes.")
    left = columns(child).get(spec["child_column"])
    right = columns(parent).get(spec["parent_column"])
    if not left or not right or left["type"] != right["type"]:
        raise ValueError("Use duas colunas existentes do mesmo tipo.")
    if not re.match(r"^(?:U?Int\d+|String|Date)$", left["type"]):
        raise ValueError("As chaves devem ser inteiras, textuais ou datas.")
    keys = []
    for dataset, key in ((child, spec["child_column"]), (parent, spec["parent_column"])):
        values = pl.scan_parquet(store.path(dataset["id"])).select(pl.col(key).alias("key")).collect()
        keys.append(values)
    foreign, primary = keys
    if primary["key"].null_count() or primary["key"].n_unique() != primary.height:
        raise ValueError("A chave de destino deve ser única e sem nulos.")
    present = foreign.drop_nulls()
    if not present.height:
        raise ValueError("A origem precisa ter pelo menos uma chave preenchida.")
    unmatched = present.join(primary, on="key", how="anti").height
    if unmatched:
        raise ValueError(f"{unmatched} valores preenchidos da origem não existem no destino.")
    return {
        **spec, "cardinality": "many-to-one",
        "non_null_rows": present.height, "null_rows": foreign.height - present.height,
        "target_rows": primary.height, "hashes": [child["hash"], parent["hash"]],
        "versions": [child["version"], parent["version"]],
    }


def suggestions(workspace, active):
    datasets = store.datasets(workspace)
    existing = {fingerprint(item["data"]) for item in saved_relationships(workspace, datasets)}
    result = []
    for target in datasets:
        if target["id"] == active["id"]:
            continue
        for child, parent in ((active, target), (target, active)):
            parent_keys = [col for col in parent["schema"] if col["role"] == "identifier"]
            aliases = {parent["table_name"], parent["table_name"].rstrip("s")}
            for left in child["schema"]:
                name = left["name"].casefold()
                if left["role"] != "identifier" or name == "id":
                    continue
                for right in parent_keys:
                    right_name = right["name"].casefold()
                    if left["type"] != right["type"]:
                        continue
                    if name != right_name and (right_name != "id" or name.removesuffix("_id") not in aliases):
                        continue
                    spec = {"child_id": child["id"], "child_column": left["name"],
                            "parent_id": parent["id"], "parent_column": right["name"]}
                    if fingerprint(spec) not in existing:
                        result.append(spec)
                    if len(result) >= 12:
                        return result
    return result


def validate_metric(data, dataset):
    definition = data.get("definition")
    if not isinstance(definition, str) or len(definition) > 500:
        raise ValueError("Informe uma definição semântica de até 500 caracteres.")
    spec = data.get("calculation")
    if spec is None:
        if not definition.strip():
            raise ValueError("Informe a definição da métrica.")
        return
    if not isinstance(spec, dict) or set(spec) - {"aggregation", "column"}:
        raise ValueError("A configuração da métrica é inválida.")
    operation = spec.get("aggregation")
    measure = spec.get("column")
    if not isinstance(operation, str) or operation not in AGGREGATIONS:
        raise ValueError("A agregação da métrica é inválida.")
    if measure == "*" and operation == "count":
        return
    if not isinstance(measure, str) or measure not in columns(dataset):
        raise ValueError("Selecione uma coluna deste dataset para a métrica.")
    column = columns(dataset)[measure]
    if operation in {"sum", "avg"} and column["role"] != "numeric":
        raise ValueError("Soma e média exigem uma medida numérica.")
    if operation in {"min", "max"} and column["role"] not in {"numeric", "temporal"}:
        raise ValueError("Mínimo e máximo exigem uma coluna numérica ou temporal.")


def metric_sql(metric, dataset, allowed_names=None):
    spec = metric["data"].get("calculation")
    if not spec:
        raise ValueError("Esta definição não possui uma agregação executável.")
    validate_metric(metric["data"], dataset)
    column = spec["column"]
    agg = spec["aggregation"]
    if allowed_names is not None and column != "*" and column not in allowed_names:
        raise ValueError("A métrica usa uma coluna indisponível para a análise.")
    argument = "*" if column == "*" else quote(column)
    expression = f"COUNT(DISTINCT {argument})" if agg == "count_distinct" else f"{agg.upper()}({argument})"
    return f"SELECT {expression} AS {quote('valor')} FROM {quote(dataset['table_name'])}"
