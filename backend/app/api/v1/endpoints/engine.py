from fastapi import APIRouter

from app.schemas.engine import EvaluateRequest, EvaluateResponse, ExampleResponse
from app.services import engine_service

router = APIRouter(prefix="/engine")


@router.post(
    "/evaluate",
    response_model=EvaluateResponse,
    summary="The five risk targets for a synthetic joint loss distribution supplied by the caller",
)
def evaluate(request: EvaluateRequest) -> EvaluateResponse:
    return engine_service.evaluate(request)


@router.get(
    "/example",
    response_model=ExampleResponse,
    summary="A worked example: a made-up request and the engine's response",
)
def get_example() -> ExampleResponse:
    return engine_service.example()
