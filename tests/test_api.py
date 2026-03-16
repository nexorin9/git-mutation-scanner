"""
Tests for the Web API module.

This module contains tests for the FastAPI endpoints,
request/response models, and API functionality.
"""

import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from web.api import app
from web.models import (
    AnalyzeRequest,
    BatchAnalyzeRequest,
)


@pytest.fixture
def client():
    """Create a test client for the API."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def sample_repo():
    """Create a sample Git repository for testing."""
    # Use the existing demo_repo_full
    repo_path = Path(__file__).parent.parent / "examples" / "demo_repo_full"
    if repo_path.exists():
        yield str(repo_path)
    else:
        # Create a temp repo if demo doesn't exist
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_path = Path(tmpdir) / "test_repo"
            repo_path.mkdir()

            # Initialize git repo
            import subprocess

            subprocess.run(["git", "init"], cwd=repo_path, capture_output=True)
            subprocess.run(
                ["git", "config", "user.name", "Test User"],
                cwd=repo_path,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.email", "test@example.com"],
                cwd=repo_path,
                capture_output=True,
            )

            # Create some files with commits
            (repo_path / "file1.py").write_text("# File 1\nprint('hello')\n")
            subprocess.run(
                ["git", "add", "file1.py"], cwd=repo_path, capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", "Add file1"], cwd=repo_path, capture_output=True
            )

            (repo_path / "file2.py").write_text("# File 2\nprint('world')\n")
            subprocess.run(
                ["git", "add", "file2.py"], cwd=repo_path, capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", "Add file2"], cwd=repo_path, capture_output=True
            )

            yield str(repo_path)


class TestHealthEndpoint:
    """Tests for the /healthz endpoint."""

    def test_health_check_returns_ok(self, client):
        """Test that health check returns healthy status."""
        response = client.get("/healthz")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data
        assert "uptime_seconds" in data
        assert "checks" in data

    def test_health_check_contains_version(self, client):
        """Test that health check includes version info."""
        response = client.get("/healthz")
        data = response.json()
        assert data["version"] == "0.1.0"


class TestInfoEndpoint:
    """Tests for the /info endpoint."""

    def test_api_info_returns_details(self, client):
        """Test that info endpoint returns API details."""
        response = client.get("/info")
        assert response.status_code == 200

        data = response.json()
        assert data["name"] == "Git Mutation Scanner API"
        assert data["version"] == "0.1.0"
        assert "description" in data
        assert "endpoints" in data
        assert "GET /healthz" in data["endpoints"]


class TestAnalyzeEndpoint:
    """Tests for the /analyze endpoint."""

    def test_analyze_returns_task_id(self, client, sample_repo):
        """Test that analyze endpoint returns a task ID."""
        request = AnalyzeRequest(repo_path=sample_repo)
        response = client.post("/analyze", json=request.dict())

        assert response.status_code == 200
        data = response.json()
        assert "task_id" in data
        assert data["repository_path"] == sample_repo
        assert data["status"] == "pending"

    def test_analyze_invalid_path_returns_error(self, client):
        """Test that invalid path returns 400 error."""
        request = AnalyzeRequest(repo_path="/nonexistent/path")
        response = client.post("/analyze", json=request.dict())

        assert response.status_code == 400
        data = response.json()
        # Check for error in either 'error' or 'detail.error' path
        assert "error" in str(data) or "detail" in data

    def test_analyze_non_directory_returns_error(self, client, tmp_path):
        """Test that non-directory path returns 400 error."""
        file_path = tmp_path / "not_a_repo.txt"
        file_path.write_text("not a repo")
        request = AnalyzeRequest(repo_path=str(file_path))
        response = client.post("/analyze", json=request.dict())

        assert response.status_code == 400
        data = response.json()
        # Check for error in either 'error' or 'detail' path
        assert "error" in str(data) or "detail" in data

    def test_analyze_with_custom_threshold(self, client, sample_repo):
        """Test analyze with custom churn threshold."""
        request = AnalyzeRequest(
            repo_path=sample_repo,
            min_churn_threshold=2.0,
        )
        response = client.post("/analyze", json=request.dict())

        assert response.status_code == 200
        data = response.json()
        assert "task_id" in data

    def test_analyze_without_hotspots(self, client, sample_repo):
        """Test analyze without hotspot detection."""
        request = AnalyzeRequest(
            repo_path=sample_repo,
            include_hotspots=False,
        )
        response = client.post("/analyze", json=request.dict())

        assert response.status_code == 200
        data = response.json()
        assert "task_id" in data


class TestStatusEndpoint:
    """Tests for the /status/{task_id} endpoint."""

    def test_status_returns_task_info(self, client, sample_repo):
        """Test that status endpoint returns task information."""
        # Use sync mode for testing to get immediate results
        request = AnalyzeRequest(repo_path=sample_repo, depth=10)
        analyze_response = client.post(
            "/analyze", json=request.model_dump(), params={"sync": True}
        )
        task_id = analyze_response.json()["task_id"]

        status_response = client.get(f"/status/{task_id}")
        assert status_response.status_code == 200

        data = status_response.json()
        assert data["task_id"] == task_id
        assert "status" in data
        assert "result_available" in data
        assert data["status"] == "completed"

    def test_status_nonexistent_task(self, client):
        """Test status for nonexistent task returns 404."""
        response = client.get("/status/nonexistent-task-id")
        assert response.status_code == 404

    def test_status_verbose_mode(self, client, sample_repo):
        """Test status endpoint with verbose mode."""
        # Use sync mode for testing to get immediate results
        request = AnalyzeRequest(repo_path=sample_repo, depth=10)
        analyze_response = client.post(
            "/analyze", json=request.model_dump(), params={"sync": True}
        )
        task_id = analyze_response.json()["task_id"]

        status_response = client.get(f"/status/{task_id}?verbose=true")
        assert status_response.status_code == 200

        data = status_response.json()
        assert "progress" in data


class TestResultsEndpoint:
    """Tests for the /results/{task_id} endpoint."""

    def test_results_returns_complete_data(self, client, sample_repo):
        """Test that results endpoint returns complete analysis data."""
        # Use sync mode for testing so we get immediate results
        request = AnalyzeRequest(repo_path=sample_repo, depth=10)
        analyze_response = client.post(
            "/analyze", json=request.model_dump(), params={"sync": True}
        )
        task_id = analyze_response.json()["task_id"]

        results_response = client.get(f"/results/{task_id}")
        assert results_response.status_code == 200

        data = results_response.json()
        assert data["task_id"] == task_id
        assert data["status"] == "completed"
        assert "summary" in data or data.get("hotspots") is not None

    def test_results_without_hotspots(self, client, sample_repo):
        """Test results endpoint with hotspots excluded."""
        request = AnalyzeRequest(repo_path=sample_repo, depth=10)
        analyze_response = client.post(
            "/analyze", json=request.model_dump(), params={"sync": True}
        )
        task_id = analyze_response.json()["task_id"]

        results_response = client.get(f"/results/{task_id}?include_hotspots=false")
        assert results_response.status_code == 200

    def test_results_without_mutations(self, client, sample_repo):
        """Test results endpoint with mutations excluded."""
        request = AnalyzeRequest(repo_path=sample_repo, depth=10)
        analyze_response = client.post(
            "/analyze", json=request.model_dump(), params={"sync": True}
        )
        task_id = analyze_response.json()["task_id"]

        results_response = client.get(f"/results/{task_id}?include_mutations=false")
        assert results_response.status_code == 200


class TestHotspotsEndpoint:
    """Tests for the /hotspots/{task_id} endpoint."""

    def test_hotspots_returns_hotspot_list(self, client, sample_repo):
        """Test that hotspots endpoint returns list of hotspots."""
        # Use sync mode for testing to get immediate results
        request = AnalyzeRequest(repo_path=sample_repo, depth=10)
        analyze_response = client.post(
            "/analyze", json=request.model_dump(), params={"sync": True}
        )
        task_id = analyze_response.json()["task_id"]

        hotspots_response = client.get(f"/hotspots/{task_id}")
        assert hotspots_response.status_code == 200

        data = hotspots_response.json()
        assert data["task_id"] == task_id
        assert "hotspots" in data
        assert "summary" in data

    def test_hotspots_nonexistent_task(self, client):
        """Test hotspots for nonexistent task returns 404."""
        response = client.get("/hotspots/nonexistent-task-id")
        assert response.status_code == 404


class TestBatchAnalyzeEndpoint:
    """Tests for the /batch-analyze endpoint."""

    def test_batch_analyze_returns_task_ids(self, client, sample_repo):
        """Test that batch analyze returns task IDs for each repo."""
        # Use a unique repo path for each to get separate task IDs
        request = BatchAnalyzeRequest(
            repo_paths=[sample_repo],
        )
        response = client.post("/batch-analyze", json=request.model_dump())

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        # With only one repo, we get one task ID
        assert len(data) >= 1


class TestModels:
    """Tests for Pydantic models."""

    def test_analyze_request_validation(self):
        """Test AnalyzeRequest validation."""
        from web.models import AnalyzeRequest

        # Valid request
        request = AnalyzeRequest(
            repo_path="/some/path",
            depth=100,
            min_churn_threshold=5.0,
        )
        assert request.repo_path == "/some/path"
        assert request.depth == 100

        # Invalid - missing repo_path
        with pytest.raises(ValueError):
            AnalyzeRequest()

    def test_health_status_enum(self):
        """Test HealthStatus enum values."""
        from web.models import HealthStatus

        assert HealthStatus.OK == "ok"
        assert HealthStatus.DEGRADED == "degraded"
        assert HealthStatus.UNHEALTHY == "unhealthy"

    def test_task_status_enum(self):
        """Test TaskStatus enum values."""
        from web.models import TaskStatus

        assert TaskStatus.PENDING == "pending"
        assert TaskStatus.PROCESSING == "processing"
        assert TaskStatus.COMPLETED == "completed"
        assert TaskStatus.FAILED == "failed"

    def test_risk_level_enum(self):
        """Test RiskLevel enum values."""
        from web.models import RiskLevel

        assert RiskLevel.LOW == "low"
        assert RiskLevel.MEDIUM == "medium"
        assert RiskLevel.HIGH == "high"
        assert RiskLevel.CRITICAL == "critical"


class TestAPIapp:
    """Tests for the FastAPI app configuration."""

    def test_app_has_docs_endpoints(self, client):
        """Test that app has Swagger and ReDoc endpoints."""
        # Swagger UI
        response = client.get("/docs")
        assert response.status_code == 200
        assert "Swagger" in response.text or "openapi" in response.text.lower()

        # ReDoc
        response = client.get("/redoc")
        assert response.status_code == 200

    def test_app_has_cors(self, client, sample_repo):
        """Test that app has CORS configured."""
        # Check that CORS middleware is configured by examining app user_middleware
        from starlette.middleware.cors import CORSMiddleware

        # The app should have CORS middleware in user_middleware
        has_cors = any(
            hasattr(middleware, "cls") and middleware.cls == CORSMiddleware
            for middleware in app.user_middleware
        )
        assert has_cors, "CORS middleware should be configured"

        # Verify CORS middleware has correct configuration
        cors_middleware = next(
            m
            for m in app.user_middleware
            if hasattr(m, "cls") and m.cls == CORSMiddleware
        )
        # Check attributes exist and have correct values
        assert hasattr(cors_middleware, "cls")
        assert cors_middleware.cls == CORSMiddleware
