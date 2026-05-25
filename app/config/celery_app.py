"""Celery 异步任务配置"""

from celery import Celery
from app.config.settings import celery_config

celery_app = Celery(
    "aetf_agent",
    broker=celery_config.broker_url,
    backend=celery_config.result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,         # 5分钟超时
    task_soft_time_limit=240,    # 4分钟软超时
    worker_max_tasks_per_child=50,
    worker_prefetch_multiplier=1,
)

# 自动发现任务
celery_app.autodiscover_tasks(["core.workflows"])


@celery_app.task(name="aetf.run_analysis")
def run_analysis_task(code: str) -> dict:
    """异步运行 ETF 分析任务"""
    import asyncio
    from core.data.astock.provider import get_data_provider
    from core.data.preprocess.transformer import get_preprocessor
    from core.workflows.graph import get_workflow

    async def _run():
        provider = get_data_provider()
        preprocessor = get_preprocessor()
        workflow = get_workflow()

        spot_df = provider.get_etf_spot()
        row = spot_df[spot_df["code"] == code]
        if row.empty:
            return {"error": f"ETF {code} 不存在"}

        row_data = row.iloc[0]
        name = str(row_data.get("name", ""))

        state = preprocessor.build_etf_state_from_spot(code, name, row_data)
        state = preprocessor.enrich_etf_state(state)
        state = await workflow.run(state)

        return state.model_dump()

    return asyncio.run(_run())
