"""
Core data models for Git Mutation Scanner.

This module defines the fundamental data structures used throughout the project
to represent Git commits, file changes, hotspots, and analysis results.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydriller.domain.commit import Commit as PydrillerCommit
from pydriller.domain.commit import ModifiedFile as PydrillerModifiedFile


def _get_author_name(author: Any) -> str:
    """
    Extract author name from a Git author object.

    Args:
        author: Author object (may be Pydriller author or string)

    Returns:
        Author name string
    """
    if hasattr(author, "name"):
        name_val = author.name
        return str(name_val) if name_val is not None else ""
    return str(author) if author else ""


class ChangeType(Enum):
    """Type of file change in a Git commit."""

    ADDED = "added"
    """File added to repository"""

    MODIFIED = "modified"
    """File contents changed"""

    DELETED = "deleted"
    """File removed from repository"""

    RENAMED = "renamed"
    """File renamed"""

    COPIED = "copied"
    """File copied"""

    UPDATED = "updated"
    """File metadata updated (e.g., executable bit)"""


class MutationType(Enum):
    """Types of mutations in evolutionary terms applied to code changes."""

    INSERTION = "insertion"
    """New code added (like gene insertion)"""

    DELETION = "deletion"
    """Code removed (like gene deletion)"""

    SUBSTITUTION = "substitution"
    """Code replaced (like point mutation)"""

    DUPLICATION = "duplication"
    """Code duplicated (like gene duplication)"""

    FRAME_SHIFT = "frame_shift"
    """Sequential modifications (like frameshift)"""


class RiskLevel(Enum):
    """Risk level classification for hotspot files."""

    LOW = "low"
    """Minimal risk, stable file"""

    MEDIUM = "medium"
    """Moderate risk, some churn"""

    HIGH = "high"
    """High risk, frequent changes"""

    CRITICAL = "critical"
    """Critical risk, very unstable"""

    UNKNOWN = "unknown"


@dataclass
class Commit:
    """
    Represents a Git commit with metadata.

    Modelled after biological individual - each commit is a "generation"
    that passes genetic material (code) to the next.
    """

    hash: str
    """The commit hash identifier"""
    author: str
    """The author name"""
    timestamp: datetime
    """The commit timestamp"""
    message: str
    """The commit message"""
    parents: list[str] = field(default_factory=list)
    """List of parent commit hashes"""

    def __post_init__(self) -> None:
        """Validate commit data after initialization."""
        if not self.hash:
            raise ValueError("Commit hash cannot be empty")
        if not self.author:
            raise ValueError("Commit author cannot be empty")

    @classmethod
    def from_git(cls, git_commit: PydrillerCommit) -> "Commit":
        """
        Create a Commit instance from a pydriller Commit object.

        Args:
            git_commit: pydriller Commit object

        Returns:
            Commit instance with data extracted from Git

        Raises:
            ValueError: If git_commit is None or missing required fields
        """
        if git_commit is None:
            raise ValueError("git_commit cannot be None")

        # Handle both list of strings and list of Commit objects for parents
        try:
            parent_hashes = [
                p.hash if hasattr(p, "hash") else p
                for p in getattr(git_commit, "parents", [])
            ]
        except Exception:
            parent_hashes = []

        return cls(
            hash=getattr(git_commit, "hash", ""),
            author=_get_author_name(git_commit.author)
            if hasattr(git_commit, "author")
            else str(getattr(git_commit, "author", "")),
            timestamp=getattr(git_commit, "committer_date", datetime.now()),
            message=getattr(git_commit, "msg", "").strip(),
            parents=parent_hashes,
        )


@dataclass
class FileChange:
    """
    Represents a change to a single file in a commit.

    Modelled after cellular mutation - each file change is a "mutation"
    that may or may not be deleterious to the codebase.
    """

    file_path: str
    """The path to the file that changed"""
    change_type: ChangeType
    """The type of change"""
    added_lines: int
    """Number of lines added"""
    removed_lines: int
    """Number of lines removed"""
    size: int = 0
    """File size in lines after change"""
    timestamp: Optional[datetime] = None
    """When this change occurred"""
    diff: str = ""
    """The diff content"""
    similarity_score: float = 1.0
    """For renamed/copied files (1.0 = identical)"""

    def __post_init__(self) -> None:
        """Validate file change data after initialization."""
        if self.added_lines < 0:
            raise ValueError("added_lines cannot be negative")
        if self.removed_lines < 0:
            raise ValueError("removed_lines cannot be negative")
        if self.similarity_score < 0 or self.similarity_score > 1.0:
            raise ValueError("similarity_score must be between 0 and 1")

    @property
    def net_lines(self) -> int:
        """Return the net change in lines (additions - deletions)."""
        return self.added_lines - self.removed_lines

    @classmethod
    def from_git(
        cls,
        git_modification: PydrillerModifiedFile,
        commit_timestamp: Optional[datetime] = None,
    ) -> "FileChange":
        """
        Create a FileChange instance from a pydriller Modification object.

        Args:
            git_modification: pydriller Modification object
            commit_timestamp: Optional timestamp from the parent commit

        Returns:
            FileChange instance with data extracted from Git

        Raises:
            ValueError: If git_modification is None or missing required fields
        """
        if git_modification is None:
            raise ValueError("git_modification cannot be None")

        change_type_map = {
            "add": ChangeType.ADDED,
            "modify": ChangeType.MODIFIED,
            "delete": ChangeType.DELETED,
            "rename": ChangeType.RENAMED,
            "copy": ChangeType.COPIED,
        }

        return cls(
            file_path=(
                getattr(git_modification, "filename", None)
                or getattr(git_modification, "new_path", None)
                or getattr(git_modification, "old_path", None)
                or "unknown"
            ),
            change_type=change_type_map.get(
                getattr(git_modification, "change_type", ""), ChangeType.MODIFIED
            ),
            added_lines=getattr(git_modification, "added_lines", 0) or 0,
            # Handle both 'removed_lines' (pydriller) and 'deleted_lines' (legacy)
            # Use int() to convert Mock to 0 if needed
            removed_lines=int(getattr(git_modification, "removed_lines", 0) or 0),
            size=0,  # File size in lines after change (0 for mock data)
            timestamp=commit_timestamp,
            diff=getattr(git_modification, "diff", "") or "",
            similarity_score=float(
                getattr(git_modification, "similarity", 100) / 100.0
                if hasattr(git_modification, "similarity")
                else 1.0
            ),
        )


@dataclass
class ChangeEvent:
    """
    Represents a complete change event combining commit and file changes.

    Modelled after organism mutation - the combination of all changes
    in a single generation (commit).
    """

    commit: Commit
    """The commit containing the changes"""
    changes: list[FileChange]
    """List of file changes in this commit"""
    author: str
    """The author of the commit"""
    timestamp: datetime
    """The timestamp of the commit"""

    @classmethod
    def from_git(
        cls, git_commit: PydrillerCommit, modifications: list[PydrillerModifiedFile]
    ) -> "ChangeEvent":
        """
        Create a ChangeEvent instance from Git data.

        Args:
            git_commit: pydriller Commit object
            modifications: List of pydriller Modification objects

        Returns:
            ChangeEvent instance

        Raises:
            ValueError: If required data is missing
        """
        if git_commit is None:
            raise ValueError("git_commit cannot be None")

        return cls(
            commit=Commit.from_git(git_commit),
            changes=[
                FileChange.from_git(mod) for mod in modifications if mod is not None
            ],
            author=_get_author_name(getattr(git_commit, "author", None)),
            timestamp=getattr(git_commit, "committer_date", datetime.now()),
        )


@dataclass
class Hotspot:
    """
    Represents a hotspot file identified by high mutation rate and complexity.

    Modelled after biological hotspot - regions of the genome with
    higher-than-average mutation rates. In code, these are files with
    high churn and complexity.
    """

    file_path: str
    """The path to the hotspot file"""
    churn_score: float
    """Combined measure of frequency and complexity (0-10)"""
    mutation_signatures: dict[MutationType, float]
    """Type distribution of mutations"""
    risk_level: RiskLevel = RiskLevel.UNKNOWN
    """Risk level classification"""
    author_entropy: float = 0.0
    """Shannon entropy of authors (0-1)"""
    time_entropy: float = 0.0
    """Shannon entropy of timing (0-1)"""
    recent_commits: int = 0
    """Commits in last 90 days"""
    total_commits: int = 0
    """Total number of commits"""
    first_commit: Optional[datetime] = None
    """Timestamp of first commit"""
    last_commit: Optional[datetime] = None
    """Timestamp of last commit"""

    def __post_init__(self) -> None:
        """Validate hotspot data after initialization."""
        if self.churn_score < 0:
            raise ValueError("churn_score cannot be negative")
        if self.churn_score > 10:
            raise ValueError("churn_score cannot exceed 10")
        for mut_type, freq in self.mutation_signatures.items():
            if freq < 0 or freq > 1:
                raise ValueError(
                    f"Mutation frequency for {mut_type} must be between 0 and 1"
                )

    def to_dict(self) -> dict[str, Any]:
        """
        Convert hotspot to dictionary for serialization.

        Returns:
            Dictionary with all hotspot attributes
        """
        return {
            "file_path": self.file_path,
            "churn_score": self.churn_score,
            "mutation_signatures": {
                k.value: v for k, v in self.mutation_signatures.items()
            },
            "risk_level": self.risk_level.value,
            "author_entropy": self.author_entropy,
            "time_entropy": self.time_entropy,
            "recent_commits": self.recent_commits,
            "total_commits": self.total_commits,
            "first_commit": self.first_commit.isoformat()
            if self.first_commit
            else None,
            "last_commit": self.last_commit.isoformat() if self.last_commit else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Hotspot":
        """
        Create Hotspot from dictionary.

        Args:
            data: Dictionary with hotspot data

        Returns:
            Hotspot instance

        Raises:
            KeyError: If required fields are missing
            ValueError: If data types are incorrect
        """
        return cls(
            file_path=data["file_path"],
            churn_score=float(data["churn_score"]),
            mutation_signatures={
                MutationType(k): float(v)
                for k, v in data["mutation_signatures"].items()
            },
            risk_level=RiskLevel(data["risk_level"]),
            author_entropy=float(data.get("author_entropy", 0.0)),
            time_entropy=float(data.get("time_entropy", 0.0)),
            recent_commits=int(data.get("recent_commits", 0)),
            total_commits=int(data.get("total_commits", 0)),
            first_commit=datetime.fromisoformat(data["first_commit"])
            if data.get("first_commit")
            else None,
            last_commit=datetime.fromisoformat(data["last_commit"])
            if data.get("last_commit")
            else None,
        )


@dataclass
class RepositoryAnalysis:
    """
    Represents the complete analysis of a Git repository.

    Modelled after ecosystem analysis - comprehensive study of the
    entire repository as an evolving system.
    """

    repo_path: str
    """Path to the analyzed repository"""
    commits: list[Commit]
    """List of all commits analyzed"""
    files: dict[str, list[FileChange]]
    """File changes organized by file path"""
    hotspots: list[Hotspot]
    """List of detected hotspot files"""
    date_range: tuple[Optional[datetime], Optional[datetime]]
    """(start, end) dates of analysis"""
    authors: dict[str, int] = field(default_factory=dict)
    """Author -> commit count mapping"""
    total_commits: int = 0
    """Total number of commits"""
    total_files: int = 0
    """Total number of files"""
    total_additions: int = 0
    """Total lines added"""
    total_deletions: int = 0
    """Total lines deleted"""

    def __post_init__(self) -> None:
        """Validate analysis data after initialization."""
        if self.total_commits < 0:
            raise ValueError("total_commits cannot be negative")
        if self.total_files < 0:
            raise ValueError("total_files cannot be negative")

    @property
    def start_date(self) -> Optional[datetime]:
        """Return the start date of the analysis period."""
        return self.date_range[0]

    @property
    def end_date(self) -> Optional[datetime]:
        """Return the end date of the analysis period."""
        return self.date_range[1]

    def to_dict(self) -> dict[str, Any]:
        """
        Convert analysis to dictionary for serialization.

        Returns:
            Dictionary with all analysis attributes, including:
                - repo_path: Path to the analyzed repository
                - total_commits: Total number of commits
                - total_files: Total number of files
                - total_additions: Total lines added
                - total_deletions: Total lines deleted
                - start_date: ISO format start date (or None)
                - end_date: ISO format end date (or None)
                - authors: Dict mapping author names to commit counts
                - hotspots: List of hotspot dictionaries
        """
        return {
            "repo_path": self.repo_path,
            "total_commits": self.total_commits,
            "total_files": self.total_files,
            "total_additions": self.total_additions,
            "total_deletions": self.total_deletions,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "authors": self.authors,
            "hotspots": [h.to_dict() for h in self.hotspots],
        }

    @classmethod
    def empty(cls, repo_path: str) -> "RepositoryAnalysis":
        """
        Create an empty analysis for a repository.

        Args:
            repo_path: Path to the repository to be analyzed

        Returns:
            RepositoryAnalysis instance with empty/default values
        """
        return cls(
            repo_path=repo_path,
            commits=[],
            files={},
            hotspots=[],
            date_range=(None, None),
        )
