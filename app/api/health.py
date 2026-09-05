"""数据健康监控 API

增强版：包含数据源状态、数据新鲜度、缓存状态等
"""

from fastapi import APIRouter, HTTPException
from loguru import logger
from datetime import datetime
from pathlib import Path

router = APIRouter(tags=["数据健康监控"])

# 数据缓存目录
_DAILY_CACHE_DIR = Path("database/daily_cache")
_PREFETCH_DIR = Path("database/prefetch")


def _check_data_freshness() -> dict:
    """检查数据新鲜度
    
    Returns:
        各类数据的最后更新时间和新鲜度状态
    """
    freshness = {
        "etf_pool": {"last_update": None, "is_fresh": False, "age_hours": None},
        "stock_pool": {"last_update": None, "is_fresh": False, "age_hours": None},
        "prefetch": {"last_update": None, "is_fresh": False, "age_hours": None},
    }
    
    now = datetime.now()
    
    # 检查 ETF 数据池
    try:
        etf_files = sorted(_DAILY_CACHE_DIR.glob("etf_pool_*.parquet"), reverse=True)
        if etf_files:
            mtime = datetime.fromtimestamp(etf_files[0].stat().st_mtime)
            age_hours = (now - mtime).total_seconds() / 3600
            freshness["etf_pool"] = {
                "last_update": mtime.isoformat(),
                "is_fresh": age_hours < 24,  # 24小时内算新鲜
                "age_hours": round(age_hours, 1),
                "file": etf_files[0].name,
            }
    except Exception as e:
        logger.warning(f"检查ETF数据新鲜度失败: {e}")
    
    # 检查 Stock 数据池
    try:
        stock_files = sorted(_DAILY_CACHE_DIR.glob("stock_pool_*.parquet"), reverse=True)
        if stock_files:
            mtime = datetime.fromtimestamp(stock_files[0].stat().st_mtime)
            age_hours = (now - mtime).total_seconds() / 3600
            freshness["stock_pool"] = {
                "last_update": mtime.isoformat(),
                "is_fresh": age_hours < 24,
                "age_hours": round(age_hours, 1),
                "file": stock_files[0].name,
            }
    except Exception as e:
        logger.warning(f"检查Stock数据新鲜度失败: {e}")
    
    # 检查预加载数据
    try:
        metadata_file = _PREFETCH_DIR / "metadata.json"
        if metadata_file.exists():
            mtime = datetime.fromtimestamp(metadata_file.stat().st_mtime)
            age_hours = (now - mtime).total_seconds() / 3600
            freshness["prefetch"] = {
                "last_update": mtime.isoformat(),
                "is_fresh": age_hours < 24,
                "age_hours": round(age_hours, 1),
            }
    except Exception as e:
        logger.warning(f"检查预加载数据新鲜度失败: {e}")
    
    return freshness


def _get_cache_stats() -> dict:
    """获取缓存统计信息"""
    stats = {
        "daily_cache": {"file_count": 0, "total_size_mb": 0},
        "prefetch": {"file_count": 0, "total_size_mb": 0},
        "score_cache": {"file_count": 0, "total_size_mb": 0},
    }
    
    # 每日缓存
    try:
        if _DAILY_CACHE_DIR.exists():
            files = list(_DAILY_CACHE_DIR.glob("*"))
            stats["daily_cache"]["file_count"] = len(files)
            stats["daily_cache"]["total_size_mb"] = round(
                sum(f.stat().st_size for f in files if f.is_file()) / (1024 * 1024), 2
            )
    except Exception:
        pass
    
    # 预加载缓存
    try:
        if _PREFETCH_DIR.exists():
            files = list(_PREFETCH_DIR.glob("*"))
            stats["prefetch"]["file_count"] = len(files)
            stats["prefetch"]["total_size_mb"] = round(
                sum(f.stat().st_size for f in files if f.is_file()) / (1024 * 1024), 2
            )
    except Exception:
        pass
    
    # 评分缓存
    try:
        score_cache_dir = Path("database/score_cache")
        if score_cache_dir.exists():
            files = list(score_cache_dir.glob("*"))
            stats["score_cache"]["file_count"] = len(files)
            stats["score_cache"]["total_size_mb"] = round(
                sum(f.stat().st_size for f in files if f.is_file()) / (1024 * 1024), 2
            )
    except Exception:
        pass
    
    return stats


