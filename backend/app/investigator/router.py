from __future__ import annotations
from fastapi import APIRouter, HTTPException
from .graph import run_investigation

router = APIRouter(prefix="/cases", tags=["investigator"])

@router.post("/{case_id}/investigate")
def investigate_case(case_id: str) -> dict:
    result = run_investigation(case_id=case_id)
    if not result.get("ok"):
        raise HTTPException(status_code=result.get("status", 404), detail=result.get("error", "Case not found"))
    return result
