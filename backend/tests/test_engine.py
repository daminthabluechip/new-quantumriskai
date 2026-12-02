"""The engine connection. Expected values are worked out by hand from the request, not by the engine."""

import copy

import pytest
from fastapi.testclient import TestClient

URL = "/api/v1/engine/evaluate"

# Two bonds of 10 counts. Losses are 0 or 10 for each, independently, with probability 0.1 of 10.
CELLS = [(0, 0, 0.81), (0, 10, 0.09), (10, 0, 0.09), (10, 10, 0.01)]


def request(cells=CELLS, **changes) -> dict:
    body = {
        "unit": {"currency": "XTS", "value": "1"}, "term_years": 1,
        "bonds": [{"name": "A", "principal": 10}, {"name": "B", "principal": 10}], "threshold": 10,
        "cells": [{"first_loss": a, "second_loss": b, "probability": p} for a, b, p in cells],
        "omitted_mass": 0.0, "source": "synthetic test distribution", "synthetic": True,
    }
    body.update(changes)
    return body


def by_key(response) -> dict:
    return {row["key"]: row for row in response.json()["results"]}


def test_the_five_targets_match_hand_calculation(client: TestClient) -> None:
    # R1 = 0.09*10 + 0.09*10 + 0.01*20; R2 = 0.01; R3 = P(L > 10) = P(L = 20) = 0.01;
    # R4 = 0.01 * (20 - 10); R5 = 0.01.
    response = client.post(URL, json=request())
    assert response.status_code == 200
    rows = by_key(response)
    expected = {"expected_loss": 2.0, "joint_attachment": 0.01, "exceedance": 0.01, "stop_loss": 0.1,
                "both_exhausted": 0.01}
    assert list(rows) == list(expected)
    for key, value in expected.items():
        assert rows[key]["status"] == "evaluated"
        assert rows[key]["value"] == pytest.approx(value, abs=1e-12)
        assert rows[key]["lower"] == rows[key]["upper"] == rows[key]["value"]
        assert rows[key]["omitted_mass_used"] == 0.0


def test_codes_definitions_and_units_follow_the_specification(client: TestClient) -> None:
    rows = list(by_key(client.post(URL, json=request())).values())
    assert [r["code"] for r in rows] == ["R1", "R2", "R3", "R4", "R5"]
    assert [r["definition"] for r in rows] == [
        "E[L]", "P(L1 > 0 and L2 > 0)", "P(L > T)", "E[max(L − T, 0)]", "P(L1 = P1 and L2 = P2)"]
    assert [r["quantity"] for r in rows] == ["money_counts", "probability", "probability", "money_counts", "probability"]
    assert [r["unit"] is not None for r in rows] == [True, False, False, True, False]
    assert "XTS" in rows[0]["unit"]


def test_the_response_carries_the_labels_the_specification_requires(client: TestClient) -> None:
    body = client.post(URL, json=request()).json()
    assert body["source"] == "synthetic test distribution" and body["synthetic"] is True
    assert body["term_years"] == 1 and body["threshold"] == 10
    assert len(body["input_hash"]) == len(body["seal"]) == 64
    assert body["model_version"]
    assert body["use"] == "Decision support only. Not a guaranteed payout."
    assert "not confidence intervals" in body["bounds_note"]
    assert any("not the ADB model" in line for line in body["assumptions"])


def test_missing_probability_gives_bounds_and_no_single_value(client: TestClient) -> None:
    # The cell (10, 10) is not listed, and 0.01 is declared as omitted. s_f: R1 20, R2 1, R3 1, R4 10, R5 1.
    cells = [c for c in CELLS if c[:2] != (10, 10)]
    body = client.post(URL, json=request(cells, omitted_mass=0.01)).json()
    rows = {r["key"]: r for r in body["results"]}
    assert all(r["status"] == "bounded" and r["value"] is None for r in rows.values())
    expected = {"expected_loss": (1.8, 2.0), "joint_attachment": (0.0, 0.01), "exceedance": (0.0, 0.01),
                "stop_loss": (0.0, 0.1), "both_exhausted": (0.0, 0.01)}
    for key, (low, high) in expected.items():
        assert rows[key]["lower"] == pytest.approx(low, abs=1e-12)
        assert rows[key]["upper"] == pytest.approx(high, abs=1e-12)
        assert rows[key]["omitted_mass_used"] == pytest.approx(0.01)
        assert rows[key]["notes"]


