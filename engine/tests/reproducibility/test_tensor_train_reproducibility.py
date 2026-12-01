"""Same seeds give the same tensor train and estimates, also in another process."""

import json
import subprocess
import sys

import numpy as np

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures import synthetic_tensor_train as syn
from quantumrisk.engines.quantum_inspired.estimator import TensorTrainEstimator


def fingerprint() -> dict:
    prop = syn.proposal(syn.problem(syn.random_table()), max_rank=3)
    prob = syn.problem(syn.random_table())
    result = TensorTrainEstimator(prop, 0.25).estimate(
        prob, syn.bonds(), syn.money(syn.THRESHOLD), samples=2_000, root_seed=9, replicate=2,
        problem_id=syn.PROBLEM)
    return {
        "proposal": prop.proposal_hash, "queries": prop.training_queries,
        "configuration": result.configuration_hash,
        "estimates": [t.estimate.hex() for t in result.targets],
    }


def test_repeated_runs_are_identical() -> None:
    assert fingerprint() == fingerprint()


def test_another_process_gives_the_same_result() -> None:
    code = (
        "import sys, json; sys.path[:0] = [sys.argv[1], sys.argv[2], sys.argv[3]];"
        "from test_tensor_train_reproducibility import fingerprint; print(json.dumps(fingerprint()))"
    )
    out = subprocess.run(
        [sys.executable, "-B", "-c", code, str(SRC_ROOT), str(ENGINE_ROOT / "tests"),
         str(ENGINE_ROOT / "tests" / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=240,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == fingerprint()


def test_the_construction_seed_changes_the_starting_choices_not_a_full_rank_result() -> None:
    first, second = syn.proposal(seed=1), syn.proposal(seed=2)
    states = np.array(syn.STATES)
    assert first.proposal_hash != second.proposal_hash
    assert np.allclose(first.mps.probability(states), second.mps.probability(states), atol=1e-10)
