"""
悟道 A 股 MCP API 路由

提供悟道 MCP 独有功能的 HTTP 接口：
- 涨跌停分析
- 板块轮动
- 集合竞价分析
- 条件选股
- AI 简报
- 市场复盘
"""

from typing import Optional, List, Dict, Any
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from loguru import logger

router = APIRouter(prefix="/wudao", tags=["悟道 MCP"])


def _get_provider():
    """获取混合数据提供者"""
    try:
        from core.data.hybrid_provider import get_hybrid_provider
        return get_hybrid_provider()
    except Exception as e:
        logger.error(f"获取混合数据提供者失败: {e}")
        raise HTTPException(status_code=500, detail=f"数据提供者初始化失败: {e}")


def _check_wudao_enabled(provider):
    """检查悟道 MCP 是否启用"""
    if not provider.is_wudao_enabled:
        raise HTTPException(
            status_code=503,
            detail="悟道 MCP 未启用，请配置 WUDAO_API_KEY 环境变量"
        )


# ==================== 状态检查 ====================

@router.get("/status")
async def get_wudao_status():
    """获取悟道 MCP 连接状态
    
    Returns:
        悟道 MCP 的启用状态和配置信息
    """
    provider = _get_provider()
    
    status = {
        "enabled": provider.is_wudao_enabled,
        "api_key_configured": bool(provider.wudao and provider.wudao.api_key),
        "base_url": provider.wudao.base_url if provider.wudao else None,
    }
    
    # 如果启用，尝试获取工具列表
    if provider.is_wudao_enabled and provider.wudao:
        try:
            tools = provider.wudao.list_tools()
            status["available_tools"] = len(tools)
            status["tools"] = [t.get("name") for t in tools[:20]]  # 只返回前20个
        except Exception as e:
            status["tools_error"] = str(e)
    
    return status


# ==================== 涨跌停分析 ====================

@router.get("/limit-up-ladder")
async def get_limit_up_ladder(
    date: Optional[str] = Query(None, description="日期，格式 YYYY-MM-DD，默认今天"),
):
    """获取涨停梯队
    
    按连板高度分层展示涨停股，呈现当日连板梯队结构和晋级路径。
    
    Args:
        date: 日期（可选）
        
    Returns:
        涨停梯队数据
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.get_limit_up_ladder(date)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取涨停梯队失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/limit-stats")
async def get_limit_stats(
    date: Optional[str] = Query(None, description="日期，格式 YYYY-MM-DD，默认今天"),
):
    """获取涨跌停统计
    
    实时涨跌停统计：封板数、炸板数、封板率、今日vs昨日对比。
    
    Args:
        date: 日期（可选）
        
    Returns:
        涨跌停统计数据
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        data = provider.get_limit_stats(date)
        return {
            "success": True,
            "data": data,
        }
    except Exception as e:
        logger.error(f"获取涨跌停统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/limit-up-filter")
async def get_limit_up_filter(
    start_date: Optional[str] = Query(None, description="开始日期"),
    end_date: Optional[str] = Query(None, description="结束日期"),
    min_boards: int = Query(1, description="最小连板数"),
):
    """筛选涨停事件
    
    按日期/区间筛选涨停记录，支持连板数、涨停原因等过滤。
    
    Args:
        start_date: 开始日期
        end_date: 结束日期
        min_boards: 最小连板数
        
    Returns:
        涨停事件列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.limit_up_filter(start_date, end_date, min_boards)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"筛选涨停事件失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/broken-limit-up")
async def get_broken_limit_up(
    date: Optional[str] = Query(None, description="日期，默认今天"),
):
    """获取炸板股列表
    
    实时获取当日曾触及涨停但未能封住的炸板股列表。
    
    Args:
        date: 日期（可选）
        
    Returns:
        炸板股列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.broken_limit_up(date)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取炸板股失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/limit-down")
