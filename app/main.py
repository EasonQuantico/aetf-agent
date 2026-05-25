"""AETF-Agent FastAPI 启动入口

AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.scan import router as scan_router
from app.api.analysis import router as analysis_router
from app.api.backtest import router as backtest_router
from app.api.report import router as report_router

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
    # 初始化数据连接等
    logger.info("AETF-Agent API 启动完成")


@app.on_event("shutdown")
async def shutdown_event():
    """关闭事件"""
    logger.info("AETF-Agent API 关闭中...")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )
