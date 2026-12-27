import pytest

from quorum.plan import BRIEF, Plan, decode


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"min_age": 1},
        {"sex": True},
        {"sex": "F", "sql": "select 1"},
        {"anchor": {"drug": "metformin"}, "min_age": True},
        {"all": [{"drug": "x' OR 1=1"}]},
        {"all": [{"lab": "4548-4", "op": ">", "unit": "mg", "value": 3}]},
        {"all": [{"lab": "4548-4", "op": ">", "unit": "%", "value": True}]},
        {"all": [{"product": "123", "when": "after"}]},
        {"all": [{"diagnosis": "123"}] * 9},
        {"anchor": {"lab": "4548-4", "when": "before"}},
        {"all": [{"diagnosis": "1", "lab": "2"}]},
    ],
)
def test_invalid(bad):
    with pytest.raises(ValueError):
        Plan.parse(bad)


def test_duplicate():
    with pytest.raises(ValueError):
        decode(b'{"sex":"F","sex":"M"}')


def test_exact_number():
    input_plan = decode(
        b'{"all":[{"lab":"4548-4","op":">","value":5.70000000000000000000001,"unit":"%"}]}'
    )
    assert input_plan.all[0].value == "5.70000000000000000000001"
    assert Plan.parse(BRIEF).anchor.term == "metformin"
