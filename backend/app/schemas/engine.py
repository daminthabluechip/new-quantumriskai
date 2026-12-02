"""Request and response shapes for the risk engine. No calculation is done here."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

MAX_CELLS = 10_000
MAX_AMOUNT = 2**52  # the engine's limit for money counts


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UnitIn(Strict):
    currency: str = Field(min_length=3, max_length=8, description="Currency code. XTS is reserved for testing.")
    value: str = Field(max_length=32, description="Size of one count, as a decimal string, for example '1'.")


class BondIn(Strict):
    name: str = Field(min_length=1, max_length=64)
    principal: StrictInt = Field(gt=0, le=MAX_AMOUNT, description="Whole counts of the unit.")


class CellIn(Strict):
    first_loss: StrictInt = Field(ge=0, le=MAX_AMOUNT, description="Loss of the first bond, in counts.")
    second_loss: StrictInt = Field(ge=0, le=MAX_AMOUNT, description="Loss of the second bond, in counts.")
    probability: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)


class EvaluateRequest(Strict):
    unit: UnitIn
    term_years: float = Field(gt=0, le=100, allow_inf_nan=False)
    bonds: list[BondIn] = Field(min_length=2, max_length=2)
    threshold: StrictInt | None = Field(
        default=None, ge=0, le=MAX_AMOUNT, description="T for R3 and R4, in counts. Null if not supplied."
    )
    cells: list[CellIn] = Field(min_length=1, max_length=MAX_CELLS)
    omitted_mass: float = Field(
        default=0.0, ge=0.0, le=1.0, allow_inf_nan=False,
        description="Probability the caller declares as not listed in the cells.",
    )
    source: str = Field(min_length=1, max_length=200, description="Where the distribution comes from.")
    synthetic: Literal[True] = Field(
        description="Must be true. Restricted or real data is not accepted until a data-use rule exists."
    )


class TargetResultOut(BaseModel):
    key: str
    code: str
    name: str
    definition: str
    quantity: Literal["probability", "money_counts"]
    status: Literal["evaluated", "bounded", "not_computed"]
    value: float | None = Field(description="Set only when the result is final (status 'evaluated').")
    lower: float | None
    upper: float | None
    unit: str | None = Field(description="Set for expected amounts, which are in counts of this unit.")
    omitted_mass_used: float | None
    reason: str | None
    notes: list[str]


class EvaluateResponse(BaseModel):
    model_version: str = Field(description="Version of the calculation engine.")
    source: str
    synthetic: bool
    term_years: float
    unit: str
    threshold: int | None
    input_hash: str
    seal: str
    results: list[TargetResultOut]
    assumptions: list[str]
    bounds_note: str
    use: str


class ExampleResponse(BaseModel):
    description: str
    request: EvaluateRequest
    response: EvaluateResponse
