from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
import pytest

from tabwright.io import load
from tabwright.profile.core import profile_dataset
from tabwright.rules.findings import Severity, blocking


@pytest.fixture
def ds(tmp_path: Path):  # type: ignore[no-untyped-def]
    df = pd.DataFrame(
        {
            "rid": [1, 2, 2, 4, np.nan],
            "q1": [1.0, 2.0, 7.0, 99.0, np.nan],
            "w": [1.0, 0.5, 0.0, 4.0, 1.0],
            "wbad": [1.0, -1.0, np.nan, 1.0, 1.0],
        }
    )
    p = tmp_path / "p.sav"
    pyreadstat.write_sav(
        df,
        str(p),
        variable_value_labels={"q1": {1: "Yes", 2: "No", 3: "Maybe", 99: "DK"}},
        missing_ranges={"q1": [99]},
    )
    return load(p)


@pytest.mark.rules("DATA-ID-001")
def test_duplicate_and_blank_ids(ds) -> None:  # type: ignore[no-untyped-def]
    prof = profile_dataset(ds, id_variable="rid")
    msgs = [f.message for f in prof.findings if f.rule_id == "DATA-ID-001"]
    assert any("no ID" in m for m in msgs)
    assert any("appear more than once" in m for m in msgs)


@pytest.mark.rules("DATA-CODE-001")
def test_codeframe(ds) -> None:  # type: ignore[no-untyped-def]
    prof = profile_dataset(ds)
    q1 = next(v for v in prof.variables if v.name == "q1")
    assert q1.undeclared_codes == [7.0]
    assert q1.unused_labels == [3.0]
    assert q1.n_declared_missing == 1 and q1.n_blank == 1 and q1.n_valid == 4
    assert q1.max == 7.0  # declared-missing 99 excluded from min/max/mean


@pytest.mark.rules("DATA-WGT-001", "DATA-WGT-002")
def test_weight_diagnostics(ds) -> None:  # type: ignore[no-untyped-def]
    prof = profile_dataset(ds, weight_variables=["w", "wbad", "nope"])
    assert [w.name for w in prof.weights] == ["w", "wbad"]  # 'nope' is not in the data
    wp = prof.weights[0]
    pos = np.array([1.0, 0.5, 4.0, 1.0])
    assert wp.effective_n == pytest.approx(pos.sum() ** 2 / (pos**2).sum())
    assert wp.n_zero == 1
    sev = {(f.target, f.severity) for f in prof.findings}
    assert ("wbad", Severity.BLOCKER) in sev and ("nope", Severity.BLOCKER) in sev
    assert ("w", Severity.WARNING) in sev
    assert blocking(prof.findings)
