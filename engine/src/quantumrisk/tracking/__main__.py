"""Commands: record, verify, replay.

    python -m quantumrisk.tracking record SPEC.json [--runs-dir DIR]
    python -m quantumrisk.tracking verify RUN
    python -m quantumrisk.tracking replay RUN [--runs-dir DIR]

RUN is a run ID, a run folder or a manifest file. Exit code 0 means success,
1 means a replay gave different results, 2 means an error.
"""

import argparse
import json
import sys
from pathlib import Path

from quantumrisk.core import QuantumRiskError
from quantumrisk.tracking.environment import REPOSITORY_ROOT
from quantumrisk.tracking.manifest import load_manifest, record_run, replay

DEFAULT_RUNS = REPOSITORY_ROOT / "var" / "runs"


def _find(run: str, runs_directory: Path) -> Path:
    direct = Path(run)
    return direct if direct.exists() else runs_directory / run


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quantumrisk.tracking")
    parser.add_argument("command", choices=("record", "verify", "replay"))
    parser.add_argument("target", help="a specification file (record) or a run (verify, replay)")
    parser.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS)
    options = parser.parse_args(arguments)
    try:
        if options.command == "record":
            specification = json.loads(Path(options.target).read_text(encoding="utf-8"))
            path = record_run(specification, options.runs_dir)
            manifest = load_manifest(path)
            print(f"recorded run {manifest['identity']['run_id']}")
            print(f"manifest: {path}")
            if manifest["code"]["uncommitted_changes"]:
                print("warning: there were uncommitted changes; the commit alone does not identify the code")
            return 0
        if options.command == "verify":
            manifest = load_manifest(_find(options.target, options.runs_dir))
            print(f"run {manifest['identity']['run_id']}: complete, fingerprints match (not a proof of origin)")
            return 0
        report = replay(_find(options.target, options.runs_dir))
        for item in report.environment_differences:
            print(f"environment differs: {item}")
        if report.identical_results:
            print(f"run {report.run_id}: replayed results are identical")
            return 0
        print(f"run {report.run_id}: results DIFFER, first at {report.first_difference}")
        return 1
    except (QuantumRiskError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
