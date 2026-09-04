"""AETF-Agent FastAPI 启动入口

AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from app.api.scan import router as scan_router
from app.api.analysis import router as analysis_router
from app.api.backtest import router as backtest_router
from app.api.report import router as report_router
from app.api.pool import router as pool_router
from app.api.scoring import router as scoring_router
from app.api.history import router as history_router
from app.api.health import router as health_router
from app.api.wudao import router as wudao_router
from app.api.llm import router as llm_router

# 创建 FastAPI 应用
app = FastAPI(
    title="AETF-Agent API",
    description="""
    AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台 API

    ## 功能模块
    - **ETF筛选**: 按8大行业门类×36赛道筛选ETF
    - **Agent分析**: 多Agent并行分析（规则型/混合型/LLM型）
    - **策略回测**: 基于信号的策略回测与绩效评估
    - **报告生成**: 综合分析报告生成

    ## 免责声明
    本平台仅提供数据获取工具与分析辅助研究框架，不构成任何投资建议。
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(scan_router, prefix="/api/v1")
app.include_router(analysis_router, prefix="/api/v1")
app.include_router(backtest_router, prefix="/api/v1")
app.include_router(report_router, prefix="/api/v1")
app.include_router(pool_router, prefix="/api/v1")
app.include_router(scoring_router, prefix="/api/v1")
app.include_router(history_router, prefix="/api/v1")
app.include_router(health_router, prefix="/api/v1")
app.include_router(wudao_router, prefix="/api/v1")
app.include_router(llm_router, prefix="/api/v1")


# 统一错误处理
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器"""
    logger.error(f"未处理的异常: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message": str(exc),
            "detail": "服务器内部错误，请稍后重试",
        },
    )





@app.exception_handler(422)
async def validation_error_handler(request: Request, exc):
    """参数验证错误处理"""
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "message": "请求参数验证失败",
            "detail": str(exc),
        },
    )


@app.get("/", tags=["健康检查"])
async def root():
    """API 根路径 - 健康检查"""
    return {
        "name": "AETF-Agent API",
        "version": "1.0.0",
        "status": "running",
        "description": "AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台",
    }


@app.get("/health", tags=["健康检查"])
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


@app.on_event("startup")
async def startup_event():
    """启动事件"""
    logger.info("AETF-Agent API 启动中...")

    # 初始化预加载存储（从磁盘恢复已有数据）
    try:
        from core.data.prefetch import get_prefetch_manager
        mgr = get_prefetch_manager()
        mgr["store"].load_from_disk()
        logger.info(f"预加载存储已初始化，已有 {len(mgr['store'].get_all_keys())} 个数据集")

        # 启动定时调度器（每个工作日 08:00 触发预加载）
        mgr["scheduler"].start()
    except Exception as e:
        logger.warning(f"预加载系统初始化失败（不影响现有功能）: {e}")

    logger.info("AETF-Agent API 启动完成")


@app.post("/api/v1/prefetch/run", tags=["数据预加载"])
async def run_prefetch():
    """手动触发一次盘前预加载"""
    try:
        from core.data.prefetch import get_prefetch_manager
        mgr = get_prefetch_manager()
        result = mgr["fetcher"].fetch_all()
        return result
    except Exception as e:
        logger.error(f"手动预加载失败: {e}")
        return {"status": "error", "error": str(e)}


@app.get("/api/v1/prefetch/status", tags=["数据预加载"])
async def prefetch_status():
    """查看预加载状态"""
    try:
        from core.data.prefetch import get_prefetch_manager
        mgr = get_prefetch_manager()
        store = mgr["store"]
        return {
            "fetch_date": store.get_fetch_date(),
            "status": store.get_status(),
            "data_keys": store.get_all_keys(),
            "scheduler_running": mgr["scheduler"].is_running,
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.on_event("shutdown")
async def shutdown_event():
    """关闭事件"""
    logger.info("AETF-Agent API 关闭中...")
    try:
        from core.data.prefetch import get_prefetch_manager
        mgr = get_prefetch_manager()
        mgr["scheduler"].stop()
    except Exception:
        pass
    logger.info("AETF-Agent API 已关闭")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )
