"""
Pydantic models for Web API request/response.

This module defines the data models used for API communication,
including request bodies, response bodies, and status updates.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class MutationType(str, Enum):
    """Types of mutations in evolutionary terms applied to code changes."""

    INSERTION = "insertion"
    DELETION = "deletion"
    SUBSTITUTION = "substitution"
    DUPLICATION = "duplication"
    FRAME_SHIFT = "frame_shift"


class RiskLevel(str, Enum):
    """Risk level classification for hotspot files."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class ChangeType(str, Enum):
    """Type of file change in a Git commit."""

    ADDED = "added"
    MODIFIED = "modified"
    DELETED = "deleted"
    RENAMED = "renamed"
    COPIED = "copied"
    UPDATED = "updated"


# Request Models


class AnalyzeRequest(BaseModel):
    """Request body for repository analysis endpoint."""

    repo_path: str = Field(..., description="Path to the Git repository to analyze")
    depth: Optional[int] = Field(
        default=None,
        ge=1,
        description="Maximum number of commits to analyze. None for all commits.",
    )
    min_churn_threshold: Optional[float] = Field(
        default=None, ge=0, le=10, description="Minimum churn score for hotspots (0-10)"
    )
    include_hotspots: bool = Field(
        default=True, description="Whether to include hotspot detection in analysis"
    )
    include_entropy: bool = Field(
        default=True, description="Whether to include entropy calculations"
    )
    include_mutation: bool = Field(
        default=True, description="Whether to include mutation spectrum analysis"
    )


class BatchAnalyzeRequest(BaseModel):
    """Request body for batch repository analysis."""

    repo_paths: list[str] = Field(
        ..., min_length=1, description="List of repository paths to analyze"
    )
    max_workers: int = Field(
        default=4, ge=1, le=16, description="Maximum number of concurrent workers"
    )
    depth: Optional[int] = Field(
        default=None, ge=1, description="Maximum commits per repository"
    )


# Response Models


class CommitModel(BaseModel):
    """Represents a Git commit with metadata."""

    hash: str
    author: str
    timestamp: datetime
    message: str
    parents: list[str] = Field(default_factory=list)

    @classmethod
    def from_core(cls, core_commit: Any) -> "CommitModel":
        """Create from core model Commit."""
        return cls(
            hash=core_commit.hash,
            author=core_commit.author,
            timestamp=core_commit.timestamp,
            message=core_commit.message,
            parents=core_commit.parents,
        )


class FileChangeModel(BaseModel):
    """Represents a change to a single file in a commit."""

    file_path: str
    change_type: ChangeType
    added_lines: int
    removed_lines: int
    size: int
    timestamp: Optional[datetime] = None

    @classmethod
    def from_core(cls, core_change: Any) -> "FileChangeModel":
        """Create from core model FileChange."""
        change_type_map = {
            "added": ChangeType.ADDED,
            "modified": ChangeType.MODIFIED,
            "deleted": ChangeType.DELETED,
            "renamed": ChangeType.RENAMED,
            "copied": ChangeType.COPIED,
            "add": ChangeType.ADDED,
            "modify": ChangeType.MODIFIED,
            "delete": ChangeType.DELETED,
            "rename": ChangeType.RENAMED,
            "copy": ChangeType.COPIED,
        }
        ct_value = getattr(core_change, "change_type", None)
        if ct_value:
            ct_str = ct_value.value if hasattr(ct_value, "value") else str(ct_value)
            ct_enum = change_type_map.get(ct_str, ChangeType.MODIFIED)
        else:
            ct_enum = ChangeType.MODIFIED

        return cls(
            file_path=getattr(core_change, "file_path", ""),
            change_type=ct_enum,
            added_lines=getattr(core_change, "added_lines", 0),
            removed_lines=getattr(core_change, "removed_lines", 0),
            size=getattr(core_change, "size", 0),
            timestamp=getattr(core_change, "timestamp", None),
        )


class HotspotModel(BaseModel):
    """
    Represents a hotspot file identified by high mutation rate.

    A hotspot is a file with elevated churn, entropy, and mutation frequency
    that may indicate areas of the codebase requiring attention.

    ## Field Descriptions

    - `file_path`: Path to the file relative to repository root
    - `churn_score`: Combined score (0-10) based on change frequency, entropy, and recent activity
    - `mutation_signatures`: Distribution of mutation types (insertion, deletion, substitution)
    - `risk_level`: Assessment category (low, medium, high, critical)
    - `author_entropy`: Entropy of contributor distribution (higher = more contributors)
    - `time_entropy`: Entropy of timestamp distribution (higher = more evenly distributed)
    - `recent_commits`: Number of commits in recent analysis window
    - `total_commits`: Total commit count for the file
    - `first_commit`/`last_commit`: Date range of changes
    """

    file_path: str
    churn_score: float
    mutation_signatures: dict[str, float]
    risk_level: RiskLevel
    author_entropy: float = 0.0
    time_entropy: float = 0.0
    recent_commits: int = 0
    total_commits: int = 0
    first_commit: Optional[datetime] = None
    last_commit: Optional[datetime] = None

    @classmethod
    def from_core(cls, core_hotspot: Any) -> "HotspotModel":
        """Create from core model Hotspot."""
        return cls(
            file_path=core_hotspot.file_path,
            churn_score=core_hotspot.churn_score,
            mutation_signatures={
                k.value: v for k, v in core_hotspot.mutation_signatures.items()
            },
            risk_level=core_hotspot.risk_level,
            author_entropy=core_hotspot.author_entropy,
            time_entropy=core_hotspot.time_entropy,
            recent_commits=core_hotspot.recent_commits,
            total_commits=core_hotspot.total_commits,
            first_commit=core_hotspot.first_commit,
            last_commit=core_hotspot.last_commit,
        )


