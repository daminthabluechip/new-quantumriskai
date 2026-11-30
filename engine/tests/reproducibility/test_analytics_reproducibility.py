"""Reproducibility of E2 results (test plan §9). SYNTHETIC data only."""

import json
import subprocess
import sys

import numpy as np

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_distributions import XTS, XTS_CENT, SYN_A_BONDS, bond_pair, distribution, syn_a, syn_a_table
from quantumrisk.analytics import TargetId, evaluate_distribution
from quantumrisk.core import Money


def snapshot(report) -> list:
    return [report.input_hash] + [[r.status.value, r.lower, r.upper] for r in report.results]


def test_repeated_evaluation_is_identical() -> None:
    t = Money(100, XTS)
    assert snapshot(evaluate_distribution(syn_a(), SYN_A_BONDS, t)) == snapshot(
        evaluate_distribution(syn_a(), SYN_A_BONDS, t)
    )


def test_identical_in_a_separate_process() -> None:
    code = (
        "import sys, json; sys.path[:0] = [sys.argv[1], sys.argv[2]];"
        "from fixtures.synthetic_distributions import syn_a, SYN_A_BONDS, XTS;"
        "from quantumrisk.analytics import evaluate_distribution;"
        "from quantumrisk.core import Money;"
        "r = evaluate_distribution(syn_a(), SYN_A_BONDS, Money(100, XTS));"
        "print(json.dumps([r.input_hash] + [[x.status.value, x.lower, x.upper] for x in r.results]))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(ENGINE_ROOT / "tests")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot(
        evaluate_distribution(syn_a(), SYN_A_BONDS, Money(100, XTS))
    )


def test_input_hash_is_stable_and_sensitive() -> None:
    base_threshold = Money(100, XTS)

    def digest(dist=None, bonds=SYN_A_BONDS, threshold=base_threshold) -> str:
        return evaluate_distribution(dist if dist is not None else syn_a(), bonds, threshold).input_hash

    assert digest() == digest()

    changed_table = syn_a_table()
    changed_table[0, 0] -= 0.01
    changed_table[0, 1] += 0.01
    cent_bonds = bond_pair(100, 60, unit=XTS_CENT)
    variants = {
        "probability": digest(distribution((0, 40, 100), (0, 25, 60), changed_table)),
        "support": digest(distribution((0, 41, 100), (0, 25, 60), syn_a_table())),
        "principal": digest(bonds=bond_pair(101, 60)),
        "unit": evaluate_distribution(syn_a(unit=XTS_CENT), cent_bonds, Money(100, XTS_CENT)).input_hash,
        "threshold": digest(threshold=Money(101, XTS)),
        "no threshold": digest(threshold=None),
        "term": digest(syn_a(term_years=2.0)),
        "source": digest(syn_a(source="another synthetic source")),
        "synthetic flag": digest(syn_a(synthetic=False)),
    }
    assert digest() not in variants.values()
    assert len(set(variants.values())) == len(variants)


def test_evaluation_uses_no_random_state() -> None:
    np.random.seed(123)  # the test's own legacy state, only to detect consumption
    before = np.random.get_state()[1].copy()
    evaluate_distribution(syn_a(), SYN_A_BONDS, Money(100, XTS))
    assert np.array_equal(np.random.get_state()[1], before)


def test_inputs_are_not_modified() -> None:
    dist = syn_a()
    probabilities = dist.joint.probabilities.copy()
    axes = [a.copy() for a in dist.joint.axes]
    evaluate_distribution(dist, SYN_A_BONDS, Money(100, XTS))
    assert np.array_equal(dist.joint.probabilities, probabilities)
    assert all(np.array_equal(a, b) for a, b in zip(dist.joint.axes, axes, strict=True))
    assert all(not a.flags.writeable for a in dist.joint.axes)
    assert [r.target for r in evaluate_distribution(dist, SYN_A_BONDS).results] == list(TargetId)
