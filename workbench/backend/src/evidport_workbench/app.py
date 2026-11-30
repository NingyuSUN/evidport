import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from .audit import evaluate, health
from .cases import demo_cases
from .mcp_config import configurations
from .models import AuditCard, AuditRequest, Case, CaseInfo, Health, MCPConfig

_CHECKOUT = Path(__file__).resolve().parents[3]
ROOT = Path(
    os.getenv("EVIDPORT_WORKBENCH_ROOT", _CHECKOUT if (_CHECKOUT / "frontend").is_dir() else Path.cwd())
)


def create_app(dist: Path = ROOT / "frontend/dist") -> FastAPI:
    app = FastAPI(
        title="EvidPort Workbench",
        version="0.1.0",
        description="Source-bound biomedical evidence audits on supplied page snapshots.",
    )
    catalog = {case.id: case for case in demo_cases()}

    @app.get("/api/health")
    def get_health() -> Health:
        return health()

    @app.get("/api/cases", response_model=list[CaseInfo])
    def list_cases() -> list[Case]:
        return list(catalog.values())

    @app.get("/api/cases/{case_id}")
    def get_case(case_id: str) -> Case:
        if case_id not in catalog:
            raise HTTPException(404, "Unknown demo case")
        return catalog[case_id]

    @app.post("/api/audit/evaluate")
    def audit(request: AuditRequest) -> AuditCard:
        try:
            return evaluate(request)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/mcp/config")
    def get_config() -> MCPConfig:
        return configurations(ROOT)

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="workbench")
    return app


app = create_app()
