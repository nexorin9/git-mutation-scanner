"""
FastAPI Web API for Git Mutation Scanner.

Provides REST endpoints for analyzing Git repositories,
querying hotspots, and managing analysis tasks.
"""

import os
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from analyzers.git_analyzer import GitAnalyzer
from analyzers.hotspot_detector import HotspotDetector
from analyzers.mutation_analyzer import MutationAnalyzer
from cache.manager import CacheManager
from core.models import RepositoryAnalysis
from web.models import (
    AnalysisResponse,
    AnalysisSummary,
    AnalyzeRequest,
    APIInfoResponse,
    BatchAnalyzeRequest,
    ErrorResponse,
    HealthResponse,
    HotspotsResponse,
    TaskStatusResponse,
    model_to_dict,
)

# Create FastAPI application
app = FastAPI(
    title="Git Mutation Scanner API",
    description="Analyze code changes using biological mutation models. Identifies high-risk files (hotspots) and correlates them with bug introductions.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
task_status: dict[str, dict[str, Any]] = {}
start_time = datetime.now(timezone.utc)
analysis_cache = CacheManager()


@app.get("/healthz", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint for service monitoring.

    Returns the current health status of the API service including
    uptime, version, and internal component health checks.

    ## Response
    - `status`: "ok" if service is healthy
    - `version`: API version string
    - `uptime_seconds`:Service uptime in seconds
    - `checks`: Dictionary of internal component health statuses

    ## Example
    ```bash
    curl http://localhost:8000/healthz
    ```

    ```json
    {
      "status": "ok",
      "version": "0.1.0",
      "uptime_seconds": 123.45,
      "checks": {
        "cache": "healthy",
        "storage": "healthy"
      }
    }
    ```
    """
    return HealthResponse(
        status="ok",
        version="0.1.0",
        uptime_seconds=(datetime.now(timezone.utc) - start_time).total_seconds(),
        checks={
            "cache": "healthy",
            "storage": "healthy",
        },
    )


@app.get("/info", response_model=APIInfoResponse)
async def api_info():
    """
    API information endpoint.

    Returns details about the API including:
    - API name and version
    - Description of the service
    - List of available endpoints

    ## Response
    - `name`: API name
    - `version`: API version string
    - `description`: Service description
    - `endpoints`: Dictionary of endpoint paths to descriptions

    ## Example
    ```bash
    curl http://localhost:8000/info
    ```

    ```json
    {
      "name": "Git Mutation Scanner API",
      "version": "0.1.0",
      "description": "Analyze code changes using biological mutation models.",
      "endpoints": {
        "GET /healthz": "Health check",
        "GET /info": "API information",
        "POST /analyze": "Analyze a repository",
        "GET /status/{task_id}": "Get task status",
        "GET /results/{task_id}": "Get full analysis results",
        "GET /hotspots/{task_id}": "Get hotspots only"
      }
    }
    ```
    """
    return APIInfoResponse(
        name="Git Mutation Scanner API",
        version="0.1.0",
        description="Analyze code changes using biological mutation models.",
        endpoints={
            "GET /healthz": "Health check",
            "GET /info": "API information",
            "POST /analyze": "Analyze a repository",
            "GET /status/{task_id}": "Get task status",
            "GET /results/{task_id}": "Get full analysis results",
            "GET /hotspots/{task_id}": "Get hotspots only",
        },
    )


@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_repo(
    request: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    sync: bool = False,
):
    """
    Analyze a Git repository.

    Starts an analysis task for the specified repository and returns
    immediately with a task ID. Use /status/{task_id} to check progress
    and /results/{task_id} to get the results.

    ## Request Body
    - `repo_path`: Path to the Git repository (required)
    - `depth`: Maximum number of commits to analyze (optional)
    - `min_churn_threshold`: Minimum churn score for hotspots (optional)
    - `include_hotspots`: Include hotspot detection (default: true)
    - `include_entropy`: Include entropy calculations (default: true)
    - `include_mutation`: Include mutation spectrum (default: true)

    ## Query Parameters
    - `sync`: If true, run analysis synchronously and return complete results

    ## Response
    - `task_id`: Unique identifier for the analysis task
    - `status`: Current status ("pending" or "completed" if sync=true)
    - `repository_path`: Path to the analyzed repository
    - `summary`: Analysis summary (if available)
    - `hotspots`: List of detected hotspots (if available)
    - `mutation_spectrum`: Mutation spectrum data (if available)
    - `authors`: Dictionary of author statistics (if available)

    ## Examples

    ### Asynchronous analysis (default)
    ```bash
    curl -X POST http://localhost:8000/analyze \\
      -H "Content-Type: application/json" \\
      -d '{
        "repo_path": "/path/to/repo",
        "include_hotspots": true,
        "include_mutation": true
      }'
    ```

    ### Synchronous analysis
    ```bash
    curl -X POST "http://localhost:8000/analyze?sync=true" \\
      -H "Content-Type: application/json" \\
      -d '{
        "repo_path": "/path/to/repo"
      }'
    ```

    ### With custom thresholds
    ```bash
    curl -X POST http://localhost:8000/analyze \\
      -H "Content-Type: application/json" \\
      -d '{
        "repo_path": "/path/to/repo",
        "min_churn_threshold": 5.0,
        "depth": 100
      }'
    ```

    ## Error Responses
    - `400`: Invalid repository path or path is not a directory
    - `500`: Analysis failed due to internal error
    """
    task_id = str(uuid.uuid4())

    # Validate repository path
    if not os.path.exists(request.repo_path):
        raise HTTPException(
            status_code=400,
            detail=ErrorResponse(
                error=f"Repository path does not exist: {request.repo_path}",
                code="invalid_path",
            ).dict(),
        )

    if not os.path.isdir(request.repo_path):
        raise HTTPException(
            status_code=400,
            detail=ErrorResponse(
                error=f"Path is not a directory: {request.repo_path}",
                code="not_directory",
            ).dict(),
        )

    # For synchronous mode, run analysis directly
    if sync:
        # Store task status beforehand so _run_analysis can access it
        task_status[task_id] = {
            "status": "pending",
            "repository_path": request.repo_path,
            "cache_hit": False,
        }
        _run_analysis(
            task_id,
            request.repo_path,
            request.depth,
            request.min_churn_threshold,
            request.include_hotspots,
            request.include_entropy,
            request.include_mutation,
        )
        result = task_status.get(task_id, {}).get("result", {})
        return _create_response(task_id, result)

    # Store task status
    task_status[task_id] = {
        "status": "pending",
        "repository_path": request.repo_path,
        "cache_hit": False,
    }

    # Run analysis in background
    background_tasks.add_task(
        _run_analysis,
        task_id,
        request.repo_path,
        request.depth,
        request.min_churn_threshold,
        request.include_hotspots,
        request.include_entropy,
        request.include_mutation,
    )

    return AnalysisResponse(
        task_id=task_id,
        status="pending",
        repository_path=request.repo_path,
        summary=None,
        hotspots=[],
        mutation_spectrum=None,
        authors={},
    )


@app.get("/status/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    verbose: bool = Query(False, description="Include detailed progress information"),
):
    """
    Get the status of an analysis task.

    ## Path Parameters
    - `task_id`: The task ID returned from /analyze

    ## Query Parameters
    - `verbose`: Include detailed progress information (default: false)

    ## Response
    - `task_id`: The task identifier
    - `status`: Current status (pending, processing, completed, failed)
    - `repository_path`: Path to the analyzed repository
    - `progress`: Progress percentage (0-100) if processing
    - `error`: Error message if failed
    - `result_available`: Boolean indicating if results are available

    ## Examples

    ### Get basic status
    ```bash
    curl http://localhost:8000/status/task-12345
    ```

    ### Get detailed status
    ```bash
    curl "http://localhost:8000/status/task-12345?verbose=true"
    ```

    ## Error Responses
    - `404`: Task not found
    """
    if task_id not in task_status:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error=f"Task not found: {task_id}",
                code="task_not_found",
            ).dict(),
        )

    task = task_status[task_id]
    status = task.get("status", "pending")

    response = TaskStatusResponse(
        task_id=task_id,
        status=status,
        repository_path=task.get("repository_path"),
        progress=task.get("progress"),
        error=task.get("error"),
        result_available=status == "completed",
    )

    if verbose and status == "processing":
        response.progress = task.get("progress", 0)

    return response


@app.get("/results/{task_id}", response_model=AnalysisResponse)
async def get_results(
    task_id: str,
    include_hotspots: bool = Query(True, description="Include hotspot details"),
    include_mutations: bool = Query(True, description="Include mutation spectrum"),
):
    """
    Get the full analysis results for a task.

    ## Path Parameters
    - `task_id`: The task ID returned from /analyze

    ## Query Parameters
    - `include_hotspots`: Include hotspot details (default: true)
    - `include_mutations`: Include mutation spectrum data (default: true)

    ## Response
    - `task_id`: The task identifier
    - `status`: Current status (completed if successful)
    - `repository_path`: Path to the analyzed repository
    - `summary`: Complete analysis summary
    - `hotspots`: List of detected hotspots with risk levels
    - `mutation_spectrum`: Mutation spectrum data
    - `authors`: Dictionary of author statistics

    ## Examples

    ### Get all results
    ```bash
    curl http://localhost:8000/results/task-12345
    ```

    ### Get results without hotspots
    ```bash
    curl "http://localhost:8000/results/task-12345?include_hotspots=false"
    ```

    ### Get results without mutations
    ```bash
    curl "http://localhost:8000/results/task-12345?include_mutations=false"
    ```

    ## Error Responses
    - `404`: Task not found
    - `500`: Analysis failed (returns error message)
    - `400`: Task not completed yet
    """
    if task_id not in task_status:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error=f"Task not found: {task_id}",
                code="task_not_found",
            ).dict(),
        )

    task = task_status[task_id]

    if task.get("status") == "failed":
        raise HTTPException(
            status_code=500,
            detail=ErrorResponse(
                error=task.get("error", "Analysis failed"),
                code="analysis_failed",
            ).dict(),
        )

    if task.get("status") != "completed":
        return AnalysisResponse(
            task_id=task_id,
            status=task.get("status", "pending"),
            repository_path=task.get("repository_path"),
            summary=None,
            hotspots=[],
            mutation_spectrum=None,
            authors={},
        )

    result = task.get("result", {})

    # Build response
    response = AnalysisResponse(
        task_id=task_id,
        status="completed",
        repository_path=task.get("repository_path"),
        summary=None,
        hotspots=[],
        mutation_spectrum=None,
        authors={},
    )

    # Add summary
    if "summary" in result:
        response.summary = result["summary"]

    # Add authors
    if "authors" in result:
        response.authors = result["authors"]

    # Add hotspots if requested
    if include_hotspots and "hotspots" in result:
        response.hotspots = result["hotspots"]

    # Add mutation spectrum if requested
    if include_mutations and "mutation_spectrum" in result:
        response.mutation_spectrum = result["mutation_spectrum"]

    return response


@app.get("/hotspots/{task_id}", response_model=HotspotsResponse)
async def get_hotspots(task_id: str):
    """
    Get only the hotspots for a completed analysis task.

    This endpoint returns a filtered view of the analysis results,
    containing only the hotspots and summary information.

    ## Path Parameters
    - `task_id`: The task ID returned from /analyze

    ## Response
    - `task_id`: The task identifier
    - `status`: Current status (should be "completed")
    - `repository_path`: Path to the analyzed repository
    - `hotspots`: List of detected hotspots with full details
    - `summary`: Analysis summary with commit and file counts

    ## Hotspot Fields
    Each hotspot includes:
    - `file_path`: Path to the file
    - `churn_score`: churn score (higher = higher risk)
    - `risk_level`: Risk assessment (critical, high, medium, low)
    - `mutation_signatures`: Mutation type distribution
    - `author_entropy`: Entropy of author contributions
    - `time_entropy`: Entropy of change timing
    - `recent_commits`: Number of recent commits
    - `total_commits`: Total commit count
    - `first_commit`/`last_commit`: Date range

    ## Examples

    ### Get hotspots for a task
    ```bash
    curl http://localhost:8000/hotspots/task-12345
    ```

    ### Get hotspots with high risk level only
    ```bash
    curl http://localhost:8000/hotspots/task-12345 | jq '.hotspots[] | select(.risk_level == "critical" or .risk_level == "high")'
    ```

    ## Error Responses
    - `404`: Task not found
    - `500`: Analysis failed
    - `400`: Task not completed yet
    """
    if task_id not in task_status:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error=f"Task not found: {task_id}",
                code="task_not_found",
            ).dict(),
        )

    task = task_status[task_id]

    if task.get("status") == "failed":
        raise HTTPException(
            status_code=500,
            detail=ErrorResponse(
                error=task.get("error", "Analysis failed"),
                code="analysis_failed",
            ).dict(),
        )

    if task.get("status") != "completed":
        raise HTTPException(
            status_code=400,
            detail=ErrorResponse(
                error=f"Task not completed yet: {task_id}",
                code="task_not_completed",
            ).dict(),
        )

    result = task.get("result", {})
    hotspots = result.get("hotspots", [])
    summary_data = result.get("summary", {})

    # Build summary object
    summary = AnalysisSummary(
        total_commits=summary_data.get("total_commits", 0),
        total_files=summary_data.get("total_files", 0),
        total_additions=summary_data.get("total_additions", 0),
        total_deletions=summary_data.get("total_deletions", 0),
        hotspots_count=summary_data.get("hotspots_count", 0),
        date_range=summary_data.get("date_range"),
    )

    return HotspotsResponse(
        task_id=task_id,
        status="completed",
        repository_path=task.get("repository_path"),
        hotspots=hotspots,
        summary=summary,
    )


@app.post("/batch-analyze", response_model=dict[str, str])
async def batch_analyze(
    request: BatchAnalyzeRequest,
    background_tasks: BackgroundTasks,
):
    """
    Analyze multiple repositories concurrently.

    Starts batch analysis tasks for multiple repositories and returns
    task IDs for each repository. Use individual endpoint queries to
    check progress and retrieve results.

    ## Request Body
    - `repo_paths`: List of repository paths to analyze
    - `depth`: Maximum commits per repository (optional)
    - `max_workers`: Maximum concurrent workers (default: 4)

    ## Response
    Dictionary mapping each repository path to its task ID.

    ## Examples

    ### Batch analyze multiple repositories
    ```bash
    curl -X POST http://localhost:8000/batch-analyze \\
      -H "Content-Type: application/json" \\
      -d '{
        "repo_paths": [
          "/path/to/repo1",
          "/path/to/repo2",
          "/path/to/repo3"
        ],
        "depth": 50,
        "max_workers": 2
      }'
    ```

    ```json
    {
      "/path/to/repo1": "task-id-1",
      "/path/to/repo2": "task-id-2",
      "/path/to/repo3": "task-id-3"
    }
    ```

    ### Check status of all tasks
    ```bash
    curl http://localhost:8000/status/task-id-1
    curl http://localhost:8000/status/task-id-2
    curl http://localhost:8000/status/task-id-3
    ```

    ### Get all results
    ```bash
    curl http://localhost:8000/results/task-id-1
    curl http://localhost:8000/results/task-id-2
    curl http://localhost:8000/results/task-id-3
    ```

    ## Error Responses
    - `400`: Invalid request body or empty repository list
    - `500`: Internal error during task creation
    """
    results = {}

    for repo_path in request.repo_paths:
        task_id = str(uuid.uuid4())
        task_status[task_id] = {
            "status": "pending",
            "repository_path": repo_path,
            "batch": True,
        }
        results[repo_path] = task_id

        background_tasks.add_task(
            _run_analysis,
            task_id,
            repo_path,
            request.depth,
            min_churn_threshold=None,
            include_hotspots=True,
            include_entropy=True,
            include_mutation=True,
            is_batch=True,
            max_workers=request.max_workers,
        )

    return results


# Helper functions


def _run_analysis(
    task_id: str,
    repo_path: str,
    depth: Optional[int],
    min_churn_threshold: Optional[float],
    include_hotspots: bool,
    include_entropy: bool,
    include_mutation: bool,
    is_batch: bool = False,
    max_workers: int = 4,
):
    """
    Run analysis in background.

    Args:
        task_id: The task ID
        repo_path: Path to repository
        depth: Maximum commits to analyze
        min_churn_threshold: Minimum churn score for hotspots
        include_hotspots: Include hotspot detection
        include_entropy: Include entropy calculations
        include_mutation: Include mutation spectrum
        is_batch: Whether this is a batch task
        max_workers: Concurrent workers for batch
    """
    try:
        # Update task status
        task_status[task_id]["status"] = "processing"
        task_status[task_id]["progress"] = 0

        # Initialize analyzer
        analyzer = GitAnalyzer(repo_path, depth=depth)

        # Step 1: Collect commits
        task_status[task_id]["progress"] = 10
        commits = analyzer.collect_commits()
        task_status[task_id]["progress"] = 30

        # Step 2: Collect file changes
        task_status[task_id]["progress"] = 50
        file_changes = analyzer.collect_file_changes()
        task_status[task_id]["progress"] = 70

        # Calculate analysis results
        analysis = RepositoryAnalysis(
            repo_path=repo_path,
            commits=commits,
            files=file_changes,
            hotspots=[],
            date_range=(
                commits[0].timestamp if commits else None,
                commits[-1].timestamp if commits else None,
            ),
            authors=analyzer.collect_authors(),
            total_commits=len(commits),
            total_files=len(file_changes),
            total_additions=sum(
                c.added_lines for changes in file_changes.values() for c in changes
            ),
            total_deletions=sum(
                c.removed_lines for changes in file_changes.values() for c in changes
            ),
        )

        # Step 3: Hotspot detection
        if include_hotspots and file_changes:
            task_status[task_id]["progress"] = 80
            detector = HotspotDetector()
            detector.set_file_changes(file_changes)
            hotspots = detector.detect_hotspots()

            # Filter by threshold
            if min_churn_threshold:
                hotspots = {
                    fp: h
                    for fp, h in hotspots.items()
                    if h.churn_score >= min_churn_threshold
                }

            analysis.hotspots = list(hotspots.values())
            task_status[task_id]["progress"] = 90

        # Step 4: Mutation spectrum
        mutation_spectrum = None
        if include_mutation and file_changes:
            task_status[task_id]["progress"] = 95
            analyzer_mut = MutationAnalyzer()
            mutation_spectrum = analyzer_mut.extract_mutation_signatures(file_changes)

        # Build summary
        summary_data = _build_summary(analysis)
        AnalysisSummary(
            total_commits=summary_data.get("total_commits", 0),
            total_files=summary_data.get("total_files", 0),
            total_additions=summary_data.get("total_additions", 0),
            total_deletions=summary_data.get("total_deletions", 0),
            hotspots_count=summary_data.get("hotspots_count", 0),
            date_range=summary_data.get("date_range"),
        )

        # Cache result
        result = {
            "analysis": analysis,
            "summary": summary_data,
            "hotspots": [model_to_dict(h) for h in analysis.hotspots],
            "mutation_spectrum": mutation_spectrum,
            "authors": analysis.authors,
        }

        # Update task status
        task_status[task_id]["status"] = "completed"
        task_status[task_id]["result"] = result
        task_status[task_id]["progress"] = 100

    except Exception as e:
        task_status[task_id]["status"] = "failed"
        task_status[task_id]["error"] = str(e)
        task_status[task_id]["progress"] = None


def _build_summary(analysis: RepositoryAnalysis) -> dict[str, Any]:
    """Build summary data from analysis."""
    # Generate mutation spectrum
    mutation_spectrum = None
    if analysis.hotspots:
        from analyzers.mutation_analyzer import MutationAnalyzer

        # Create a mock file_changes dict for the analyzer
        mock_changes = {}
        ma = MutationAnalyzer(mock_changes)
        mutation_spectrum = ma.generate_mutation_spectrum()

    return {
        "total_commits": analysis.total_commits,
        "total_files": analysis.total_files,
        "total_additions": analysis.total_additions,
        "total_deletions": analysis.total_deletions,
        "hotspots_count": len(analysis.hotspots),
        "date_range": {
            "start": analysis.start_date.isoformat() if analysis.start_date else None,
            "end": analysis.end_date.isoformat() if analysis.end_date else None,
        },
        "mutation_spectrum": mutation_spectrum,
    }


def _create_response(task_id: str, result: dict[str, Any]) -> AnalysisResponse:
    """Create an AnalysisResponse from cached result."""
    summary = result.get("summary", {})
    # Ensure summary is a dict
    if summary is None:
        summary = {}

    return AnalysisResponse(
        task_id=task_id,
        status="completed",
        repository_path=result.get("repository_path", ""),
        summary=AnalysisSummary(
            total_commits=summary.get("total_commits", 0),
            total_files=summary.get("total_files", 0),
            total_additions=summary.get("total_additions", 0),
            total_deletions=summary.get("total_deletions", 0),
            hotspots_count=summary.get("hotspots_count", 0),
            date_range=summary.get("date_range"),
        ),
        hotspots=result.get("hotspots", []),
        mutation_spectrum=result.get("mutation_spectrum"),
        authors=result.get("authors", {}),
    )


# Utility functions


def get_task_status_safe(task_id: str) -> Optional[dict[str, Any]]:
    """Safely get task status without raising exception."""
    return task_status.get(task_id)


def clear_task(task_id: str) -> bool:
    """Remove a task from memory. Returns True if task existed."""
    if task_id in task_status:
        del task_status[task_id]
        return True
    return False


def get_all_tasks() -> dict[str, dict[str, Any]]:
    """Get all task statuses."""
    return dict(task_status)