def test_missing_probability_must_be_declared_never_silently_rescaled(client: TestClient) -> None:
    cells = [c for c in CELLS if c[:2] != (10, 10)]  # these add to 0.99
    error = rejected(client, request(cells, omitted_mass=0.0))
    assert error["code"] == "invalid_engine_input" and "sum to 0.99" in error["message"]


def test_without_a_threshold_r3_and_r4_are_not_computed(client: TestClient) -> None:
    rows = by_key(client.post(URL, json=request(threshold=None)))
    for key in ("exceedance", "stop_loss"):
        assert rows[key]["status"] == "not_computed" and rows[key]["value"] is None
        assert rows[key]["lower"] is None and "threshold" in rows[key]["reason"]
    assert rows["expected_loss"]["status"] == "evaluated" and rows["both_exhausted"]["status"] == "evaluated"


def test_bond_order_does_not_change_results(client: TestClient) -> None:
    swapped = request(bonds=[{"name": "B", "principal": 10}, {"name": "A", "principal": 10}])
    assert by_key(client.post(URL, json=swapped)) == by_key(client.post(URL, json=request()))


def test_unequal_bonds_and_cell_order(client: TestClient) -> None:
    # A has principal 10 and B 6. Cells given in any order. R5 = P(L1 = 10 and L2 = 6) = 0.3.
    cells = [(10, 6, 0.3), (0, 0, 0.5), (10, 0, 0.15), (0, 6, 0.05)]
    body = request(cells, bonds=[{"name": "A", "principal": 10}, {"name": "B", "principal": 6}], threshold=12)
    rows = by_key(client.post(URL, json=body))
    assert rows["both_exhausted"]["value"] == pytest.approx(0.3)
    assert rows["joint_attachment"]["value"] == pytest.approx(0.3)
    assert rows["expected_loss"]["value"] == pytest.approx(0.3 * 16 + 0.15 * 10 + 0.05 * 6)
    assert rows["exceedance"]["value"] == pytest.approx(0.3)  # L = 16 > 12
    assert rows["stop_loss"]["value"] == pytest.approx(0.3 * 4)


def test_the_same_request_gives_the_same_hashes(client: TestClient) -> None:
    first, second = (client.post(URL, json=request()).json() for _ in range(2))
    assert first["input_hash"] == second["input_hash"] and first["seal"] == second["seal"]
    other = client.post(URL, json=request(threshold=5)).json()
    assert other["input_hash"] != first["input_hash"] and other["seal"] != first["seal"]


# ---------- rejections ----------

def rejected(client: TestClient, body: dict, status: int = 422) -> dict:
    response = client.post(URL, json=body)
    assert response.status_code == status, response.text
    error = response.json()["error"]
    assert "results" not in response.json()
    return error


def test_data_that_is_not_marked_synthetic_is_refused(client: TestClient) -> None:
    rejected(client, request(synthetic=False))
    body = request()
    del body["synthetic"]
    rejected(client, body)


@pytest.mark.parametrize("change", [
    {"extra": 1}, {"term_years": 0}, {"term_years": -1}, {"threshold": -1}, {"threshold": 1.5},
    {"threshold": True}, {"omitted_mass": 1.5}, {"omitted_mass": -0.1}, {"source": ""}, {"cells": []},
    {"bonds": [{"name": "A", "principal": 10}]}, {"bonds": [{"name": "A", "principal": 0}, {"name": "B", "principal": 10}]},
    {"bonds": [{"name": "A", "principal": 10.5}, {"name": "B", "principal": 10}]},
    {"bonds": [{"name": "A", "principal": True}, {"name": "B", "principal": 10}]},
    {"unit": {"currency": "XTS"}}, {"unit": {"currency": "XTS", "value": "1", "extra": 1}},
])
def test_malformed_requests_are_rejected(client: TestClient, change) -> None:
    rejected(client, request(**change))


