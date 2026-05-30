"""History API endpoints."""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from loguru import logger

router = APIRouter(prefix="/history", tags=["历史记录"])


@router.get("/{module}")
async def list_history(
    module: str,
    limit: int = Query(50, ge=1, le=200),
):
    """List history records for a module."""
    try:
        from core.export.history_manager import HistoryManager
        hm = HistoryManager(module)
        records = hm.list_records(limit=limit)
        return {"module": module, "records": records}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/{module}/{filename}")
async def get_history_record(module: str, filename: str):
    """Get a single history record."""
    try:
        from core.export.history_manager import HistoryManager
        hm = HistoryManager(module)
        record = hm.load(filename)
        if record is None:
            raise HTTPException(404, "Record not found")
        return record
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/save")
async def save_history(
    module: str = Query(...),
    label: str = Query(""),
    data: dict = None,
):
    """Save a history record."""
    try:
        from core.export.history_manager import HistoryManager
        hm = HistoryManager(module)
        filename = hm.save(data or {}, label=label)
        return {"filename": filename, "module": module}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, str(e))


@router.delete("/{module}/{filename}")
async def delete_history_record(module: str, filename: str):
    """Delete a history record."""
    try:
        from core.export.history_manager import HistoryManager
        hm = HistoryManager(module)
        success = hm.delete(filename)
        if not success:
            raise HTTPException(404, "Record not found")
        return {"deleted": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
