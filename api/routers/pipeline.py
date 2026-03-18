"""
Pipeline router: start/stop components and view logs.
"""

from fastapi import APIRouter, Request

from api.schemas import ActionResult, LogResponse, ProcessStatus

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


def _pm(request: Request):
    return request.app.state.pm


@router.get("/status", response_model=list[ProcessStatus])
async def pipeline_status(request: Request):
    return _pm(request).status_all()


@router.post("/{component}/start", response_model=ActionResult)
async def start_component(component: str, request: Request):
    return _pm(request).start(component)


@router.post("/{component}/stop", response_model=ActionResult)
async def stop_component(component: str, request: Request):
    return _pm(request).stop(component)


@router.get("/{component}/logs", response_model=LogResponse)
async def component_logs(component: str, request: Request, lines: int = 100):
    return {"lines": _pm(request).tail_logs(component, lines)}
