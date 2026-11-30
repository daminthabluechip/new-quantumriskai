"""E5 reproducibility (test plan §2). SYNTHETIC inputs."""

import json
import subprocess
import sys

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_hazard import amount, frequency
from quantumrisk.models.hazard import compound_poisson_direct, compound_poisson_panjer


def snapshot() -> list:
    results = [compound_poisson_direct(frequency(1.3), amount("mix"), 15, 12),
               compound_poisson_panjer(frequency(1.3), amount("with_zero"), 12)]
    return [[r.distribution.probabilities.tolist(), r.distribution.omitted_mass, r.input_hash] for r in results]


def test_repeated_and_separate_process_results_are_identical() -> None:
    assert snapshot() == snapshot()
    code = (
        "import sys, json; sys.path[:0] = sys.argv[1:];"
        "from test_hazard_reproducibility import snapshot; print(json.dumps(snapshot()))"
    )
    tests = ENGINE_ROOT / "tests"
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(tests), str(tests / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot()


def test_runs_with_different_severities_never_share_a_hash() -> None:
    first = compound_poisson_panjer(frequency(1.0), amount({1: 0.5, 2: 0.5}), 6)
    second = compound_poisson_panjer(frequency(1.0), amount({1: 0.5, 3: 0.5}), 6)
    assert first.input_hash != second.input_hash


def test_a_synthetic_severity_keeps_the_result_synthetic_even_with_an_unlabelled_rate() -> None:
    result = compound_poisson_direct(frequency(1.0, synthetic=False), amount("mix"), 5, None)
    assert result.synthetic is True
