import asyncio

from fastapi import APIRouter

from ..evaluation import LATEST, Report
from .ingestions import ProtectedRoute
from .sessions import Problem

router = APIRouter(route_class=ProtectedRoute)


@router.get("/api/v1/admin/evaluations/latest")
async def latest() -> Report:
    try:
        return Report.model_validate_json(await asyncio.to_thread(LATEST.read_bytes))
    except FileNotFoundError as exc:
        raise Problem(404, "NOT_EVALUATED") from exc
    except (ValueError, OSError) as exc:
        raise Problem(503, "REPORT_UNAVAILABLE") from exc
