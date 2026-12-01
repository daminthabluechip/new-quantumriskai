"""Commands: compare, verify, criterion (comparison rules version 1, section 5).

    python -m quantumrisk.harness compare PROTOCOL.json STUDY.json [--out DIR]
    python -m quantumrisk.harness verify REPORT_FOLDER
    python -m quantumrisk.harness criterion REPORT_FOLDER

Exit code 0 means success and 2 an error.
"""

import argparse
import json
import sys
from pathlib import Path

from quantumrisk.core import QuantumRiskError
from quantumrisk.harness.compare import compare, load_report, render_table
from quantumrisk.harness.criterion import evaluate_criterion, render_criterion
from quantumrisk.tracking.environment import REPOSITORY_ROOT

DEFAULT_OUTPUT = REPOSITORY_ROOT / "var" / "comparisons"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quantumrisk.harness")
    parser.add_argument("command", choices=("compare", "verify", "criterion"))
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    options = parser.parse_args(arguments)
    try:
        if options.command == "compare":
            if len(options.files) != 2:
                parser.error("compare needs a protocol file and a study file")
            protocol_path, study_path = options.files
            protocol, study = (json.loads(p.read_text(encoding="utf-8")) for p in (protocol_path, study_path))
            path = compare(protocol, study, options.out, protocol_path)
            print(render_table(load_report(path)))
            print(f"\nreport: {path}")
            return 0
        report = load_report(options.files[0])
        if options.command == "criterion":
            print(render_criterion(evaluate_criterion(report)))
            return 0
        print(f"report {report['identity']['report_id']}: fingerprints and run records match")
        print(report["label"])
        return 0
    except (QuantumRiskError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
