from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from app.core.auth import current_user_id
from app.schemas.report import ReportView
from app.services.report_pdf import render_report_pdf
from app.services.reports import get_report

router = APIRouter(prefix="/interviews", tags=["reports"])


@router.get("/{session_id}/report", response_model=ReportView)
def report(session_id: UUID, user_id: UUID = Depends(current_user_id)) -> ReportView:
    return get_report(session_id, user_id)


@router.post("/{session_id}/report/retry", response_model=ReportView)
def retry_report(session_id: UUID, user_id: UUID = Depends(current_user_id)) -> ReportView:
    return get_report(session_id, user_id, retry=True)


@router.get("/{session_id}/report.pdf")
def report_pdf(session_id: UUID, user_id: UUID = Depends(current_user_id)) -> Response:
    result = get_report(session_id, user_id)
    if result.status != "ready":
        raise HTTPException(status_code=409, detail="Report is not ready")
    return Response(render_report_pdf(result), media_type="application/pdf",
                    headers={"Cache-Control": "no-store", "Content-Disposition": 'attachment; filename="roundzero-report.pdf"'})
