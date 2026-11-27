"""Engine exception hierarchy. All engine errors derive from QuantumRiskError."""


class QuantumRiskError(Exception):
    """Base class for every error raised by the engine."""


class EngineValidationError(QuantumRiskError, ValueError):
    """An input failed validation. ``field`` names the offending input."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field
        self.message = message


class UnitMismatchError(QuantumRiskError, ValueError):
    """Two monetary amounts with different units were combined or compared."""


class BudgetExceededError(QuantumRiskError):
    """A probability-model evaluation would exceed the configured limit."""


class CounterPhaseError(QuantumRiskError):
    """The probability model was evaluated outside an explicit counting phase."""


class SeedReuseError(QuantumRiskError):
    """A random stream key was requested twice from the same SeedManager."""
