"""Tests for history API endpoints."""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestHistoryAPI:
    def test_list_history_stock_analysis(self):
        """Test listing stock_analysis history"""
        response = client.get("/api/v1/history/stock_analysis")
        assert response.status_code == 200
        data = response.json()
        assert "module" in data
        assert data["module"] == "stock_analysis"
        assert "records" in data

    def test_list_history_etf_pool(self):
        """Test listing etf_pool history"""
        response = client.get("/api/v1/history/etf_pool")
        assert response.status_code == 200

    def test_list_history_invalid_module(self):
        """Test listing history for invalid module"""
        response = client.get("/api/v1/history/invalid_module")
        assert response.status_code == 400

    def test_list_history_with_limit(self):
        """Test history list with custom limit"""
        response = client.get("/api/v1/history/stock_analysis?limit=10")
        assert response.status_code == 200

    def test_get_nonexistent_record(self):
        """Test getting a record that doesn't exist"""
        response = client.get("/api/v1/history/stock_analysis/nonexistent.json")
        assert response.status_code == 404

    def test_delete_nonexistent_record(self):
        """Test deleting a record that doesn't exist"""
        response = client.delete("/api/v1/history/stock_analysis/nonexistent.json")
        assert response.status_code == 404
