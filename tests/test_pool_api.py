"""Tests for data pool API endpoints."""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestPoolAPI:
    def test_get_etf_pool_default(self):
        """Test ETF pool with default parameters"""
        response = client.get("/api/v1/pool/etf")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "generated_at" in data
        assert isinstance(data["items"], list)

    def test_get_etf_pool_custom_n(self):
        """Test ETF pool with custom count"""
        response = client.get("/api/v1/pool/etf?n=10")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) <= 10

    def test_get_etf_pool_fields(self):
        """Test ETF pool item has all required fields"""
        response = client.get("/api/v1/pool/etf?n=5")
        data = response.json()
        if data["items"]:
            item = data["items"][0]
            required_fields = ["code", "name", "close", "change_pct",
                             "volume_amount", "turnover_rate", "industry", "market", "is_t0"]
            for field in required_fields:
                assert field in item, f"Missing field: {field}"

    def test_get_stock_pool_default(self):
        """Test stock pool with default parameters"""
        response = client.get("/api/v1/pool/stock")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert isinstance(data["items"], list)

    def test_get_stock_pool_min_repeat(self):
        """Test stock pool filters by repeat count"""
        response = client.get("/api/v1/pool/stock?min_repeat=5")
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert item["repeat_count"] >= 5

    def test_get_stock_pool_fields(self):
        """Test stock pool item has all required fields"""
        response = client.get("/api/v1/pool/stock?min_repeat=3")
        data = response.json()
        if data["items"]:
            item = data["items"][0]
            required_fields = ["code", "name", "close", "change_pct",
                             "volume_amount", "turnover_rate", "industry", "market", "repeat_count"]
            for field in required_fields:
                assert field in item, f"Missing field: {field}"

    def test_etf_pool_invalid_n(self):
        """Test ETF pool rejects invalid n parameter"""
        response = client.get("/api/v1/pool/etf?n=0")
        assert response.status_code == 422

    def test_stock_pool_invalid_repeat(self):
        """Test stock pool rejects invalid min_repeat parameter"""
        response = client.get("/api/v1/pool/stock?min_repeat=0")
        assert response.status_code == 422

    def test_export_etf(self):
        """Test ETF pool export endpoint"""
        response = client.get("/api/v1/pool/export/etf")
        assert response.status_code == 200
        data = response.json()
        assert "file_path" in data

    def test_export_stock(self):
        """Test stock pool export endpoint"""
        response = client.get("/api/v1/pool/export/stock")
        assert response.status_code == 200
        data = response.json()
        assert "file_path" in data
