"""Manifests: completeness, code identity, privacy, memory, immutability, replay and commands."""

import copy
import getpass
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_run_specs import combined_model, spec
from quantumrisk.core import EngineValidationError, QuantumRiskError
from quantumrisk.tracking import environment, manifest as records
from quantumrisk.tracking.__main__ import main

REPOSITORY = ENGINE_ROOT.parent
METHOD_NAMES = ("exact", "monte_carlo", "scrambled_sobol", "stratified", "importance")


@pytest.fixture(scope="module")
def recorded(tmp_path_factory) -> dict:
    """One real recorded run per method (each runs in its own process)."""
    folder = tmp_path_factory.mktemp("runs")
    return {name: records.record_run(spec(name), folder) for name in METHOD_NAMES}


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def rewrite(path: Path, data: dict, folder: Path, recompute: bool) -> Path:
    """Save an altered copy, optionally recomputing its fingerprint as a determined editor could."""
    altered = copy.deepcopy(data)
    if recompute:
        altered["manifest_sha256"] = records._manifest_hash(altered)
    target = folder / "altered.json"
    target.write_text(json.dumps(altered), encoding="utf-8")
    return target


# ---------- completeness and contents ----------

@pytest.mark.parametrize("name", METHOD_NAMES)
def test_a_run_produces_a_complete_manifest_that_loads(recorded, name: str) -> None:
    data = records.load_manifest(recorded[name])
    records.check_complete(data)
    assert recorded[name].parent.name == data["identity"]["run_id"]
    assert data["configuration"]["specification"] == spec(name)
    assert data["reference_error"]["status"] == "not_computed"
    assert data["labels"]["use"] == "Decision support only. Not a guaranteed payout."
    assert data["labels"]["synthetic"] is True and data["labels"]["engine_version"] == "0.1.0"
    assert data["cost"]["inference"]["query_definition"].startswith("undecided")
    assert data["cost"]["wall_seconds"] > 0 and data["code"]["lock_file"] is None


def test_randomness_cost_and_inputs_are_recorded(recorded) -> None:
    data = records.load_manifest(recorded["monte_carlo"])
    assert data["randomness"] == {"root_seed": 7, "bit_generator": "PCG64",
                                  "streams": [["monte_carlo", 0], ["monte_carlo", 1], ["monte_carlo", 2]]}
    assert data["cost"]["inference"]["samples_drawn"] == 768
    assert data["method"]["budget"] == {"samples": 256, "replicates": 3}
    assert data["inputs"]["models"] == [
        {"type": "shock", "source": "synthetic shock model", "licence": "synthetic", "synthetic": True}]
    proposal = records.load_manifest(recorded["importance"])
    assert [m["source"] for m in proposal["inputs"]["models"]] == ["synthetic shock model", "synthetic proposal"]
    assert proposal["labels"]["data_sources"] == ["synthetic proposal", "synthetic shock model"]
    assert proposal["cost"]["training"]["declared_proposal_tuning_samples"] == 123


@pytest.mark.parametrize("name", sorted(set(records.REQUIRED) | set(records.NULLABLE)))
def test_removing_any_required_field_fails_the_check(recorded, name: str) -> None:
    data = read(recorded["monte_carlo"])
    node = data
    parts = name.split(".")
    for part in parts[:-1]:
        node = node[part]
    del node[parts[-1]]
    with pytest.raises(EngineValidationError, match="missing"):
        records.check_complete(data)


@pytest.mark.parametrize("name", ["code.commit", "hardware.cpu", "cost.peak_memory_bytes", "labels.use",
                                  "results.kind"])
def test_an_empty_required_field_fails_the_check(recorded, name: str, tmp_path: Path) -> None:
    data = read(recorded["monte_carlo"])
    group, key = name.split(".")
    data[group][key] = None
    with pytest.raises(EngineValidationError, match="empty"):
        records.load_manifest(rewrite(recorded["monte_carlo"], data, tmp_path, recompute=True))