async def get_limit_down(
    date: Optional[str] = Query(None, description="日期，默认今天"),
):
    """获取跌停股列表
    
    实时获取当日跌停股池，含跌停原因、封单金额等。
    
    Args:
        date: 日期（可选）
        
    Returns:
        跌停股列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.limit_down(date)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取跌停股失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 板块分析 ====================

@router.get("/sector-analysis")
async def get_sector_analysis():
    """板块轮动四象限分析
    
    基于动量 × 强度的板块轮动四象限分析，发现正在启动和持续强势的板块。
    
    Returns:
        板块轮动分析数据
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.get_sector_analysis()
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"板块轮动分析失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/concept-ranking")
async def get_concept_ranking(
    sort_by: str = Query("limit_up_count", description="排序字段"),
    limit: int = Query(20, description="返回数量"),
):
    """获取概念板块排行
    
    基于涨停数、涨幅、资金流等维度排序，快速锁定热门题材方向。
    
    Args:
        sort_by: 排序字段（limit_up_count, change_pct, fund_flow）
        limit: 返回数量
        
    Returns:
        概念板块排行
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.concept_ranking(sort_by, limit)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取概念板块排行失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/concept-stocks/{concept_name}")
async def get_concept_stocks(concept_name: str):
    """获取概念板块成分股
    
    Args:
        concept_name: 概念板块名称
        
    Returns:
        成分股列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.concept_stocks(concept_name)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
            "concept": concept_name,
        }
    except Exception as e:
        logger.error(f"获取概念成分股失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/hot-sectors")
async def get_hot_sectors(
    limit: int = Query(10, description="返回数量"),
):
    """获取热门板块
    
    实时按涨停集中度排序板块，含板块内涨停股明细和 AI 点评。
    
    Args:
        limit: 返回数量
        
    Returns:
        热门板块列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.hot_sectors(limit)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取热门板块失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 集合竞价分析 ====================

@router.post("/auction-data")
async def get_auction_data(
    codes: List[str],
):
    """获取集合竞价数据
    
    集合竞价阶段逐笔数据，含历史分位和量比，开盘前发现异动信号。
    
    Args:
        codes: 股票代码列表
        
    Returns:
        集合竞价数据
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.get_auction_data(codes)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取集合竞价数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/auction-scan")
async def get_auction_scan(
    min_amount: float = Query(0, description="最小竞价金额（万元）"),
    min_change_pct: float = Query(0, description="最小竞价涨幅（%）"),
):
    """全市场集合竞价扫描
    
    按竞价金额/竞价量/竞价涨幅/量比等指标排序和过滤。
    
    Args:
        min_amount: 最小竞价金额
        min_change_pct: 最小竞价涨幅
        
    Returns:
        竞价扫描结果
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.get_auction_market_scan(min_amount, min_change_pct)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"竞价扫描失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/auction-theme-strength")
async def get_auction_theme_strength():
    """竞价题材强度分析
    
    把全市场竞价按题材聚合，输出每个题材的总竞价额、平均涨幅等。
    
    Returns:
        题材强度分析
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.auction_theme_strength()
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"竞价题材强度分析失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/auction-limitup-feedback")
async def get_auction_limitup_feedback(
    date: Optional[str] = Query(None, description="日期，默认今天"),
):
    """昨日涨停竞价反馈
    
    昨日涨停池 × 今日集合竞价交叉表，判断竞价强弱。
    
    Args:
        date: 日期（可选）
        
    Returns:
        涨停竞价反馈
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.auction_limitup_feedback(date)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取涨停竞价反馈失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/auction-weak-to-strong")
async def get_auction_weak_to_strong(
    date: Optional[str] = Query(None, description="日期，默认今天"),
):
    """弱转强候选
    
    昨炸板池今反包 + 昨涨停且开板的弱转强候选。
    
    Args:
        date: 日期（可选）
        
    Returns:
        弱转强候选列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.auction_weak_to_strong(date)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取弱转强候选失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 选股与筛选 ====================

