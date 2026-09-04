"""History API endpoints."""

from fastapi import APIRouter, HTTPException, Query, Body
from typing import Optional
from pathlib import PurePosixPath
from loguru import logger

router = APIRouter(prefix="/history", tags=["历史记录"])


def _validate_filename(filename: str) -> str:
    """验证文件名，防止路径遍历攻击"""
    # 拒绝包含路径分隔符或 .. 的文件名
    parts = PurePosixPath(filename).parts
    if len(parts) != 1 or ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(400, "无效的文件名")
    if not filename.endswith(".json"):
        raise HTTPException(400, "仅支持 .json 文件")
    return filename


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
    filename = _validate_filename(filename)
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
    data: dict = Body(...),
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
    filename = _validate_filename(filename)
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
