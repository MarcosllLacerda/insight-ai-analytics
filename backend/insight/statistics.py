"""Explicit, opt-in statistics with sample size and assumptions."""
import math

import numpy as np
import polars as pl
from scipy import stats

from .analytics import safe_json


def numeric(frame, column):
    if column not in frame.columns or not frame.schema[column].is_numeric():
        raise ValueError("Selecione uma coluna numérica.")
    values = frame[column].cast(pl.Float64).to_numpy()
    return values


def compare(frame, method, x, y, group_a=None, group_b=None):
    if x == y or x not in frame.columns or y not in frame.columns:
        raise ValueError("Selecione duas colunas diferentes presentes no dataset.")
    limitations = "Análise exploratória. Associação não implica causalidade. Valores ausentes foram excluídos."
    if method in {"pearson", "spearman", "covariance"}:
        a, b = numeric(frame, x), numeric(frame, y)
        mask = np.isfinite(a) & np.isfinite(b)
        a, b = a[mask], b[mask]
        if len(a) < 4 or np.ptp(a) == 0 or np.ptp(b) == 0:
            raise ValueError("São necessários pelo menos quatro pares não constantes.")
        if method == "covariance":
            return {"method": method, "n": len(a), "missing": frame.height-len(a),
                    "statistic": float(np.cov(a, b, ddof=1)[0, 1]), "p_value": None,
                    "limitations": "A magnitude depende das unidades das duas colunas."}
        result = stats.pearsonr(a, b) if method == "pearson" else stats.spearmanr(a, b)
        return safe_json({"method": method, "n": len(a), "missing": frame.height-len(a),
                          "statistic": float(result.statistic), "p_value": float(result.pvalue),
                          "hypothesis": "Correlação populacional igual a zero.", "limitations": limitations})
    if method in {"welch", "mann_whitney"}:
        values = numeric(frame, x)
        groups = frame[y].cast(pl.String, strict=False).to_numpy()
        if not group_a or not group_b or group_a == group_b:
            raise ValueError("Selecione dois rótulos de grupo diferentes.")
        mask = np.isfinite(values)
        a, b = values[mask & (groups == group_a)], values[mask & (groups == group_b)]
        if min(len(a), len(b)) < 3 or (np.ptp(a) == 0 and np.ptp(b) == 0):
            raise ValueError("Os grupos precisam de pelo menos três observações válidas e alguma variação.")
        if method == "welch":
            result = stats.ttest_ind(a, b, equal_var=False)
            ci = result.confidence_interval()
            hypothesis = "As médias populacionais dos grupos são iguais."
            effect = float(a.mean()-b.mean())
            interval = [float(ci.low), float(ci.high)]
        else:
            result = stats.mannwhitneyu(a, b, alternative="two-sided")
            hypothesis = "As distribuições populacionais dos grupos são iguais."
            effect = float(2 * result.statistic / (len(a)*len(b)) - 1)
            interval = None
        return safe_json({"method":method, "n_a":len(a), "n_b":len(b),
                          "excluded":frame.height-len(a)-len(b), "statistic":float(result.statistic),
                          "p_value":float(result.pvalue), "effect":effect, "confidence_interval":interval,
                          "hypothesis":hypothesis,
                          "limitations":"Requer amostras independentes. O sistema não verifica o desenho amostral."})
    categorical = frame.select(pl.col(x).cast(pl.String), pl.col(y).cast(pl.String)).drop_nulls()
    table = categorical.group_by(x,y).len()
    xs, ys = categorical[x].unique().to_list(), categorical[y].unique().to_list()
    if not 2 <= len(xs) <= 30 or not 2 <= len(ys) <= 30:
        raise ValueError("Cada variável categórica deve ter entre duas e 30 categorias.")
    matrix = np.zeros((len(xs), len(ys)), dtype=int)
    xmap, ymap = {v:i for i,v in enumerate(xs)}, {v:i for i,v in enumerate(ys)}
    for row in table.iter_rows():
        matrix[xmap[row[0]], ymap[row[1]]] = row[2]
    result = stats.chi2_contingency(matrix, correction=False)
    if result.expected_freq.min() < 5:
        raise ValueError("A tabela contém frequências esperadas menores que cinco.")
    n = categorical.height
    return {"method":method,"n":n,"missing":frame.height-n,"statistic":float(result.statistic),
            "p_value":float(result.pvalue),"effect":math.sqrt(result.statistic/(n*min(len(xs)-1,len(ys)-1))),
            "hypothesis":"As categorias das duas variáveis são independentes.", "limitations":limitations}


def outliers(frame, column, method, sensitivity):
    values = numeric(frame,column)
    finite = values[np.isfinite(values)]
    if len(finite) < 4:
        raise ValueError("São necessárias pelo menos quatro observações válidas.")
    low = high = None
    if method == "iqr":
        q1, q3 = np.quantile(finite,[.25,.75])
        low, high = q1-sensitivity*(q3-q1), q3+sensitivity*(q3-q1)
    elif method == "z_score":
        center, scale = float(finite.mean()), float(finite.std(ddof=1))
        if scale > 0:
            low, high = center-sensitivity*scale, center+sensitivity*scale
    else:
        center = float(np.median(finite))
        scale = float(np.median(np.abs(finite-center))) / .67448975
        if scale > 0:
            low, high = center-sensitivity*scale, center+sensitivity*scale
    if low is None:
        raise ValueError("A dispersão é zero para este método.")
    flags = np.flatnonzero(np.isfinite(values) & ((values < low) | (values > high)))
    return {"method":method,"sensitivity":sensitivity,"observations":len(finite),
            "flagged":len(flags),"lower":float(low),"upper":float(high),
            "sample":[{"row":int(i)+1,"value":float(values[i])} for i in flags[:100]],
            "interpretation":"Valores extremos potenciais. Nenhum registro foi alterado."}


def temporal(frame, date_column, metric, grain):
    if date_column not in frame.columns or frame.schema[date_column] not in (pl.Date, pl.Datetime):
        raise ValueError("Selecione uma coluna temporal.")
    period = {"day":"1d","week":"1w","month":"1mo","quarter":"1q","year":"1y"}[grain]
    if metric:
        numeric(frame, metric)
    value = pl.col(metric).sum() if metric else pl.len()
    rows = (frame.filter(pl.col(date_column).is_not_null())
            .with_columns(pl.col(date_column).dt.truncate(period).alias("_period"))
            .group_by("_period").agg(value.alias("value"),pl.len().alias("records"))
            .sort("_period").with_columns(
                pl.col("value").rolling_mean(window_size=3).alias("moving_average_3"),
                (100*pl.col("value").pct_change()).alias("change_percent"),
            ).tail(366).to_dicts())
    return safe_json({"grain":grain,"metric":metric,"rows":rows,
                      "missing_policy":"Períodos sem observações são omitidos. A média móvel usa três períodos observados."})
