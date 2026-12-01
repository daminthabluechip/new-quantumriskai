"""Run records at their edges, checked through what actually reaches the disk. SYNTHETIC specifications."""

import copy
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import SRC_ROOT
from fixtures.synthetic_run_specs import spec
from quantumrisk.core import EngineValidationError
from quantumrisk.tracking import environment, manifest as records


@pytest.mark.parametrize(
    "change",
    [lambda d: d["method"].update(confidence=0.99), lambda d: d.update(seed=3),
     lambda d: d["model"].update(correlation=0.5), lambda d: d["budget"].update(wall_seconds=10)],
    ids=["method", "top", "model", "budget"],
)
def test_a_misspelled_or_unused_setting_is_never_silently_ignored(tmp_path: Path, change) -> None:
    data = spec()
    change(data)
    with pytest.raises(EngineValidationError, match="unknown keys"):
        records.record_run(data, tmp_path / "runs")
    assert not (tmp_path / "runs").exists()


def test_data_not_labelled_synthetic_never_reach_the_disk(tmp_path: Path) -> None:
    data = spec()
    data["model"]["synthetic"] = False
    with pytest.raises(EngineValidationError):
        records.record_run(data, tmp_path / "runs")
    assert not list(tmp_path.rglob("*"))


@pytest.mark.parametrize("replicates", [2, 4])
def test_a_stored_run_with_several_replicates_holds_a_combined_result(tmp_path: Path, replicates: int) -> None:
    data = spec(budget={"samples": 64, "replicates": replicates})
    stored = records.load_manifest(records.record_run(data, tmp_path))["results"]
    assert stored["combined"]["status"] == "computed" and len(stored["combined"]["targets"]) == 5
    assert all(row["interval"] is not None for row in stored["combined"]["targets"])
    assert len(stored["runs"]) == replicates


def test_an_existing_empty_folder_with_the_same_name_is_not_used(tmp_path: Path, monkeypatch) -> None:
    class Fixed:
        hex = "f" * 32

    moment = records.datetime(2026, 2, 2, tzinfo=records.timezone.utc)
    monkeypatch.setattr(records.uuid, "uuid4", lambda: Fixed())
    monkeypatch.setattr(records, "datetime", type("Clock", (), {"now": staticmethod(lambda tz: moment)}))
    taken = tmp_path / f"20260202T000000Z-{'f' * 12}"
    taken.mkdir()
    with pytest.raises(FileExistsError):
        records.record_run(spec("exact"), tmp_path)
    assert list(taken.iterdir()) == []


def test_a_stored_manifest_cannot_be_opened_for_writing(tmp_path: Path) -> None:
    path = records.record_run(spec("exact"), tmp_path)
    assert not os.access(path, os.W_OK)
    with pytest.raises(PermissionError):
        open(path, "a", encoding="utf-8").close()


def test_a_one_character_change_to_a_copy_of_the_engine_changes_its_fingerprint(tmp_path: Path) -> None:
    shutil.copytree(SRC_ROOT / "quantumrisk", tmp_path / "quantumrisk", ignore=shutil.ignore_patterns("__pycache__"))
    assert environment.source_fingerprint(tmp_path) == environment.source_fingerprint()
    target = tmp_path / "quantumrisk" / "analytics" / "targets.py"
    target.write_bytes(target.read_bytes() + b"#")
    assert environment.source_fingerprint(tmp_path) != environment.source_fingerprint()


def test_peak_memory_never_goes_down_after_memory_is_released() -> None:
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "from quantumrisk.tracking.memory import peak_memory_bytes as peak;"
        "start = peak(); block = bytearray(b'x') * (150 * 2**20); high = peak(); del block;"
        "print(start, high, peak())"
    )
    out = subprocess.run([sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True,
                         check=True, timeout=120).stdout.split()
    start, high, after = (int(v) for v in out)
    assert after >= high >= start + 140 * 2**20