@router.post("/stock-screener")
async def stock_screener(
    concepts: Optional[List[str]] = None,
    industries: Optional[List[str]] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_market_cap: Optional[float] = None,
    max_market_cap: Optional[float] = None,
    min_change_pct: Optional[float] = None,
    max_change_pct: Optional[float] = None,
    limit: int = Query(50, description="返回数量"),
):
    """条件选股
    
    支持概念/题材、行业、价格、市值、涨跌幅等多维度筛选。
    
    Args:
        concepts: 概念板块过滤
        industries: 行业过滤
        min_price/max_price: 价格范围
        min_market_cap/max_market_cap: 市值范围（亿元）
        min_change_pct/max_change_pct: 涨跌幅范围
        limit: 返回数量
        
    Returns:
        选股结果
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.get_stock_screener(
            concepts=concepts,
            industries=industries,
            min_price=min_price,
            max_price=max_price,
            min_market_cap=min_market_cap,
            max_market_cap=max_market_cap,
            min_change_pct=min_change_pct,
            max_change_pct=max_change_pct,
            limit=limit,
        )
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"条件选股失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/smart-hotlist")
async def get_smart_hotlist(
    limit: int = Query(50, description="返回数量"),
):
    """获取热股排行
    
    聚合多平台热股排行，生成综合股票热榜。
    
    Args:
        limit: 返回数量
        
    Returns:
        热股排行
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.get_smart_hotlist(limit)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取热股排行失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 资讯数据 ====================

@router.get("/research-reports")
async def get_research_reports(
    keyword: Optional[str] = Query(None, description="搜索关键词"),
    stock_code: Optional[str] = Query(None, description="股票代码"),
    limit: int = Query(20, description="返回数量"),
):
    """获取券商研报
    
    券商研报查询：个股评级、目标价、盈利预测。
    
    Args:
        keyword: 搜索关键词
        stock_code: 股票代码
        limit: 返回数量
        
    Returns:
        研报数据
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.get_research_reports(keyword, stock_code, limit)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取研报失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/briefings")
async def get_briefings(
    type: str = Query("morning", description="简报类型：morning, noon, closing, evening"),
):
    """获取 AI 简报
    
    AI 生成的每日市场简报，快速了解当日要点。
    
    Args:
        type: 简报类型
        
    Returns:
        AI 简报内容
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        data = provider.get_briefings(type)
        return {
            "success": True,
            "data": data,
        }
    except Exception as e:
        logger.error(f"获取 AI 简报失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/news-hotlist")
async def get_news_hotlist(
    limit: int = Query(30, description="返回数量"),
):
    """获取热点新闻
    
    聚合全网热点与财经媒体热榜。
    
    Args:
        limit: 返回数量
        
    Returns:
        热点新闻列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.news_hotlist(limit)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取热点新闻失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cls-news")
async def get_cls_news(
    keyword: Optional[str] = Query(None, description="关键词过滤"),
    stock_code: Optional[str] = Query(None, description="股票代码过滤"),
    level: Optional[str] = Query(None, description="消息级别"),
    hours: int = Query(24, description="获取最近N小时的数据"),
):
    """获取财联社快讯
    
    财联社电报快讯原文，支持按关键词、股票、消息级别、时间范围过滤。
    
    Args:
        keyword: 关键词过滤
        stock_code: 股票代码过滤
        level: 消息级别
        hours: 获取最近N小时的数据
        
    Returns:
        财联社快讯列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.cls_news(keyword, stock_code, level, hours)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取财联社快讯失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 工作流 ====================

@router.get("/market-replay")
async def get_market_replay(
    date: Optional[str] = Query(None, description="日期，默认今天"),
):
    """市场复盘工作流
    
    一键生成 A 股市场复盘数据包：交易日判断、市场概况、涨跌停统计、
    涨停梯队、最强风口、概念排行和每日简报。
    
    Args:
        date: 日期（可选）
        
    Returns:
        复盘数据包
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        data = provider.get_market_replay(date)
        return {
            "success": True,
            "data": data,
        }
    except Exception as e:
        logger.error(f"市场复盘失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stock-research/{code}")
async def get_stock_research(code: str):
    """个股研究工作流
    
    一键生成个股研究数据包：股票搜索、K 线、个股资金流、研报、龙虎榜，
    并可附带估值、财务摘要和股东结构。
    
    Args:
        code: 股票代码
        
    Returns:
        研究数据包
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        data = provider.get_stock_research(code)
        return {
            "success": True,
            "data": data,
        }
    except Exception as e:
        logger.error(f"个股研究失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/limitup-review")
