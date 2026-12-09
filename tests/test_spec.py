import json
from typing import Any

import pytest
from pydantic import ValidationError

from tabwright.spec.models import TabSpec


def minimal(**over: Any) -> dict[str, Any]:
    s: dict[str, Any] = {
        "project": {"id": "demo", "title": "Demo", "sample_design": "non_probability"},
        "data": {"path": "d.sav", "id_variable": "rid"},
        "banner": {
            "groups": [
                {
                    "id": "gender",
                    "label": "Gender",
                    "columns": [
                        {
                            "id": "M",
                            "label": "Male",
                            "filter": {"op": "eq", "args": [{"var": "g"}, 1]},
                        },
                        {
                            "id": "F",
                            "label": "Female",
                            "filter": {"op": "eq", "args": [{"var": "g"}, 2]},
                        },
                    ],
                }
            ]
        },
        "tables": [
            {
                "id": "Q1",
                "title": "Awareness",
                "kind": "single",
                "variable": "Q1",
                "base": {"definition": "total", "label": "All respondents"},
            }
        ],
    }
    s.update(over)
    return s


@pytest.mark.rules("SPEC-001")
def test_minimal_valid() -> None:
    spec = TabSpec.model_validate(minimal())
    assert spec.significance.proportion_test == "z_pooled"
    assert spec.significance.mean_test == "welch"
    assert spec.significance.adjust == "bh"


@pytest.mark.rules("SPEC-001")
def test_unknown_key_rejected() -> None:
    s = minimal()
    s["tables"][0]["bse"] = {}
    with pytest.raises(ValidationError, match="bse"):
        TabSpec.model_validate(s)


@pytest.mark.rules("DATA-EXPR-001")
def test_code_string_filter_rejected() -> None:
    s = minimal()
    s["banner"]["groups"][0]["columns"][0]["filter"] = {"op": "python", "args": ["g == 1"]}
    with pytest.raises(ValidationError, match="invalid expression"):
        TabSpec.model_validate(s)


@pytest.mark.rules("TAB-BASE-001")
def test_base_definition_required_and_asked_needs_filter() -> None:
    s = minimal()
    del s["tables"][0]["base"]["definition"]
    with pytest.raises(ValidationError):
        TabSpec.model_validate(s)
    s = minimal()
    s["tables"][0]["base"] = {"definition": "asked", "label": "Aware"}
    with pytest.raises(ValidationError, match="asked"):
        TabSpec.model_validate(s)


def test_weight_needs_description() -> None:
    with pytest.raises(ValidationError, match="description"):
        TabSpec.model_validate(minimal(weighting={"variable": "w"}))


def test_table_kind_shape() -> None:
    s = minimal()
    s["tables"][0] = {**s["tables"][0], "kind": "multi"}
    with pytest.raises(ValidationError, match="missing its input"):
        TabSpec.model_validate(s)


def test_duplicate_ids() -> None:
    s = minimal()
    s["tables"].append(dict(s["tables"][0]))
    with pytest.raises(ValidationError, match="duplicate table ids"):
        TabSpec.model_validate(s)
    s = minimal()
    s["banner"]["groups"][0]["columns"][1]["id"] = "M"
    with pytest.raises(ValidationError, match="unique"):
        TabSpec.model_validate(s)


def test_net_needs_codes_or_items() -> None:
    s = minimal()
    s["tables"][0]["nets"] = [{"label": "Any", "codes": [1], "items": ["x"]}]
    with pytest.raises(ValidationError, match="exactly one"):
        TabSpec.model_validate(s)


def test_sig_levels() -> None:
    with pytest.raises(ValidationError):
        TabSpec.model_validate(minimal(significance={"levels": [95]}))
    spec = TabSpec.model_validate(minimal(significance={"levels": [0.99, 0.95]}))
    assert spec.significance.levels == [0.95, 0.99]


def test_round_trip_json() -> None:
    spec = TabSpec.model_validate(minimal())
    again = TabSpec.model_validate_json(spec.model_dump_json())
    assert again == spec
    assert "properties" in json.loads(json.dumps(TabSpec.model_json_schema()))


@pytest.mark.rules("CTX-SAMP-001")
def test_sample_design_has_no_default() -> None:
    s = minimal()
    del s["project"]["sample_design"]
    with pytest.raises(ValidationError, match="sample_design"):
        TabSpec.model_validate(s)


@pytest.mark.rules("MOD-FUN-001")
def test_funnel_must_declare_base_and_nesting() -> None:
    s = minimal()
    stage = {"label": "Aware", "filter": {"op": "eq", "args": [{"var": "a"}, 1]}}
    s["tables"][0] = {
        "id": "F1",
        "title": "Funnel",
        "kind": "funnel",
        "stages": [stage],
        "base": {"definition": "total", "label": "All"},
    }
    with pytest.raises(ValidationError, match="funnel_stage_base"):
        TabSpec.model_validate(s)
    s["tables"][0].update(funnel_stage_base="previous_stage", funnel_nested=True)
    TabSpec.model_validate(s)