@router.get("/data-health/probe")
async def probe_data_apis(force: bool = False):
    """主动探测各金融数据 API 可用性(监控看板数据源)

    对每个数据源发一次最小请求(硬超时 6s), 汇总状态/延迟/使用限制,
    并附加 DataHealthMonitor 的被动成功率统计。
    结果缓存 30s; force=true 绕过缓存立即探测。

    Args:
        force: 绕过缓存强制探测
    """
    try:
        from core.data.api_probe import run_all_probes, attach_passive_stats
        payload = run_all_probes(force=force)
        payload = attach_passive_stats(payload)
        return payload
    except Exception as e:
        logger.error(f"API 探测失败: {e}")
        raise HTTPException(status_code=500, detail=f"API 探测失败: {str(e)}")


@router.get("/data-health")
async def get_data_health():
    """获取数据源健康状态报告
    
    返回各数据源的成功率、响应时间、状态等信息
    """
    try:
        from core.data.health_monitor import get_health_monitor
        monitor = get_health_monitor()
        report = monitor.get_data_source_report()
        
        # 添加数据新鲜度信息
        report["freshness"] = _check_data_freshness()
        
        # 添加缓存统计
        report["cache_stats"] = _get_cache_stats()
        
        return report
    except Exception as e:
        logger.error(f"获取数据健康报告失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取数据健康报告失败: {str(e)}")


@router.get("/data-health/overall")
async def get_data_health_overall():
    """获取数据源整体健康统计
    
    返回整体成功率、各状态数据源数量、数据新鲜度等汇总信息
    """
    try:
        from core.data.health_monitor import get_health_monitor
        monitor = get_health_monitor()
        overall = monitor.get_overall_stats()
        
        if overall.get("total_requests", 0) == 0:
            overall = {**overall, "overall_success_rate": 100.0}
        
        # 添加数据新鲜度
        freshness = _check_data_freshness()
        overall["freshness"] = freshness
        
        # 计算整体数据新鲜度
        fresh_count = sum(1 for f in freshness.values() if f.get("is_fresh", False))
        overall["fresh_data_sources"] = fresh_count
        overall["total_data_sources"] = len(freshness)
        
        # 添加缓存统计
        overall["cache_stats"] = _get_cache_stats()
        
        return overall
    except Exception as e:
        logger.error(f"获取数据健康统计失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取数据健康统计失败: {str(e)}")


@router.get("/data-health/freshness")
async def get_data_freshness():
    """获取数据新鲜度检查结果
    
    返回各类数据的最后更新时间和新鲜度状态
    """
    try:
        freshness = _check_data_freshness()
        cache_stats = _get_cache_stats()
        
        # 计算整体状态
        fresh_count = sum(1 for f in freshness.values() if f.get("is_fresh", False))
        total = len(freshness)
        
        return {
            "freshness": freshness,
            "cache_stats": cache_stats,
            "summary": {
                "fresh_count": fresh_count,
                "total_count": total,
                "all_fresh": fresh_count == total,
                "checked_at": datetime.now().isoformat(),
            }
        }
    except Exception as e:
        logger.error(f"获取数据新鲜度失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取数据新鲜度失败: {str(e)}")


@router.get("/data-health/history")
async def get_data_health_history(limit: int = 50):
    """获取数据获取历史记录
    
    Args:
        limit: 返回记录数量，默认50条
    """
    try:
        from core.data.health_monitor import get_health_monitor
        monitor = get_health_monitor()
        history = monitor.get_recent_history(limit=limit)
        return {"history": history, "total": len(history)}
    except Exception as e:
        logger.error(f"获取数据健康历史失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取数据健康历史失败: {str(e)}")


@router.post("/data-health/reset")
async def reset_data_health_stats():
    """重置数据健康统计
    
    清空所有统计记录，重新开始计数
    """
    try:
        from core.data.health_monitor import get_health_monitor
        monitor = get_health_monitor()
        monitor.reset_stats()
        return {"message": "数据健康统计已重置", "status": "success"}
    except Exception as e:
        logger.error(f"重置数据健康统计失败: {e}")
        raise HTTPException(status_code=500, detail=f"重置数据健康统计失败: {str(e)}")
