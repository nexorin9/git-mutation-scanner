"""
Tests for Git repository analyzer in Git Mutation Scanner.

Tests GitAnalyzer class functionality including commit collection,
file change extraction, and author information gathering.
"""

import os
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestGitAnalyzer:
    """Tests for the GitAnalyzer class."""

    def test_analyzer_initialization(self):
        """Test creating a GitAnalyzer instance."""
        from analyzers.git_analyzer import GitAnalyzer

        analyzer = GitAnalyzer("/path/to/repo")
        assert analyzer.repo_path == os.path.abspath("/path/to/repo")
        assert analyzer.depth is None
        assert len(analyzer._commits) == 0
        assert len(analyzer._error_messages) == 0

    def test_analyzer_initialization_with_depth(self):
        """Test GitAnalyzer with depth limit."""
        from analyzers.git_analyzer import GitAnalyzer

        analyzer = GitAnalyzer("/path/to/repo", depth=100)
        assert analyzer.depth == 100

    def test_set_progress_callback(self):
        """Test setting progress callback."""
        from analyzers.git_analyzer import GitAnalyzer

        analyzer = GitAnalyzer("/path/to/repo")

        def mock_callback(current, total):
            pass

        analyzer.set_progress_callback(mock_callback)
        assert analyzer._progress_callback == mock_callback

    def test_get_errors_empty(self):
        """Test get_errors returns empty list for no errors."""
        from analyzers.git_analyzer import GitAnalyzer

        analyzer = GitAnalyzer("/path/to/repo")
        errors = analyzer.get_errors()
        assert errors == []

    def test_get_stats_before_analysis(self):
        """Test get_stats before any analysis."""
        from analyzers.git_analyzer import GitAnalyzer

        analyzer = GitAnalyzer("/path/to/repo")

        # Force stats calculation without triggering analyze
        stats = analyzer.get_stats()

        assert stats["total_commits"] == 0
        assert stats["total_files"] == 0
        assert stats["total_authors"] == 0

    def test_get_stats_returns_correct_keys(self):
        """Test get_stats returns all expected keys."""
        from analyzers.git_analyzer import GitAnalyzer

        analyzer = GitAnalyzer("/path/to/repo")
        stats = analyzer.get_stats()

        assert "total_commits" in stats
        assert "total_files" in stats
        assert "total_authors" in stats
        assert "avg_changes_per_commit" in stats
        assert "date_range" in stats
        assert "error_count" in stats


