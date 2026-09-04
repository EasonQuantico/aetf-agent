"""
悟道 A 股 MCP 客户端

提供与悟道 A 股 MCP 服务器的集成，支持：
- 实时行情数据
- 涨停/炸板分析
- 资金流向
- 板块轮动
- 集合竞价分析
- AI 简报
"""

from .client import WudaoMCPClient, get_wudao_client

__all__ = ["WudaoMCPClient", "get_wudao_client"]
