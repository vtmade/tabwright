from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
import pytest

from tabwright.io import DataLoadError, load, sha256_file


@pytest.fixture
def sav(tmp_path: Path) -> Path:
    df = pd.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "q1": [1.0, 99.0, np.nan, 2.0],
            "q2": [5.0, 8.0, 9.0, 1.0],
            "txt": ["a", "b", "", "d"],
        }
    )
    p = tmp_path / "t.sav"
    pyreadstat.write_sav(
        df,
        str(p),
        column_labels={"q1": "Question one", "q2": "Rating"},
        variable_value_labels={"q1": {1: "Yes", 2: "No", 99: "Don't know"}},
        missing_ranges={"q1": [99], "q2": [{"lo": 8, "hi": 9}]},
        variable_measure={"q1": "nominal", "q2": "scale"},
    )
    return p


@pytest.mark.rules("DATA-MISS-001")
def test_sav_keeps_declared_missing_codes(sav: Path) -> None:
    ds = load(sav)
    assert ds.df["q1"].tolist()[:2] == [1.0, 99.0]  # 99 kept, not turned into NaN
    q1 = ds.meta.var("q1")
    assert q1.missing_values == (99.0,)
    assert q1.is_declared_missing(99.0) and not q1.is_declared_missing(1.0)
    q2 = ds.meta.var("q2")
    assert q2.is_declared_missing(8.5) and not q2.is_declared_missing(5.0)
    assert q1.value_labels[99.0] == "Don't know"
    assert q1.label == "Question one" and q1.measure == "nominal"


@pytest.mark.rules("DATA-RAW-001")
def test_load_does_not_modify_file(sav: Path) -> None:
    before = sha256_file(sav)
    ds = load(sav)
    assert ds.meta.sha256 == before == sha256_file(sav)


def test_csv_with_codebook(tmp_path: Path) -> None:
    data = tmp_path / "d.csv"
    pd.DataFrame(
        {"rid": [1, 2], "Q2a": [1, 0], "Q2b": [0, 1], "Q1": [1, 2], "extra": [0, 0]}
    ).to_csv(data, index=False)
    cb = tmp_path / "cb.csv"
    cb.write_text(
        "variable,label,question_type,value_codes,multi_response_group,conditional_base\n"
        "rid,ID,id,,,\n"
        "Q1,Q1. Aware,single_response,1=Yes;2=No,,\n"
        "Q2a,Q2. Visa,multi_response,0=No;1=Yes,brands,Q1 == 1\n"
        "Q2b,Q2. MC,multi_response,0=No;1=Yes,brands,\n"
        "ghost,Not in data,single_response,,,\n"
    )
    ds = load(data, codebook=cb)
    assert ds.meta.var("Q1").value_labels == {1.0: "Yes", 2.0: "No"}
    (mr,) = ds.meta.mr_sets
    assert mr.kind == "dichotomy" and mr.variables == ("Q2a", "Q2b") and mr.counted_value == 1.0
    w = " | ".join(ds.meta.warnings)
    assert "«ghost» is not in the data" in w
    assert "«extra» is not in the codebook" in w
    assert "not executed" in w  # python-style base condition never run


def test_bad_inputs(tmp_path: Path) -> None:
    with pytest.raises(DataLoadError):
        load(tmp_path / "missing.sav")
    bad = tmp_path / "x.json"
    bad.write_text("{}")
    with pytest.raises(DataLoadError):
        load(bad)