class TestGitAnalyzerWithMock:
    """Tests using mocks to avoid actual Git repositories."""

    @patch("analyzers.git_analyzer.Repository")
    def test_collect_commits_with_mock(self, mock_repo_class):
        """Test collect_commits with mocked pydriller."""
        from analyzers.git_analyzer import GitAnalyzer

        # Create mock repo
        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo

        # Create mock parent objects
        mock_parent = MagicMock()
        mock_parent.hash = "abc123"

        # Create mock commits
        mock_commit1 = MagicMock()
        mock_commit1.hash = "abc123"
        mock_commit1.author = MagicMock()
        mock_commit1.author.name = "John Doe"
        mock_commit1.committer_date = datetime(2024, 1, 15, 10, 0, 0)
        mock_commit1.msg = "Initial commit"
        mock_commit1.parents = []

        mock_commit2 = MagicMock()
        mock_commit2.hash = "def456"
        mock_commit2.author = MagicMock()
        mock_commit2.author.name = "Jane Smith"
        mock_commit2.committer_date = datetime(2024, 1, 16, 11, 0, 0)
        mock_commit2.msg = "Add feature"
        mock_commit2.parents = [mock_parent]

        mock_repo.traverse_commits.return_value = iter([mock_commit1, mock_commit2])

        analyzer = GitAnalyzer("/path/to/repo")
        commits = analyzer.collect_commits()

        assert len(commits) == 2
        assert commits[0].hash == "abc123"
        assert commits[0].author == "John Doe"
        assert commits[1].hash == "def456"
        assert commits[1].author == "Jane Smith"

        # Verify authors were counted
        assert analyzer._authors["John Doe"] == 1
        assert analyzer._authors["Jane Smith"] == 1

    @patch("analyzers.git_analyzer.Repository")
    def test_collect_file_changes_with_mock(self, mock_repo_class):
        """Test collect_file_changes with mocked pydriller."""
        from analyzers.git_analyzer import GitAnalyzer

        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo

        # Create mock commit with modifications
        mock_commit = MagicMock()
        mock_commit.hash = "abc123"
        mock_commit.author = MagicMock()
        mock_commit.author.name = "John Doe"
        mock_commit.committer_date = datetime(2024, 1, 15, 10, 0, 0)
        mock_commit.msg = "Test commit"
        mock_commit.parents = []

        mock_mod1 = MagicMock()
        mock_mod1.filename = "src/main.py"
        mock_mod1.new_path = "src/main.py"
        mock_mod1.old_path = "src/main.py"
        mock_mod1.change_type = "modify"
        mock_mod1.added_lines = 10
        mock_mod1.removed_lines = 3
        mock_mod1.source_code = "# content"
        mock_mod1.diff = "diff content"
        mock_mod1.similarity = 100

        mock_mod2 = MagicMock()
        mock_mod2.filename = "src/new_file.py"
        mock_mod2.new_path = "src/new_file.py"
        mock_mod2.old_path = None
        mock_mod2.change_type = "add"
        mock_mod2.added_lines = 50
        mock_mod2.removed_lines = 0
        mock_mod2.source_code = "# new file"
        mock_mod2.diff = ""
        mock_mod2.similarity = 100

        mock_commit.modified_files = [mock_mod1, mock_mod2]
        mock_repo.traverse_commits.return_value = iter([mock_commit])

        analyzer = GitAnalyzer("/path/to/repo")
        file_changes = analyzer.collect_file_changes()

        assert len(file_changes) == 2
        assert "src/main.py" in file_changes
        assert "src/new_file.py" in file_changes
        assert len(file_changes["src/main.py"]) == 1
        assert len(file_changes["src/new_file.py"]) == 1

    @patch("analyzers.git_analyzer.Repository")
    def test_analyze_method(self, mock_repo_class):
        """Test the complete analyze method."""
        from analyzers.git_analyzer import GitAnalyzer

        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo

        mock_commit = MagicMock()
        mock_commit.hash = "abc123"
        mock_commit.author = MagicMock()
        mock_commit.author.name = "Test Author"
        mock_commit.committer_date = datetime(2024, 1, 15, 10, 0, 0)
        mock_commit.msg = "Test"
        mock_commit.parents = []

        mock_mod = MagicMock()
        mock_mod.filename = "src/file.py"
        mock_mod.new_path = "src/file.py"
        mock_mod.old_path = "src/file.py"
        mock_mod.change_type = "modify"
        mock_mod.added_lines = 10
        mock_mod.removed_lines = 5
        mock_mod.source_code = "content"
        mock_mod.diff = ""
        mock_mod.similarity = 100

        mock_commit.modified_files = [mock_mod]
        # Use side_effect with list to return fresh iterator each time
        mock_repo.traverse_commits.return_value = [mock_commit]

        analyzer = GitAnalyzer("/path/to/repo")
        analysis = analyzer.analyze()

        assert analysis.repo_path == os.path.abspath("/path/to/repo")
        assert len(analysis.commits) == 1
        assert analysis.total_commits == 1
        assert "src/file.py" in analysis.files
        assert analysis.total_additions == 10
        assert analysis.total_deletions == 5

    @patch("analyzers.git_analyzer.Repository")
    def test_error_handling(self, mock_repo_class):
        """Test error handling during analysis."""
        from analyzers.git_analyzer import GitAnalyzer

        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo

        mock_commit = MagicMock()
        mock_commit.hash = "abc123"
        mock_commit.author = MagicMock()
        mock_commit.author.name = "John"
        mock_commit.committer_date = datetime(2024, 1, 15, 10, 0, 0)
        mock_commit.msg = "Good commit"
        mock_commit.parents = []

        mock_repo.traverse_commits.return_value = iter([mock_commit])

        analyzer = GitAnalyzer("/path/to/repo")
        commits = analyzer.collect_commits()

        assert len(commits) == 1
        assert len(analyzer._error_messages) == 0


