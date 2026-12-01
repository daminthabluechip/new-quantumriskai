"""Entry point of the fresh process that performs one run.

Reads the specification (JSON) from standard input and writes the outcome (JSON)
as the last line of standard output.
"""

import json
import sys

from quantumrisk.tracking.environment import thread_settings
from quantumrisk.tracking.memory import peak_memory_bytes


def main() -> None:
    specification = json.loads(sys.stdin.read())
    from quantumrisk.tracking.execute import execute
    from quantumrisk.tracking.spec import parse_spec

    spec = parse_spec(specification)
    before = peak_memory_bytes()
    output = execute(spec)
    output["memory"] = {"peak_bytes": peak_memory_bytes(), "peak_bytes_before_calculation": before}
    output["thread_settings"] = thread_settings()
    sys.stdout.write("\n" + json.dumps(output, allow_nan=False) + "\n")