class RepositoryAnalysisModel(BaseModel):
    """Represents the complete analysis of a Git repository."""

    repo_path: str
    commits: list[CommitModel] = Field(default_factory=list)
    files: dict[str, list[FileChangeModel]] = Field(default_factory=dict)
    hotspots: list[HotspotModel] = Field(default_factory=list)
    date_range: Optional[dict[str, Optional[str]]] = Field(default=None)
    authors: dict[str, int] = Field(default_factory=dict)
    total_commits: int = 0
    total_files: int = 0
    total_additions: int = 0
    total_deletions: int = 0
    start_date: Optional[str] = None
    end_date: Optional[str] = None

    @classmethod
    def from_core(cls, core_analysis: Any) -> "RepositoryAnalysisModel":
        """Create from core model RepositoryAnalysis."""
        commits = [CommitModel.from_core(c) for c in core_analysis.commits]
        files = {
            fp: [FileChangeModel.from_core(c) for c in changes]
            for fp, changes in core_analysis.files.items()
        }
        hotspots = [HotspotModel.from_core(h) for h in core_analysis.hotspots]

        date_range = None
        if core_analysis.date_range:
            date_range = {
                "start": core_analysis.date_range[0].isoformat()
                if core_analysis.date_range[0]
                else None,
                "end": core_analysis.date_range[1].isoformat()
                if core_analysis.date_range[1]
                else None,
            }

        return cls(
            repo_path=core_analysis.repo_path,
            commits=commits,
            files=files,
            hotspots=hotspots,
            date_range=date_range,
            authors=core_analysis.authors,
            total_commits=core_analysis.total_commits,
            total_files=core_analysis.total_files,
            total_additions=core_analysis.total_additions,
            total_deletions=core_analysis.total_deletions,
            start_date=date_range["start"] if date_range else None,
            end_date=date_range["end"] if date_range else None,
        )


class AnalysisSummary(BaseModel):
    """Summary of analysis results."""

    total_commits: int
    total_files: int
    total_additions: int
    total_deletions: int
    hotspots_count: int
    date_range: Optional[dict[str, Optional[str]]]


class AnalysisResponse(BaseModel):
    """
    Response for repository analysis.

    Contains the complete results of a repository analysis task.
    """

    task_id: str
    status: str
    repository_path: str
    summary: Optional[AnalysisSummary] = None
    hotspots: list[HotspotModel] = Field(default_factory=list)
    mutation_spectrum: Optional[dict[str, Any]] = Field(default=None)
    authors: dict[str, int] = Field(default_factory=dict)


class HotspotsResponse(BaseModel):
    """
    Response for hotspots-only query.

    Returns filtered results containing only hotspot information and summary.
    """

    task_id: str
    status: str
    repository_path: str
    hotspots: list[HotspotModel]
    summary: AnalysisSummary


# Task Status Models


class TaskStatus(str, Enum):
    """Status of an asynchronous analysis task."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskStatusResponse(BaseModel):
    """Response for task status query."""

    task_id: str
    status: TaskStatus
    repository_path: Optional[str] = None
    progress: Optional[float] = None  # 0-100
    error: Optional[str] = None
    result_available: bool = False


# Error Models


class ErrorResponse(BaseModel):
    """
    Error response model.

    Standardized error format for API error responses.
    """

    error: str
    code: str
    details: Optional[dict[str, Any]] = Field(default=None)


class ValidationErrorModel(BaseModel):
    """Validation error detail."""

    loc: list[str]
    msg: str
    type: str


class ValidationErrorResponse(BaseModel):
    """Validation error response."""

    detail: list[ValidationErrorModel]


# Health and Info Models


class HealthStatus(str, Enum):
    """Health status of the service."""

    OK = "ok"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class HealthResponse(BaseModel):
    """
    Health check response.

    Returns service status for monitoring tools.
    """

    status: HealthStatus
    version: str
    uptime_seconds: Optional[float] = None
    checks: Optional[dict[str, str]] = Field(default=None)


class APIInfoResponse(BaseModel):
    """API information response."""

    name: str
    version: str
    description: str
    endpoints: dict[str, str]


# Utility Functions


def model_to_dict(obj: Any) -> dict[str, Any]:
    """Convert core model to dict for API response."""
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    elif hasattr(obj, "__dict__"):
        return vars(obj)
    return str(obj)
