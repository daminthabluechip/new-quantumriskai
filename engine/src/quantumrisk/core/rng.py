"""Deterministic random-number streams.

All randomness in the engine comes from ``SeedManager``. There is no global
random state.

* One integer root seed per run.
* Each stream is identified by a key, e.g. ``("monte_carlo", 3)``. The stream
  depends only on the root seed and the key, never on the order in which
  streams are requested. This keeps results reproducible when code is reordered.
* A key can be issued only once per manager, so two parts of a run cannot
  accidentally share a stream.
* Streams use NumPy's ``SeedSequence`` with an explicit ``spawn_key`` and the
  PCG64 bit generator. Both are documented by NumPy as stable for a given seed.
"""

import hashlib
from typing import Any

import numpy as np

from quantumrisk.core.errors import EngineValidationError, SeedReuseError
from quantumrisk.core.validation import require_int

BIT_GENERATOR = "PCG64"
MAX_ROOT_SEED = 2**128 - 1

_INT_TAG = 0  # spawn_key tag for integer key parts
_STR_TAG = 1  # spawn_key tag for string key parts (kept apart from integers)

KeyPart = int | str


def _encode_part(part: Any) -> tuple[int, int]:
    if isinstance(part, str):
        if not part:
            raise EngineValidationError("stream key", "string parts must be non-empty")
        digest = hashlib.sha256(part.encode("utf-8")).digest()
        return (_STR_TAG, int.from_bytes(digest[:8], "big"))
    value = require_int("stream key", part, minimum=0, maximum=2**64 - 1)
    return (_INT_TAG, value)


class SeedManager:
    """Issues independent, reproducible ``numpy.random.Generator`` streams from one root seed."""

    def __init__(self, root_seed: int) -> None:
        self._root_seed = require_int("root_seed", root_seed, minimum=0, maximum=MAX_ROOT_SEED)
        self._issued: dict[tuple[int, ...], tuple[KeyPart, ...]] = {}

    @property
    def root_seed(self) -> int:
        return self._root_seed

    def _seed_sequence(self, key: tuple[KeyPart, ...]) -> tuple[np.random.SeedSequence, tuple[int, ...]]:
        if not key:
            raise EngineValidationError("stream key", "at least one key part is required")
        encoded = tuple(v for part in key for v in _encode_part(part))
        return np.random.SeedSequence(entropy=self._root_seed, spawn_key=encoded), encoded

    def generator(self, *key: KeyPart) -> np.random.Generator:
        """A new Generator for ``key``. Raises SeedReuseError if ``key`` was already issued."""
        sequence, encoded = self._seed_sequence(tuple(key))
        if encoded in self._issued:
            raise SeedReuseError(f"stream key {key!r} was already issued by this SeedManager")
        self._issued[encoded] = tuple(key)
        return np.random.Generator(np.random.PCG64(sequence))

    def generators(self, name: str, count: int) -> list[np.random.Generator]:
        """``count`` independent streams keyed ``(name, 0) ... (name, count - 1)``, e.g. for replicates."""
        count = require_int("count", count, minimum=1)
        return [self.generator(name, i) for i in range(count)]

    @property
    def issued_keys(self) -> tuple[tuple[KeyPart, ...], ...]:
        """Keys issued so far, in issue order (for run manifests)."""
        return tuple(self._issued.values())

    def describe(self) -> dict[str, Any]:
        """Everything needed to recreate the streams, for a run manifest."""
        return {
            "root_seed": self._root_seed,
            "bit_generator": BIT_GENERATOR,
            "numpy_version": np.__version__,
            "issued_keys": [list(k) for k in self.issued_keys],
        }