async def get_limitup_review(
    date: Optional[str] = Query(None, description="日期，默认今天"),
):
    """涨停复盘工作流
    
    一键生成涨停板复盘数据包：涨跌停统计、涨停梯队、最强风口、
    炸板池、跌停池，可选涨停溢价统计。
    
    Args:
        date: 日期（可选）
        
    Returns:
        涨停复盘数据包
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        data = provider.wudao.limitup_review_workflow(date)
        return {
            "success": True,
            "data": data,
        }
    except Exception as e:
        logger.error(f"涨停复盘失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 基本面数据 ====================

@router.get("/valuation-snapshot")
async def get_valuation_snapshot(
    codes: str = Query(..., description="股票代码，多个用逗号分隔"),
):
    """获取估值快照
    
    获取个股最新估值、市值、换手率、股息率等指标。
    
    Args:
        codes: 股票代码（多个用逗号分隔）
        
    Returns:
        估值数据
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        code_list = [c.strip() for c in codes.split(",")]
        df = provider.wudao.valuation_snapshot(code_list)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取估值快照失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/financial-summary/{code}")
async def get_financial_summary(code: str):
    """获取财务摘要
    
    聚合利润表、资产负债表、现金流量表、财务指标等。
    
    Args:
        code: 股票代码
        
    Returns:
        财务摘要数据
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        data = provider.wudao.financial_summary(code)
        return {
            "success": True,
            "data": data,
        }
    except Exception as e:
        logger.error(f"获取财务摘要失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/shareholder-structure/{code}")
async def get_shareholder_structure(code: str):
    """获取股东结构
    
    聚合十大股东、十大流通股东、股东户数、质押、分红和回购数据。
    
    Args:
        code: 股票代码
        
    Returns:
        股东结构数据
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        data = provider.wudao.shareholder_structure(code)
        return {
            "success": True,
            "data": data,
        }
    except Exception as e:
        logger.error(f"获取股东结构失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 官方信息 ====================

@router.get("/official-announcements")
async def get_official_announcements(
    stock_code: Optional[str] = Query(None, description="股票代码"),
    keyword: Optional[str] = Query(None, description="搜索关键词"),
    days: int = Query(7, description="获取最近N天的数据"),
):
    """获取官方公告
    
    查询上市公司正式公告。
    
    Args:
        stock_code: 股票代码
        keyword: 搜索关键词
        days: 获取最近N天的数据
        
    Returns:
        公告列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.official_announcements(stock_code, keyword, days)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取官方公告失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/official-interactions")
async def get_official_interactions(
    stock_code: Optional[str] = Query(None, description="股票代码"),
    keyword: Optional[str] = Query(None, description="搜索关键词"),
    days: int = Query(7, description="获取最近N天的数据"),
):
    """获取互动问答
    
    查询深交所互动易和上证 e 互动问董秘数据。
    
    Args:
        stock_code: 股票代码
        keyword: 搜索关键词
        days: 获取最近N天的数据
        
    Returns:
        互动问答列表
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.official_interactions(stock_code, keyword, days)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"获取互动问答失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 异动检测 ====================

@router.post("/anomaly-detection")
async def anomaly_detection(
    codes: List[str],
    days: int = Query(3, description="检测天数"),
):
    """异动检测
    
    按交易所规则检测个股价格偏离基准指数的异动。
    
    Args:
        codes: 股票代码列表
        days: 检测天数
        
    Returns:
        异动检测结果
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.anomaly_detection(codes, days)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"异动检测失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 搜索 ====================

@router.get("/search")
async def search_stock(
    keyword: str = Query(..., description="搜索关键词"),
):
    """股票搜索
    
    通过股票名称、代码、拼音或行业关键词模糊搜索。
    
    Args:
        keyword: 搜索关键词
        
    Returns:
        搜索结果
    """
    provider = _get_provider()
    _check_wudao_enabled(provider)
    
    try:
        df = provider.wudao.stock_search(keyword)
        return {
            "success": True,
            "data": df.to_dict(orient="records") if not df.empty else [],
            "count": len(df),
        }
    except Exception as e:
        logger.error(f"股票搜索失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
