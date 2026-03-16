"""
Tests for core data models in Git Mutation Scanner.

Tests Commit, FileChange, ChangeEvent, Hotspot, and RepositoryAnalysis models.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from core.models import (
    ChangeEvent,
    ChangeType,
    Commit,
    FileChange,
    Hotspot,
    MutationType,
    RepositoryAnalysis,
    RiskLevel,
)


class TestCommit:
    """Tests for the Commit model."""

    def test_commit_creation(self):
        """Test creating a Commit instance."""
        commit = Commit(
            hash="abc123",
            author="Test Author",
            timestamp=datetime.now(),
            message="Test commit",
            parents=["parent1", "parent2"],
        )

        assert commit.hash == "abc123"
        assert commit.author == "Test Author"
        assert commit.message == "Test commit"
        assert len(commit.parents) == 2

    def test_commit_from_git(self):
        """Test creating a Commit from a pydriller Commit object."""
        # Create mock pydriller Commit
        mock_git_commit = MagicMock()
        mock_git_commit.hash = "test_hash_123"
        mock_git_commit.author.name = "John Doe"
        mock_git_commit.committer_date = datetime(2024, 1, 15, 10, 30, 0)
        mock_git_commit.msg = "Fix bug in parser"
        mock_parent = MagicMock()
        mock_parent.hash = "parent_hash"
        mock_git_commit.parents = [mock_parent]

        commit = Commit.from_git(mock_git_commit)

        assert commit.hash == "test_hash_123"
        assert commit.author == "John Doe"
        assert commit.message == "Fix bug in parser"
        assert len(commit.parents) == 1
        assert commit.parents[0] == "parent_hash"


class TestFileChange:
    """Tests for the FileChange model."""

    def test_file_change_creation(self):
        """Test creating a FileChange instance."""
        change = FileChange(
            file_path="src/main.py",
            change_type=ChangeType.MODIFIED,
            added_lines=10,
            removed_lines=3,
            size=100,
        )

        assert change.file_path == "src/main.py"
        assert change.change_type == ChangeType.MODIFIED
        assert change.added_lines == 10
        assert change.removed_lines == 3
        assert change.net_lines == 7

    def test_file_change_delete_type(self):
        """Test FileChange with delete type."""
        change = FileChange(
            file_path="old_file.py",
            change_type=ChangeType.DELETED,
            added_lines=0,
            removed_lines=50,
            size=0,
        )

        assert change.change_type == ChangeType.DELETED
        assert change.net_lines == -50

    def test_file_change_from_git(self):
        """Test creating a FileChange from a pydriller Modification object."""
        mock_git_mod = MagicMock()
        mock_git_mod.filename = "src/new_file.py"
        mock_git_mod.new_path = "src/new_file.py"
        mock_git_mod.old_path = "src/old_file.py"
        mock_git_mod.change_type = "add"
        mock_git_mod.added_lines = 25
        mock_git_mod.removed_lines = 0
        mock_git_mod.source_code = "# New file content"
        mock_git_mod.diff = "diff --git a/old.py b/new.py"
        mock_git_mod.similarity = 100

        change = FileChange.from_git(mock_git_mod)

        assert change.file_path == "src/new_file.py"
        assert change.change_type == ChangeType.ADDED
        assert change.added_lines == 25
        assert change.removed_lines == 0
        assert change.similarity_score == 1.0


class TestChangeEvent:
    """Tests for the ChangeEvent model."""

    def test_change_event_creation(self):
        """Test creating a ChangeEvent instance."""
        commit = Commit(
            hash="abc123",
            author="Test Author",
            timestamp=datetime.now(),
            message="Test commit",
        )

        change = FileChange(
            file_path="src/main.py",
            change_type=ChangeType.MODIFIED,
            added_lines=10,
            removed_lines=3,
            size=100,
        )

        event = ChangeEvent(
            commit=commit,
            changes=[change],
            author="Test Author",
            timestamp=commit.timestamp,
        )

        assert event.commit == commit
        assert len(event.changes) == 1
        assert event.author == "Test Author"

    def test_change_event_from_git(self):
        """Test creating a ChangeEvent from Git data."""
        mock_git_commit = MagicMock()
        mock_git_commit.hash = "test_hash"
        mock_git_commit.author.name = "John Doe"
        mock_git_commit.committer_date = datetime(2024, 1, 15)

        mock_mod = MagicMock()
        mock_mod.filename = "src/file.py"
        mock_mod.new_path = "src/file.py"
        mock_mod.change_type = "modify"
        mock_mod.added_lines = 5
        mock_mod.removed_lines = 2

        event = ChangeEvent.from_git(mock_git_commit, [mock_mod])

        assert event.commit.hash == "test_hash"
        assert event.author == "John Doe"
        assert len(event.changes) == 1
        assert event.changes[0].file_path == "src/file.py"


class TestHotspot:
    """Tests for the Hotspot model."""

    def test_hotspot_creation(self):
        """Test creating a Hotspot instance."""
        hotspot = Hotspot(
            file_path="src/core/parser.py",
            churn_score=8.5,
            mutation_signatures={
                MutationType.INSERTION: 0.4,
                MutationType.DELETION: 0.3,
            },
            risk_level=RiskLevel.HIGH,
            author_entropy=1.5,
            time_entropy=2.0,
            recent_commits=15,
            total_commits=50,
            first_commit=datetime(2023, 1, 1),
            last_commit=datetime(2024, 1, 15),
        )

        assert hotspot.file_path == "src/core/parser.py"
        assert hotspot.churn_score == 8.5
        assert hotspot.risk_level == RiskLevel.HIGH

    def test_hotspot_to_dict(self):
        """Test serializing Hotspot to dictionary."""
        hotspot = Hotspot(
            file_path="src/file.py",
            churn_score=5.0,
            mutation_signatures={MutationType.SUBSTITUTION: 0.5},
            risk_level=RiskLevel.MEDIUM,
        )

        data = hotspot.to_dict()

        assert data["file_path"] == "src/file.py"
        assert data["churn_score"] == 5.0
        assert data["risk_level"] == "medium"
        assert "mutation_signatures" in data

    def test_hotspot_from_dict(self):
        """Test deserializing Hotspot from dictionary."""
        data = {
            "file_path": "src/model.py",
            "churn_score": 7.5,
            "mutation_signatures": {"insertion": 0.3, "deletion": 0.7},
            "risk_level": "critical",
            "author_entropy": 1.2,
            "time_entropy": 1.8,
            "recent_commits": 20,
            "total_commits": 100,
            "first_commit": "2023-01-01T00:00:00",
            "last_commit": "2024-01-15T00:00:00",
        }

        hotspot = Hotspot.from_dict(data)

        assert hotspot.file_path == "src/model.py"
        assert hotspot.churn_score == 7.5
        assert hotspot.risk_level == RiskLevel.CRITICAL
        assert hotspot.recent_commits == 20


class TestRepositoryAnalysis:
    """Tests for the RepositoryAnalysis model."""

    def test_analysis_creation(self):
        """Test creating a RepositoryAnalysis instance."""
        commit = Commit(
            hash="abc123",
            author="Author A",
            timestamp=datetime.now(),
            message="Test",
        )

        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[commit],
            files={"src/main.py": []},
            hotspots=[],
            date_range=(datetime.now() - timedelta(days=30), datetime.now()),
            authors={"Author A": 1},
            total_commits=1,
            total_files=1,
        )

        assert analysis.repo_path == "/path/to/repo"
        assert len(analysis.commits) == 1
        assert analysis.total_commits == 1
        assert analysis.authors["Author A"] == 1

    def test_empty_analysis(self):
        """Test creating an empty analysis."""
        analysis = RepositoryAnalysis.empty("/path/to/repo")

        assert analysis.repo_path == "/path/to/repo"
        assert len(analysis.commits) == 0
        assert len(analysis.hotspots) == 0
        assert analysis.start_date is None
        assert analysis.end_date is None

    def test_analysis_to_dict(self):
        """Test serializing RepositoryAnalysis to dictionary."""
        commit = Commit(
            hash="abc123",
            author="Author A",
            timestamp=datetime.now(),
            message="Test",
        )

        hotspot = Hotspot(
            file_path="src/file.py",
            churn_score=5.0,
            mutation_signatures={},
            risk_level=RiskLevel.LOW,
        )

        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[commit],
            files={},
            hotspots=[hotspot],
            date_range=(datetime.now() - timedelta(days=30), datetime.now()),
            total_commits=1,
            total_files=1,
        )

        data = analysis.to_dict()

        assert data["repo_path"] == "/path/to/repo"
        assert data["total_commits"] == 1
        assert "hotspots" in data
        assert len(data["hotspots"]) == 1
