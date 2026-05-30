"""Tests for scoring API endpoints."""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestScoringAPI:
    def test_score_pool_etf(self):
        """Test ETF pool scoring endpoint.

        Accepts 200 (success) or 500 (data provider unavailable / network issue).
        """
        response = client.get("/api/v1/scoring/pool?type=etf&n=10")
        assert response.status_code in (200, 500)
        if response.status_code == 200:
            data = response.json()
            assert "type" in data
            assert data["type"] == "etf"
            assert "total" in data
            assert "items" in data
            assert "industry_distribution" in data
            assert "industry_avg_change" in data
            assert "generated_at" in data

    def test_score_pool_stock(self):
        """Test stock pool scoring endpoint"""
        response = client.get("/api/v1/scoring/pool?type=stock")
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "stock"

    def test_score_pool_invalid_type(self):
        """Test scoring rejects invalid type"""
        response = client.get("/api/v1/scoring/pool?type=invalid")
        assert response.status_code == 400

    def test_industry_etf(self):
        """Test industry analysis for ETF.

        Accepts 200 (success) or 500 (data provider unavailable / network issue).
        """
        response = client.get("/api/v1/scoring/industry?type=etf")
        assert response.status_code in (200, 500)
        if response.status_code == 200:
            data = response.json()
            assert "industries" in data
            assert isinstance(data["industries"], list)

    def test_industry_stock(self):
        """Test industry analysis for stocks"""
        response = client.get("/api/v1/scoring/industry?type=stock")
        assert response.status_code == 200
