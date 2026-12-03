from fastapi import APIRouter

from app.api.deps import SettingsDep
from app.schemas.demo import DemoModelOut, ReferenceOut, RunRequest, RunRowOut, RunSummaryOut
from app.services import demo_service

router = APIRouter(prefix="/demo")


@router.get("/model", response_model=DemoModelOut, summary="The made-up demonstration model and the methods on offer")
def get_model(settings: SettingsDep) -> DemoModelOut:
    return demo_service.model_description(public=settings.environment == "production")


@router.get("/reference", response_model=ReferenceOut, summary="The exact answers for the demonstration model")
def get_reference(settings: SettingsDep) -> ReferenceOut:
    return demo_service.reference(settings.demo_runs_dir)


@router.post("/runs", response_model=RunSummaryOut, summary="Run a method on the demonstration model and record it")
def post_run(request: RunRequest, settings: SettingsDep) -> RunSummaryOut:
    return demo_service.start_run(request, settings.demo_runs_dir, public=settings.environment == "production")


@router.get("/runs", response_model=list[RunRowOut], summary="Recorded demonstration runs, newest first")
def get_runs(settings: SettingsDep) -> list[RunRowOut]:
    return demo_service.runs(settings.demo_runs_dir)


@router.get("/runs/{run_id}", response_model=RunSummaryOut, summary="One recorded run against the exact answers")
def get_run(run_id: str, settings: SettingsDep) -> RunSummaryOut:
    return demo_service.get_run(run_id, settings.demo_runs_dir)
