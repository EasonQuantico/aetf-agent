"""盘前全量预加载模块

提供交易日盘前批量数据拉取、持久化缓存、完整性验证和定时调度。

用法:
    from core.data.prefetch import get_prefetch_manager

    # 获取管理器（包含 store / fetcher / validator / scheduler）
    mgr = get_prefetch_manager()

    # 手动触发一次预加载
    result = mgr["fetcher"].fetch_all()

    # 启动定时调度
    mgr["scheduler"].start()
"""

from typing import Optional

from loguru import logger

from core.data.prefetch.store import PrefetchStore, get_prefetch_store
from core.data.prefetch.fetcher import PrefetchFetcher
from core.data.prefetch.validator import PrefetchValidator
from core.data.prefetch.scheduler import PrefetchScheduler

_manager: Optional[dict] = None


def get_prefetch_manager() -> dict:
    """获取全局预加载管理器（单例）

    返回:
        {
            "store": PrefetchStore,
            "fetcher": PrefetchFetcher,
            "validator": PrefetchValidator,
            "scheduler": PrefetchScheduler,
        }
    """
    global _manager
    if _manager is None:
        store = get_prefetch_store()
        fetcher = PrefetchFetcher(store)
        validator = PrefetchValidator(store)
        scheduler = PrefetchScheduler(fetcher, validator)
        _manager = {
            "store": store,
            "fetcher": fetcher,
            "validator": validator,
            "scheduler": scheduler,
        }
        logger.info("PrefetchManager 已初始化")
    return _manager
