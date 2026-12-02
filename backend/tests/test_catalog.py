"""The catalog must mirror the specification exactly and must not invent anything."""

from fastapi.testclient import TestClient


def test_catalog_lists_spec_content(client: TestClient) -> None:
    body = client.get("/api/v1/catalog").json()

    mvp = [m for m in body["modules"] if m["priority"] in {"MVP", "MVP research"}]
    assert len(mvp) == 8
    assert len(body["modules"]) == 10

    assert [s["key"] for s in body["scenarios"]] == [
        "base", "independent", "common_shock", "rain_stress", "rain_cover",
    ]
    assert [t["definition"] for t in body["risk_targets"]] == [
        "E[L]",
        "P(L1 > 0 and L2 > 0)",
        "P(L > T)",
        "E[max(L − T, 0)]",
        "P(L1 = P1 and L2 = P2)",
    ]


def test_catalog_marks_missing_information(client: TestClient) -> None:
    body = client.get("/api/v1/catalog").json()
    assert all(s["definition_status"] == "pending_official_material" for s in body["scenarios"])
    # The engine evaluates the targets on supplied synthetic distributions; the ADB model is missing.
    assert all(t["implementation_status"] == "in_progress" for t in body["risk_targets"])
    assert any("Threshold T" in item for item in body["benchmark"]["missing"])
    assert any("reference values" in item for item in body["benchmark"]["missing"])


def test_catalog_benchmark_matches_spec(client: TestClient) -> None:
    bench = client.get("/api/v1/catalog").json()["benchmark"]
    assert bench["countries"] == ["Kyrgyz Republic", "Tajikistan"]
    assert bench["principal_per_country_usd"] == 80_000_000
    assert bench["earthquake_component_usd"] + bench["precipitation_component_usd"] == 80_000_000
    assert bench["term_years"] == 3
