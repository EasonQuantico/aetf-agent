"""APScheduler 定时调度集成

在每个 A 股交易日早上 8:00 触发盘前全量预加载。
"""

import threading
from datetime import datetime

from loguru import logger


class PrefetchScheduler:
    """APScheduler 调度器封装

    随 FastAPI 进程启动，每个工作日 08:00 触发预加载。
    """

    def __init__(self, fetcher, validator=None):
        """
        Args:
            fetcher: PrefetchFetcher 实例
            validator: PrefetchValidator 实例（可选，fetcher 内部已包含验证）
        """
        self.fetcher = fetcher
        self.validator = validator
        self._scheduler = None
        self._started = False

    def start(self) -> None:
        """启动调度器"""
        if self._started:
            logger.warning("PrefetchScheduler 已在运行")
            return

        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.cron import CronTrigger
        except ImportError:
            logger.warning("apscheduler 未安装，定时预加载不可用。请执行: pip install apscheduler")
            return

        self._scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
        self._scheduler.add_job(
            self._run_prefetch,
            trigger=CronTrigger(hour=8, minute=0, day_of_week="mon-fri"),
            id="prefetch_daily",
            name="盘前全量预加载",
            misfire_grace_time=3600,
            coalesce=True,
        )
        self._scheduler.start()
        self._started = True
        logger.info("PrefetchScheduler 已启动，每个工作日 08:00 触发预加载")

    def stop(self) -> None:
        """停止调度器"""
        if self._scheduler and self._started:
            self._scheduler.shutdown(wait=False)
            self._started = False
            logger.info("PrefetchScheduler 已停止")

    def run_now(self) -> dict:
        """手动触发一次预加载（用于测试或补执行）"""
        logger.info("手动触发盘前预加载")
        return self._run_prefetch()

    def _run_prefetch(self) -> dict:
        """执行预加载 + 验证"""
        logger.info(f"PrefetchScheduler: 开始预加载 ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})")
        try:
            result = self.fetcher.fetch_all()
            status = result.get("status", "unknown")
            if status == "success":
                logger.info("PrefetchScheduler: 预加载完成，验证通过")
            elif status == "skipped":
                logger.info(f"PrefetchScheduler: 预加载跳过 - {result.get('reason')}")
            else:
                logger.warning(f"PrefetchScheduler: 预加载完成但有失败项: {result.get('validation', {}).get('failed_checks')}")
            return result
        except Exception as e:
            logger.error(f"PrefetchScheduler: 预加载异常: {e}")
            return {"status": "error", "error": str(e)}

    @property
    def is_running(self) -> bool:
        return self._started