# ---------- hardware on Linux (simulated; the readers are plain file and system calls) ----------

TWO_CORES_FOUR_THREADS = "\n\n".join(
    f"processor\t: {n}\nmodel name\t: Test CPU 1.0\nphysical id\t: 0\ncore id\t\t: {n % 2}" for n in range(4)
) + "\n"


def test_linux_cores_and_cpu_name_come_from_cpuinfo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "cpuinfo").write_text(TWO_CORES_FOUR_THREADS, encoding="utf-8")
    monkeypatch.setattr(environment, "CPUINFO", tmp_path / "cpuinfo")
    monkeypatch.setattr(environment.sys, "platform", "linux")
    assert environment._physical_cores() == 2
    assert environment._cpu_name() == "Test CPU 1.0"


def test_linux_cores_are_unknown_when_not_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "cpuinfo").write_text("processor\t: 0\n", encoding="utf-8")
    monkeypatch.setattr(environment, "CPUINFO", tmp_path / "cpuinfo")
    assert environment._linux_physical_cores() is None
    monkeypatch.setattr(environment, "CPUINFO", tmp_path / "absent")
    assert environment._linux_physical_cores() is None


def test_linux_memory_comes_from_sysconf(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {"SC_PAGE_SIZE": 4096, "SC_PHYS_PAGES": 1000}
    monkeypatch.setattr(environment.sys, "platform", "linux")
    monkeypatch.setattr(environment.os, "sysconf", values.__getitem__, raising=False)
    assert environment._total_memory_bytes() == 4_096_000

    def unsupported(name: str) -> int:
        raise ValueError(name)

    monkeypatch.setattr(environment.os, "sysconf", unsupported, raising=False)
    assert environment._total_memory_bytes() is None


@pytest.mark.parametrize("name", ["physical_cores", "total_memory_bytes"])
def test_a_hardware_value_the_system_does_not_report_may_be_null(recorded, name: str) -> None:
    data = read(recorded["monte_carlo"])
    data["hardware"][name] = None
    records.check_complete(data)


# ---------- code identity ----------

def git(repository: Path, *arguments: str) -> str:
    return subprocess.run(["git", "-C", str(repository), *arguments], capture_output=True, text=True,
                          check=True).stdout.strip()


def test_the_recorded_commit_is_the_current_one(recorded) -> None:
    data = records.load_manifest(recorded["exact"])
    assert data["code"]["commit"] == git(REPOSITORY, "rev-parse", "HEAD")
    assert data["code"]["uncommitted_changes"] is bool(git(REPOSITORY, "status", "--porcelain"))
    assert data["code"]["source_fingerprint"] == environment.source_fingerprint()


def test_the_uncommitted_changes_flag_follows_a_temporary_repository(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    (tmp_path / "file.txt").write_text("one", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "x")
    clean = environment.git_state(tmp_path)
    assert clean["uncommitted_changes"] is False and len(clean["commit"]) == 40
    (tmp_path / "file.txt").write_text("two", encoding="utf-8")
    assert environment.git_state(tmp_path)["uncommitted_changes"] is True
    (tmp_path / "file.txt").write_text("one", encoding="utf-8")
    (tmp_path / "new.txt").write_text("untracked", encoding="utf-8")
    assert environment.git_state(tmp_path)["uncommitted_changes"] is True


def test_a_folder_without_a_commit_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(EngineValidationError, match="commit"):
        environment.git_state(tmp_path / "nowhere")


def test_the_source_fingerprint_follows_contents_and_names_but_not_line_endings(tmp_path: Path) -> None:
    package = tmp_path / "quantumrisk"
    package.mkdir()
    (package / "a.py").write_bytes(b"x = 1\ny = 2\n")
    base = environment.source_fingerprint(tmp_path)
    (package / "a.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    assert environment.source_fingerprint(tmp_path) == base
    (package / "a.py").write_bytes(b"x = 1\ny = 3\n")
    changed = environment.source_fingerprint(tmp_path)
    (package / "a.py").write_bytes(b"x = 1\ny = 2\n")
    (package / "a.py").rename(package / "b.py")
    renamed = environment.source_fingerprint(tmp_path)
    assert len({base, changed, renamed}) == 3


def test_dependencies_are_listed_and_fingerprinted(recorded) -> None:
    code = records.load_manifest(recorded["exact"])["code"]
    assert "numpy==2.5.5" in code["installed_packages"] and "scipy==1.18.1" in code["installed_packages"]
    assert code["installed_packages_hash"] == environment.sha256_json(code["installed_packages"])
    assert set(code["requirement_file_hashes"]) == {"backend/requirements.txt", "backend/requirements-dev.txt"}
    assert all(len(v) == 64 for v in code["requirement_file_hashes"].values())


# ---------- hardware, threads, memory ----------

def test_hardware_fields_are_plausible_and_the_run_used_one_thread(recorded) -> None:
    hardware = records.load_manifest(recorded["monte_carlo"])["hardware"]
    assert hardware["logical_processors"] == os.cpu_count() >= hardware["physical_cores"] >= 1
    assert hardware["total_memory_bytes"] > 2**30 and len(hardware["cpu"]) > 3
    assert hardware["python_version"] == platform.python_version() and hardware["gpu"] == "not used"
    assert hardware["thread_settings"] == {name: "1" for name in environment.THREAD_VARIABLES}


def test_peak_memory_includes_a_large_allocation() -> None:
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); import numpy as np;"
        "from quantumrisk.tracking.memory import peak_memory_bytes;"
        "before = peak_memory_bytes(); block = np.ones(200 * 2**20, dtype=np.uint8); del block;"
        "print(before, peak_memory_bytes())"
    )
    out = subprocess.run([sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True,
                         check=True, timeout=120).stdout.split()
    before, after = int(out[0]), int(out[1])
    assert after - before >= 190 * 2**20  # the block was freed again: only a PEAK counter still shows it


def test_the_recorded_peak_is_not_below_the_value_before_the_run(recorded) -> None:
    for path in recorded.values():
        cost = records.load_manifest(path)["cost"]
        assert cost["peak_memory_bytes"] >= cost["peak_memory_before_bytes"] > 10 * 2**20


# ---------- privacy ----------

def private_strings() -> list[str]:
    values = [getpass.getuser(), str(Path.home()), platform.node(), str(REPOSITORY), REPOSITORY.as_posix(),
              str(SRC_ROOT), sys.executable, sys.prefix]
    return [v for v in values if v and len(v) > 2]


@pytest.mark.parametrize("name", METHOD_NAMES)
def test_no_user_machine_or_path_appears_in_a_manifest(recorded, name: str) -> None:
    text = json.dumps(read(recorded[name]), ensure_ascii=False).replace("\\\\", "\\").lower()
    for value in private_strings():
        assert value.lower() not in text, "a private value was written into the manifest"


def test_no_text_in_a_manifest_looks_like_an_absolute_path(recorded) -> None:
    def strings(value):
        if isinstance(value, dict):
            for child in value.values():
                yield from strings(child)
        elif isinstance(value, list):
            for child in value:
                yield from strings(child)
        elif isinstance(value, str):
            yield value

    for path in recorded.values():
        for text in strings(read(path)):
            assert ":\\" not in text and ":/Users" not in text and not text.startswith(("/home/", "/Users/")), text


# ---------- immutability and failure ----------

def test_the_manifest_is_read_only(recorded) -> None:
    mode = recorded["exact"].stat().st_mode
    assert not mode & stat.S_IWRITE
    with pytest.raises(PermissionError):
        recorded["exact"].write_text("changed", encoding="utf-8")


def test_an_existing_run_folder_is_never_overwritten(tmp_path: Path, monkeypatch) -> None:
    class Fixed:
        hex = "0" * 32

    monkeypatch.setattr(records.uuid, "uuid4", lambda: Fixed())
    moment = records.datetime(2026, 1, 1, tzinfo=records.timezone.utc)
    monkeypatch.setattr(records, "datetime", type("Clock", (), {"now": staticmethod(lambda tz: moment)}))
    first = records.record_run(spec("exact"), tmp_path)
    original = first.read_bytes()
    with pytest.raises(FileExistsError):
        records.record_run(spec("monte_carlo"), tmp_path)
    assert first.read_bytes() == original


def test_two_records_of_the_same_run_get_separate_folders(tmp_path: Path) -> None:
    first, second = (records.record_run(spec("exact"), tmp_path) for _ in range(2))
    assert first.parent != second.parent and first.is_file() and second.is_file()


@pytest.mark.parametrize(
    "change",
    [lambda d: d["results"]["runs"][0]["targets"][0].update(estimate=1.0),
     lambda d: d["code"].update(commit="0" * 40), lambda d: d["cost"].update(peak_memory_bytes=1),
     lambda d: d["labels"].update(synthetic=False), lambda d: d["identity"].update(title="other")],
)
def test_any_edited_value_fails_the_check(recorded, tmp_path: Path, change) -> None:
    data = read(recorded["monte_carlo"])
    change(data)
    with pytest.raises(EngineValidationError, match="has been changed"):
        records.load_manifest(rewrite(recorded["monte_carlo"], data, tmp_path, recompute=False))


@pytest.mark.parametrize("part", ["configuration", "inputs"])
def test_inner_fingerprints_are_checked_even_after_the_outer_one_is_recomputed(recorded, tmp_path, part) -> None:
    data = read(recorded["monte_carlo"])
    data["configuration"]["specification"]["model"]["caps"] = [9, 9]
    if part == "inputs":
        data["configuration"]["sha256"] = environment.sha256_json(data["configuration"]["specification"])
    with pytest.raises(EngineValidationError, match="fingerprint"):
        records.load_manifest(rewrite(recorded["monte_carlo"], data, tmp_path, recompute=True))


@pytest.mark.parametrize("data", [spec("stratified", threshold=None), {**spec(), "model": None},
                                  spec("exact", combined_model(), method={"type": "exact", "count_limits": None}),
                                  {**spec(), "budget": {"samples": 10**12, "replicates": 1}}],
                         ids=["fails while running", "bad model", "bad limits", "budget too large"])
def test_a_failing_run_writes_nothing(tmp_path: Path, data) -> None:
    data = copy.deepcopy(data)
    if data.get("method", {}).get("type") == "stratified":
        data["method"]["neyman_target"] = "exceedance"  # needs a threshold, so the run itself fails
    with pytest.raises(QuantumRiskError):
        records.record_run(data, tmp_path / "runs")
    assert not (tmp_path / "runs").exists()


def test_an_unreadable_commit_writes_nothing(tmp_path: Path, monkeypatch) -> None:
    def broken(*args, **kwargs):
        raise EngineValidationError("git", "the commit could not be read")

    monkeypatch.setattr(environment, "git_state", broken)
    with pytest.raises(EngineValidationError, match="commit"):
        records.record_run(spec("exact"), tmp_path / "runs")
    assert not (tmp_path / "runs").exists()


def test_a_source_change_during_the_run_writes_nothing(tmp_path: Path, monkeypatch) -> None:
    values = iter(["a" * 64, "b" * 64])
    monkeypatch.setattr(environment, "source_fingerprint", lambda *a: next(values))
    with pytest.raises(EngineValidationError, match="changed during the run"):
        records.record_run(spec("exact"), tmp_path / "runs")
    assert not (tmp_path / "runs").exists()


# ---------- replay ----------

@pytest.mark.parametrize("name", METHOD_NAMES)
def test_replay_gives_identical_results(recorded, name: str) -> None:
    report = records.replay(recorded[name])
    assert report.identical_results and report.first_difference is None
    assert not any(d.startswith("code.source") for d in report.environment_differences)


@pytest.mark.parametrize("name", ["exact", "monte_carlo"])
def test_replay_detects_an_altered_result_even_with_a_recomputed_hash(recorded, tmp_path: Path, name) -> None:
    data = read(recorded[name])
    if name == "exact":
        row = data["results"]["targets"][0]
        row["lower"] = row["lower"] + 1e-9
        expected = "results.targets[0].lower"
    else:
        row = data["results"]["runs"][2]["targets"][4]
        row["estimate"] = row["estimate"] + 1e-12
        expected = "results.runs[2].targets[4].estimate"
    report = records.replay(rewrite(recorded[name], data, tmp_path, recompute=True))
    assert report.identical_results is False and report.first_difference == expected


def test_replay_detects_a_changed_seed_in_the_configuration(recorded, tmp_path: Path) -> None:
    data = read(recorded["monte_carlo"])
    data["configuration"]["specification"]["root_seed"] = 8
    data["configuration"]["sha256"] = environment.sha256_json(data["configuration"]["specification"])
    report = records.replay(rewrite(recorded["monte_carlo"], data, tmp_path, recompute=True))
    assert not report.identical_results


def test_replay_lists_environment_differences(recorded, tmp_path: Path) -> None:
    data = read(recorded["exact"])
    data["code"]["source_fingerprint"] = "0" * 64
    data["code"]["installed_packages_hash"] = "0" * 64
    data["hardware"]["python_version"] = "0.0.0"
    report = records.replay(rewrite(recorded["exact"], data, tmp_path, recompute=True))
    assert report.identical_results  # results still match; the differences are reported separately
    assert {"code.source_fingerprint", "code.installed_packages_hash", "hardware.python_version"} <= set(
        report.environment_differences)


@pytest.mark.parametrize(
    ("first", "second", "where"),
    [({"a": 1}, {"a": 1}, None), ({"a": 1}, {"a": 1.0}, "results.a"), ({"a": [1, 2]}, {"a": [1, 3]}, "results.a[1]"),
     ({"a": 1}, {"b": 1}, "results"), ([1], [1, 2], "results"), (0.1 + 0.2, 0.3, "results"), (None, 0, "results")],
)
def test_results_are_compared_exactly(first, second, where) -> None:
    assert records.first_difference(first, second) == where


# ---------- commands ----------

def test_commands_record_verify_and_replay(tmp_path: Path, capsys) -> None:
    specification = tmp_path / "spec.json"
    specification.write_text(json.dumps(spec("monte_carlo")), encoding="utf-8")
    runs = tmp_path / "runs"
    assert main(["record", str(specification), "--runs-dir", str(runs)]) == 0
    run_id = next(runs.iterdir()).name
    assert run_id in capsys.readouterr().out
    assert main(["verify", run_id, "--runs-dir", str(runs)]) == 0
    assert main(["replay", str(runs / run_id)]) == 0
    assert "identical" in capsys.readouterr().out

    data = read(runs / run_id / "manifest.json")
    data["results"]["runs"][0]["targets"][0]["estimate"] += 1.0
    assert main(["replay", str(rewrite(runs, data, tmp_path, recompute=True))]) == 1
    assert "DIFFER" in capsys.readouterr().out
    assert main(["verify", str(rewrite(runs, data, tmp_path, recompute=False))]) == 2
    assert main(["verify", "no-such-run", "--runs-dir", str(runs)]) == 2


@pytest.mark.skipif(shutil.which("powershell") is None, reason="needs Windows PowerShell")
def test_the_reproduce_script_replays_a_run(recorded) -> None:
    script = REPOSITORY / "scripts" / "reproduce.ps1"
    completed = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(recorded["exact"])],
        capture_output=True, text=True, timeout=300,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "identical" in completed.stdout


def test_the_example_specification_is_valid() -> None:
    from quantumrisk.tracking.spec import parse_spec

    parse_spec(read(ENGINE_ROOT / "examples" / "run_case_a_monte_carlo.json"))
