"""Shared configuration: numerical tolerances and canonical hashing.

``config_hash`` gives every configuration a stable identity, which the
specification requires ("immutable configuration and a reproducible result
manifest", §6) and which comparisons use to refuse mismatched scenarios (§5.4).
"""

import dataclasses
import hashlib
import json
import math
from collections.abc import Mapping
from decimal import Decimal
from enum import Enum
from typing import Any

import numpy as np

from quantumrisk.core.validation import require_finite_float


@dataclasses.dataclass(frozen=True, slots=True)
class NumericalTolerances:
    """Internal numerical-consistency tolerances.

    These are engine sanity checks (for example "probabilities sum to 1"). They
    are NOT benchmark acceptance tolerances: those come only from official ADB
    material (MI-31; review warning W3).

    ``normalisation`` default 1e-12 is a proposed value: about 4500 times
    float64 machine epsilon, enough for summing thousands of probabilities with
    a compensated sum. Callers may pass a different value per object.
    """

    normalisation: float = 1e-12

    def __post_init__(self) -> None:
        value = require_finite_float("normalisation tolerance", self.normalisation, minimum=0.0, maximum=1e-3)
        object.__setattr__(self, "normalisation", value)


DEFAULT_TOLERANCES = NumericalTolerances()


def _canonical(value: Any) -> Any:
    """Convert supported values into JSON-compatible data with a deterministic form."""
    # Enum first: str-based enums (e.g. Phase) must not collapse into plain strings.
    if isinstance(value, Enum):
        return {"__enum__": type(value).__name__, "value": _canonical(value.value)}
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("configuration values must be finite numbers")
        return {"__float__": repr(number)}  # tagged so 1.0 and 1 hash differently
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("configuration values must be finite numbers")
        return {"__decimal__": format(value.normalize(), "f")}
    if isinstance(value, np.ndarray):
        return {"__ndarray__": str(value.dtype), "shape": list(value.shape), "data": _canonical(value.tolist())}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {f.name: _canonical(getattr(value, f.name)) for f in dataclasses.fields(value)}
        return {"__type__": type(value).__name__, **fields}
    if isinstance(value, Mapping):
        if not all(isinstance(k, str) for k in value):
            raise TypeError("configuration mappings must have string keys")
        return {k: _canonical(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_canonical(v) for v in value]
    raise TypeError(f"unsupported configuration value of type {type(value).__name__}")


def canonical_json(value: Any) -> str:
    """Deterministic JSON text: sorted keys, no whitespace, shortest round-trip floats."""
    return json.dumps(_canonical(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def config_hash(value: Any) -> str:
    """SHA-256 hex digest of ``canonical_json(value)``."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()
