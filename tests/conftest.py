from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyreadstat
import pytest

from tabwright import netguard
from tabwright.io import Dataset, load

NAN = np.nan

# Ten respondents; expected values in tests are worked out by hand from these columns.
TINY = {
    "rid": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    "g": [1, 1, 1, 1, 1, 2, 2, 2, 2, 2],
    "Q1": [1, 2, 1, 99, NAN, 2, 2, 1, 3, 99],
    "w": [1, 1, 2, 1, 1, 1, 1, 1, 0.5, 0.5],
    "M1": [1, 0, 1, NAN, 1, 0, 0, 1, 0, NAN],
    "M2": [0, 0, 1, NAN, 1, 1, 0, 0, 0, NAN],
    "M3": [0, 1, 0, NAN, 0, 0, 0, 0, 0, NAN],
    "R": [10, 9, 8, 7, 6, 0, 99, 10, 5, NAN],
    "A": [1, 1, 1, 1, 1, 1, 1, 0, 0, 0],
    "C": [1, 1, 1, 0, 0, 1, 0, 0, 1, 0],
}


@pytest.fixture
def tiny(tmp_path: Path) -> Dataset:
    p = tmp_path / "tiny.sav"
    pyreadstat.write_sav(
        pd.DataFrame(TINY),
        str(p),
        column_labels={"Q1": "Q1. Would you?", "M1": "Brand X", "M2": "Brand Y", "M3": "Brand Z"},
        variable_value_labels={
            "g": {1: "Male", 2: "Female"},
            "Q1": {1: "Yes", 2: "No", 3: "Maybe", 99: "Don't know"},
            "R": {99: "Don't know"},
        },
        missing_ranges={"Q1": [99], "R": [99]},
    )
    return load(p)


def eq(var: str, v: Any) -> dict[str, Any]:
    return {"op": "eq", "args": [{"var": var}, v]}


def spec_dict(tables: list[dict[str, Any]], **over: Any) -> dict[str, Any]:
    s: dict[str, Any] = {
        "project": {"id": "tiny", "title": "Tiny", "sample_design": "non_probability"},
        "data": {"path": "tiny.sav", "id_variable": "rid"},
        "banner": {
            "groups": [
                {
                    "id": "gender",
                    "label": "Gender",
                    "columns": [
                        {"id": "M", "label": "Male", "filter": eq("g", 1)},
                        {"id": "F", "label": "Female", "filter": eq("g", 2)},
                    ],
                }
            ]
        },
        "mr_sets": [
            {
                "name": "brands",
                "label": "Brands",
                "kind": "dichotomy",
                "variables": ["M1", "M2", "M3"],
            }
        ],
        "tables": tables,
    }
    s.update(over)
    return s


@pytest.fixture(autouse=True, scope="session")
def _no_network() -> None:
    """QA-SEC-001: the whole suite runs with outbound connections refused."""
    netguard.install()