@pytest.mark.parametrize("cell", [
    {"first_loss": -1, "second_loss": 0, "probability": 0.1}, {"first_loss": 0, "second_loss": 0, "probability": 1.1},
    {"first_loss": 0, "second_loss": 0, "probability": -0.1}, {"first_loss": 0.5, "second_loss": 0, "probability": 0.1},
    {"first_loss": True, "second_loss": 0, "probability": 0.1}, {"first_loss": 0, "second_loss": 0},
    {"first_loss": 0, "second_loss": 0, "probability": 0.1, "extra": 1},
])
def test_malformed_cells_are_rejected(client: TestClient, cell) -> None:
    body = request()
    body["cells"][0] = cell
    rejected(client, body)


def test_engine_rules_are_reported_as_422_with_the_reason(client: TestClient) -> None:
    error = rejected(client, request(CELLS + [(0, 0, 0.0)]))
    assert error["code"] == "invalid_engine_input" and "twice" in error["message"]
    too_much = rejected(client, request([(0, 0, 0.9), (10, 10, 0.5)]))
    assert too_much["code"] == "invalid_engine_input" and "sum to 1.4" in too_much["message"]
    over_principal = rejected(client, request([(0, 0, 0.5), (11, 0, 0.5)]))
    assert over_principal["code"] == "invalid_engine_input"
    same_name = rejected(client, request(bonds=[{"name": "A", "principal": 10}, {"name": "A", "principal": 10}]))
    assert same_name["code"] == "invalid_engine_input"
    bad_unit = rejected(client, request(unit={"currency": "XTS", "value": "abc"}))
    assert bad_unit["code"] == "invalid_engine_input"


def test_too_many_cells_are_refused(client: TestClient) -> None:
    cells = [{"first_loss": i, "second_loss": 0, "probability": 0.0} for i in range(10_001)]
    rejected(client, request(cells=[]) | {"cells": cells})


def test_a_threshold_in_another_unit_cannot_be_mixed_in(client: TestClient) -> None:
    # The unit is given once for the whole request, so a threshold has no separate unit to get wrong.
    body = request()
    body["threshold"] = {"amount": 10, "unit": "USD"}
    rejected(client, body)


def test_errors_carry_a_request_id_and_no_trace(client: TestClient) -> None:
    response = client.post(URL, json=request(synthetic=False), headers={"X-Request-ID": "trace-9"})
    assert response.json()["error"]["request_id"] == "trace-9"
    assert "Traceback" not in response.text and "engine_service" not in response.text


# ---------- the example ----------

def test_the_example_is_a_valid_request_with_its_response(client: TestClient) -> None:
    example = client.get("/api/v1/engine/example").json()
    assert "not the ADB model" in example["description"]
    replay = client.post(URL, json=example["request"])
    assert replay.status_code == 200 and replay.json() == example["response"]
    rows = {r["key"]: r["value"] for r in example["response"]["results"]}
    assert rows["expected_loss"] == pytest.approx(2.0) and rows["both_exhausted"] == pytest.approx(0.01)


def test_the_openapi_description_makes_no_benchmark_claim(client: TestClient) -> None:
    schema = client.get("/api/v1/openapi.json").json()
    assert "No endpoint returns ADB benchmark results" in schema["info"]["description"]
    assert "/api/v1/engine/evaluate" in schema["paths"] and "/api/v1/engine/example" in schema["paths"]
    assert copy.deepcopy(schema["paths"]["/api/v1/engine/evaluate"])["post"]["tags"] == ["engine"]


# ---------- more checks, each in its own test ----------

