import pytest

from api.audit import process


def test_single_query_audit():
    response = process(
        {"queries": ["SELECT AVG(gross_amount) AS total_revenue FROM orders"]}
    )
    assert response["groups"][0]["comparisons"][0]["findings"]


@pytest.mark.parametrize(
    "body",
    [
        None,
        {},
        {"queries": []},
        {"dialect": "unknown", "queries": ["select 1"]},
        {"queries": [None]},
        {"action": "bad"},
        {"dictionary": {"metrics": [{}]}},
    ],
)
def test_bad_payload(body):
    with pytest.raises(ValueError):
        process(body)


def test_dictionary_validation():
    assert process({"action": "validate"})["valid"]
