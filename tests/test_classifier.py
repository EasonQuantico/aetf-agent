"""测试 ETF 行业分类"""

import pytest
from core.data.etf_pool.classifier import (
    classify_etf, get_all_industries, get_sub_industries,
    INDUSTRIES, INDUSTRY_CATEGORIES, ALL_SUB_INDUSTRIES,
)


class TestClassifier:
    """行业分类测试"""

    def test_industries_count(self):
        """8 大行业门类"""
        assert len(INDUSTRIES) == 8

    def test_sub_industries_count(self):
        """36 个细分赛道"""
        assert len(ALL_SUB_INDUSTRIES) >= 30

    def test_classify_semiconductor(self):
        """测试半导体 ETF 分类"""
        industry, sub = classify_etf("半导体ETF")
        assert industry == "电子科技"
        assert sub == "芯片/半导体"

    def test_classify_ai(self):
        """测试人工智能 ETF 分类"""
        industry, sub = classify_etf("人工智能ETF")
        assert industry == "电子科技"
        assert sub == "人工智能"

    def test_classify_bank(self):
        """测试银行 ETF 分类"""
        industry, sub = classify_etf("银行ETF")
        assert industry == "金融板块"
        assert sub == "银行"

    def test_classify_medical(self):
        """测试医药 ETF 分类"""
        industry, sub = classify_etf("创新药ETF")
        assert industry == "医药医疗"
        assert sub == "化学制药"

    def test_classify_unknown(self):
        """测试未知 ETF"""
        industry, sub = classify_etf("XYZ随机ETF")
        assert industry == "未分类"

    def test_get_sub_industries(self):
        """测试获取细分赛道"""
        tech_subs = get_sub_industries("电子科技")
        assert len(tech_subs) == 5
        assert "芯片/半导体" in tech_subs

    def test_all_industries(self):
        """测试获取所有行业"""
        all_ind = get_all_industries()
        assert "电子科技" in all_ind
        assert "金融板块" in all_ind
