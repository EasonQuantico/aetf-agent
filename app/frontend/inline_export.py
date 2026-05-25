"""内联导出工具

在各功能模块的结果页面内嵌入导出按钮和历史保存功能，
无需集中导出页面。
"""

import streamlit as st
from datetime import datetime
from pathlib import Path
from loguru import logger

from core.export.report_generator import HTMLReportGenerator
from core.export.history_manager import HistoryManager

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)


def render_inline_export_buttons(
    module: str,
    data: dict,
    html_generator: "HTMLReportGenerator" = None,
    html_content: str = "",
    label: str = "",
    key_prefix: str = "",
):
    """在结果页面下方渲染内联导出和历史保存按钮

    Args:
        module: 模块名 ("hot_stocks" / "score_table" / "backtest")
        data: 要保存的原始数据字典
        html_generator: HTMLReportGenerator 实例（如果有）
        html_content: 直接提供的 HTML 内容（如果有，优先使用）
        label: 历史记录标签（如 ETF 代码）
        key_prefix: Streamlit widget key 前缀
    """
    st.markdown("---")
    st.subheader("💾 数据导出与保存")

    col1, col2, col3 = st.columns([2, 2, 1])

    with col1:
        # 导出 HTML 报告
        export_key = f"{key_prefix}_export_html" if key_prefix else "export_html"
        if st.button("📄 导出 HTML 报告", type="primary", use_container_width=True, key=export_key):
            try:
                # 生成 HTML
                if html_content:
                    html_str = html_content
                elif html_generator:
                    html_str = html_generator.render(
                        export_date=datetime.now().strftime("%Y-%m-%d %H:%M")
                    )
                else:
                    st.warning("无可导出的 HTML 内容")
                    return

                # 保存文件
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{module}-{timestamp}.html"
                filepath = Path(_PROJECT_ROOT) / "exports" / filename
                filepath.parent.mkdir(parents=True, exist_ok=True)
                filepath.write_text(html_str, encoding="utf-8")

                st.success(f"报告已导出：{filename}")

                # 下载按钮
                dl_key = f"{key_prefix}_dl_html" if key_prefix else "dl_html"
                st.download_button(
                    label="⬇️ 下载 HTML 文件",
                    data=html_str,
                    file_name=filename,
                    mime="text/html",
                    use_container_width=True,
                    key=dl_key,
                )
            except Exception as e:
                st.error(f"导出失败：{e}")
                logger.error(f"导出 HTML 失败: {e}")

    with col2:
        # 保存历史记录
        history_key = f"{key_prefix}_save_history" if key_prefix else "save_history"
        if st.button("🕐 保存到历史记录", use_container_width=True, key=history_key):
            try:
                mgr = HistoryManager(module)
                filename = mgr.save(data, label=label)
                st.success(f"已保存到历史记录：{filename}")
            except Exception as e:
                st.error(f"保存失败：{e}")
                logger.error(f"保存历史记录失败: {e}")

    with col3:
        # 查看历史
        view_key = f"{key_prefix}_view_history" if key_prefix else "view_history"
        if st.button("📋 查看历史", use_container_width=True, key=view_key):
            st.session_state["show_history_module"] = module
            st.session_state["nav_radio"] = "🕐 历史记录"
            st.rerun()


def render_history_panel(module: str = None):
    """渲染历史记录浏览面板

    Args:
        module: 指定模块名，None 则显示所有模块
    """
    from core.export.history_manager import list_all_records, MODULES

    st.header("🕐 历史记录")
    st.caption("浏览和加载历史分析结果，支持重新展示")

    if module:
        # 显示单个模块的历史
        mgr = HistoryManager(module)
        records = mgr.list_records()
        if not records:
            st.info(f"暂无{MODULES.get(module, module)}的历史记录")
            return
        _render_module_records(module, records)
    else:
        # 显示所有模块的历史
        all_records = list_all_records()
        if not all_records:
            st.info("暂无任何历史记录，请先执行分析或回测")
            return

        # 模块选择
        module_names = list(all_records.keys())
        selected = st.selectbox("选择模块", module_names, key="history_module_select")

        # 找到对应的 module key
        for key, name in MODULES.items():
            if name == selected:
                _render_module_records(key, all_records[selected])
                break


def _render_module_records(module: str, records: list[dict]):
    """渲染某个模块的历史记录列表"""
    from core.export.history_manager import HistoryManager

    mgr = HistoryManager(module)

    for i, rec in enumerate(records):
        saved_at = rec.get("saved_at", "")
        label = rec.get("label", "")
        filename = rec.get("filename", "")

        # 格式化时间显示
        try:
            dt = datetime.fromisoformat(saved_at)
            time_str = dt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            time_str = saved_at

        label_suffix = f" [{label}]" if label else ""

        col1, col2, col3 = st.columns([5, 2, 1])
        with col1:
            st.text(f"🕐 {time_str}{label_suffix}")
        with col2:
            load_key = f"hist_load_{module}_{i}"
            if st.button("📂 加载", key=load_key, use_container_width=True):
                record = mgr.load(filename)
                if record:
                    data = record.get("data", {})
                    _load_history_to_session(module, data)
                    st.success(f"已加载历史记录：{time_str}{label_suffix}")
                    st.rerun()
                else:
                    st.error("加载失败")
        with col3:
            del_key = f"hist_del_{module}_{i}"
            if st.button("🗑️", key=del_key):
                mgr.delete(filename)
                st.rerun()

        st.markdown("---")


def _load_history_to_session(module: str, data: dict):
    """将历史数据加载到 session_state"""
    def _deserialize_data(obj):
        """反序列化 JSON 数据"""
        if isinstance(obj, dict):
            if obj.get("__type__") == "DataFrame":
                import pandas as pd
                return pd.DataFrame(obj.get("records", []), columns=obj.get("columns"))
            elif obj.get("__type__") == "Series":
                import pandas as pd
                return pd.Series(obj.get("values", []), name=obj.get("name"))
            else:
                return {k: _deserialize_data(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [_deserialize_data(v) for v in obj]
        return obj

    deserialized = _deserialize_data(data)

    if module == "hot_stocks":
        st.session_state["hot_results"] = deserialized
        # 兼容新版 hs_result 格式
        if isinstance(deserialized, dict) and "stocks" in deserialized:
            st.session_state["hs_result"] = {"results": deserialized["stocks"]}
    elif module == "backtest":
        st.session_state["backtest_result"] = deserialized
    elif module == "score_table":
        # 评分数据需要特殊处理，存储为 scan_results
        if isinstance(deserialized, dict) and "etf_states" in deserialized:
            st.session_state["scan_results"] = deserialized["etf_states"]