def test_cells_with_different_numbers_of_distinct_losses(client: TestClient) -> None:
    # Three distinct first losses and two distinct second losses; only the last cell exhausts both bonds.
    cells = [(0, 0, 0.4), (5, 0, 0.3), (10, 6, 0.2), (5, 6, 0.1)]
    body = request(cells, bonds=[{"name": "A", "principal": 10}, {"name": "B", "principal": 6}], threshold=8)
    rows = by_key(client.post(URL, json=body))
    assert rows["both_exhausted"]["value"] == pytest.approx(0.2)
    assert rows["joint_attachment"]["value"] == pytest.approx(0.3)  # (10, 6) and (5, 6)
    assert rows["expected_loss"]["value"] == pytest.approx(0.3 * 5 + 0.2 * 16 + 0.1 * 11)
    assert rows["exceedance"]["value"] == pytest.approx(0.3)  # 16 and 11 are above 8
    assert rows["stop_loss"]["value"] == pytest.approx(0.2 * 8 + 0.1 * 3)


def test_no_bounded_result_ever_has_a_single_value(client: TestClient) -> None:
    for omitted in (0.01, 0.2, 0.5):
        cells = [(0, 0, round(1.0 - omitted, 12))]
        rows = by_key(client.post(URL, json=request(cells, omitted_mass=omitted)))
        for row in rows.values():
            if row["status"] == "bounded":
                assert row["value"] is None and row["lower"] < row["upper"]


def test_first_and_second_loss_are_not_swapped(client: TestClient) -> None:
    # A has principal 10 and B has 6. A loses 10 and B loses 0 with certainty.
    body = request([(10, 0, 1.0)], bonds=[{"name": "A", "principal": 10}, {"name": "B", "principal": 6}], threshold=5)
    rows = by_key(client.post(URL, json=body))
    assert rows["expected_loss"]["value"] == 10 and rows["joint_attachment"]["value"] == 0
    assert rows["exceedance"]["value"] == 1 and rows["stop_loss"]["value"] == 5 and rows["both_exhausted"]["value"] == 0


def test_the_declared_omitted_mass_sets_the_bounds(client: TestClient) -> None:
    # 0.8 listed at (0, 0); 0.2 not listed. R1 in [0, 0.2 * 20], R5 in [0, 0.2], R4 in [0, 0.2 * 10].
    rows = by_key(client.post(URL, json=request([(0, 0, 0.8)], omitted_mass=0.2)))
    assert (rows["expected_loss"]["lower"], rows["expected_loss"]["upper"]) == (0.0, pytest.approx(4.0))
    assert (rows["both_exhausted"]["lower"], rows["both_exhausted"]["upper"]) == (0.0, pytest.approx(0.2))
    assert rows["stop_loss"]["upper"] == pytest.approx(2.0)


def test_the_report_is_checked_against_the_inputs_it_was_built_from(client: TestClient, monkeypatch) -> None:
    from app.services import engine_service

    seen = []
    real = engine_service.check_report
    monkeypatch.setattr(engine_service, "check_report", lambda *args: seen.append(args) or real(*args))
    body = client.post(URL, json=request())
    assert body.status_code == 200 and len(seen) == 1
    report, distribution, bonds, threshold = seen[0]
    assert report.input_hash == body.json()["input_hash"] and distribution.source == "synthetic test distribution"
    assert bonds.names == ("A", "B") and threshold.amount == 10


def test_a_report_that_fails_the_check_returns_no_results(client: TestClient, monkeypatch) -> None:
    from app.services import engine_service
    from quantumrisk.core import EngineValidationError

    def refuse(*_args):
        raise EngineValidationError("report", "is not what E2 computes from these inputs")

    monkeypatch.setattr(engine_service, "check_report", refuse)
    response = client.post(URL, json=request())
    assert response.status_code == 422 and "results" not in response.json()


def test_the_schema_requires_synthetic_data_to_be_true(client: TestClient) -> None:
    schema = client.get("/api/v1/openapi.json").json()["components"]["schemas"]["EvaluateRequest"]
    assert schema["properties"]["synthetic"].get("const") is True and "synthetic" in schema["required"]


def test_the_example_response_repeats_the_labels(client: TestClient) -> None:
    response = client.get("/api/v1/engine/example").json()["response"]
    assert response["use"] == "Decision support only. Not a guaranteed payout." and response["synthetic"] is True