class TestProgressCallback:
    """Tests for progress callback functionality."""

    @patch("analyzers.git_analyzer.Repository")
    def test_progress_callback_is_called(self, mock_repo_class):
        """Test that progress callback is invoked during analysis."""
        from analyzers.git_analyzer import GitAnalyzer

        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo

        mock_commit = MagicMock()
        mock_commit.hash = "abc123"
        mock_commit.author = MagicMock()
        mock_commit.author.name = "John Doe"
        mock_commit.committer_date = datetime(2024, 1, 15, 10, 0, 0)
        mock_commit.msg = "Test"
        mock_commit.parents = []

        mock_repo.traverse_commits.return_value = iter([mock_commit])

        progress_calls = []

        def callback(current, total):
            progress_calls.append((current, total))

        analyzer = GitAnalyzer("/path/to/repo")
        analyzer.set_progress_callback(callback)
        analyzer.collect_commits()

        # Progress should be called at least once
        assert len(progress_calls) >= 1
        assert progress_calls[0][0] == 1


class TestConvenienceFunctions:
    """Tests for convenience functions."""

    @patch("analyzers.git_analyzer.analyze_repository")
    def test_analyze_multiple_repos(self, mock_analyze):
        """Test analyze_multiple_repos function."""
        from analyzers.git_analyzer import analyze_multiple_repos

        mock_analyze.return_value = (MagicMock(), [])

        repos = ["/repo1", "/repo2"]
        results = analyze_multiple_repos(repos, max_workers=2)

        assert len(results) == 2
        assert "/repo1" in results
        assert "/repo2" in results


class TestGetFileHistory:
    """Tests for get_file_history method."""

    @patch("analyzers.git_analyzer.Repository")
    def test_get_file_history(self, mock_repo_class):
        """Test getting history for a specific file."""
        from analyzers.git_analyzer import GitAnalyzer

        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo

        mock_commit = MagicMock()
        mock_commit.hash = "abc123"
        mock_commit.author = MagicMock()
        mock_commit.author.name = "John"
        mock_commit.committer_date = datetime(2024, 1, 15, 10, 0, 0)
        mock_commit.msg = "Test"
        mock_commit.parents = []

        mock_mod = MagicMock()
        mock_mod.filename = "src/file.py"
        mock_mod.new_path = "src/file.py"
        mock_mod.old_path = "src/file.py"
        mock_mod.change_type = "modify"
        mock_mod.added_lines = 10
        mock_mod.removed_lines = 3
        mock_mod.source_code = "content"
        mock_mod.diff = ""
        mock_mod.similarity = 100

        mock_commit.modified_files = [mock_mod]
        mock_repo.traverse_commits.return_value = iter([mock_commit])

        analyzer = GitAnalyzer("/path/to/repo")
        analyzer.collect_file_changes()

        history = analyzer.get_file_history("src/file.py")

        assert len(history) == 1
        assert history[0].file_path == "src/file.py"
        assert history[0].change_type.value == "modified"


class TestGetFileChangeCounts:
    """Tests for get_file_change_counts method."""

    @patch("analyzers.git_analyzer.Repository")
    def test_get_file_change_counts(self, mock_repo_class):
        """Test getting change type counts per file."""
        from analyzers.git_analyzer import GitAnalyzer

        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo

        mock_commit = MagicMock()
        mock_commit.hash = "abc123"
        mock_commit.author = MagicMock()
        mock_commit.author.name = "John"
        mock_commit.committer_date = datetime(2024, 1, 15, 10, 0, 0)
        mock_commit.msg = "Test"
        mock_commit.parents = []

        # Multiple modifications of different types
        mock_mod1 = MagicMock()
        mock_mod1.filename = "src/file1.py"
        mock_mod1.new_path = "src/file1.py"
        mock_mod1.old_path = "src/file1.py"
        mock_mod1.change_type = "modify"
        mock_mod1.added_lines = 10
        mock_mod1.removed_lines = 3
        mock_mod1.source_code = "content"
        mock_mod1.diff = ""
        mock_mod1.similarity = 100

        mock_mod2 = MagicMock()
        mock_mod2.filename = "src/file2.py"
        mock_mod2.new_path = "src/file2.py"
        mock_mod2.old_path = None
        mock_mod2.change_type = "add"
        mock_mod2.added_lines = 50
        mock_mod2.removed_lines = 0
        mock_mod2.source_code = "new"
        mock_mod2.diff = ""
        mock_mod2.similarity = 100

        mock_commit.modified_files = [mock_mod1, mock_mod2]
        mock_repo.traverse_commits.return_value = iter([mock_commit])

        analyzer = GitAnalyzer("/path/to/repo")
        analyzer.collect_file_changes()

        counts = analyzer.get_file_change_counts()

        assert "src/file1.py" in counts
        assert "src/file2.py" in counts
        assert counts["src/file1.py"]["modified"] == 1
        assert counts["src/file2.py"]["added"] == 1
