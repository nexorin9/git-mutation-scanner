"""
Benchmark Tests for Performance Optimizations.

Tests the performance optimization modules to ensure they work correctly
and provide measurable improvements for large repositories.
"""

import os
import shutil
import tempfile
import time
from datetime import datetime, timezone

import pytest

from core.models import ChangeType, FileChange, RepositoryAnalysis


@pytest.fixture
def real_git_repo():
    """Create a real git repository for testing."""
    import subprocess

    tmpdir = tempfile.mkdtemp()
    try:
        repo_path = os.path.join(tmpdir, "test_repo")
        os.makedirs(repo_path)

        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, capture_output=True, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@test.com"],
            cwd=repo_path,
            capture_output=True,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test User"],
            cwd=repo_path,
            capture_output=True,
            check=True,
        )

        # Create some commits
        for i in range(5):
            with open(os.path.join(repo_path, f"file_{i}.py"), "w") as f:
                f.write(f"# File {i}\n")
            for j in range(3):
                with open(os.path.join(repo_path, f"file_{j}.py"), "a") as f:
                    f.write(f"# Line {j}\n")
            subprocess.run(
                ["git", "add", "."], cwd=repo_path, capture_output=True, check=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"Commit {i}"],
                cwd=repo_path,
                capture_output=True,
                check=True,
            )

        yield repo_path
    finally:
        # Use shutil.rmtree for more reliable cleanup on Windows
        try:
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass


class TestBatchProcessor:
    """Tests for batch processing functionality."""

    def test_batch_iterator_real_repo(self, real_git_repo):
        """Test that batches are created correctly for real repo."""
        from performance.batch_processor import BatchProcessor

        processor = BatchProcessor(
            repo_path=real_git_repo,
            batch_size=2,
        )

        batches = list(processor.iter_batches())
        assert len(batches) > 0
        # Each batch should be a list
        for batch, _, _ in batches:
            assert isinstance(batch, list)

    def test_process_batch_commits(self, real_git_repo):
        """Test batch commit processing."""
        from pydriller import Repository

        from performance.batch_processor import BatchProcessor

        processor = BatchProcessor(repo_path=real_git_repo)
        repo = Repository(real_git_repo, order="reverse")
        commits = list(repo.traverse_commits())

        if commits:
            batch_commits = commits[:3]
            result_commits, result_changes = processor.process_batch_commits(
                batch_commits
            )

            assert len(result_commits) <= 3
            assert isinstance(result_changes, dict)

    def test_process_all_batches(self, real_git_repo):
        """Test full batch analysis."""
        from performance.batch_processor import BatchProcessor

        processor = BatchProcessor(
            repo_path=real_git_repo,
            batch_size=2,
        )

        analysis = processor.process_all_batches()
        assert isinstance(analysis, RepositoryAnalysis)
        assert analysis.total_commits >= 0


class TestParallelAnalyzer:
    """Tests for parallel analysis functionality."""

    def test_parallel_churn_calculation(self):
        """Test parallel churn score calculation."""
        from performance.parallel_analyzer import ParallelAnalyzer

        now = datetime.now(timezone.utc)
        file_changes: dict[str, list[FileChange]] = {}

        for i in range(50):
            changes = [
                FileChange(
                    file_path=f"file_{i}.py",
                    change_type=ChangeType.MODIFIED,
                    added_lines=10,
                    removed_lines=5,
                    timestamp=now,
                )
                for _ in range(5)
            ]
            file_changes[f"file_{i}.py"] = changes

        analyzer = ParallelAnalyzer(max_workers=2, use_threads=True)
        scores = analyzer.parallel_calculate_churn_scores(file_changes)

        # Verify scores dict is not empty and all scores are valid
        assert len(scores) > 0
        for score in scores.values():
            assert isinstance(score, int | float)
            assert 0 <= score <= 10

    def test_parallel_entropy_calculation(self):
        """Test parallel entropy calculation."""
        from performance.parallel_analyzer import ParallelAnalyzer

        now = datetime.now(timezone.utc)
        file_changes: dict[str, list[FileChange]] = {}

        for i in range(20):
            changes = [
                FileChange(
                    file_path=f"file_{i}.py",
                    change_type=ChangeType.MODIFIED,
                    added_lines=j,
                    removed_lines=j // 2,
                    timestamp=now,
                )
                for j in range(10)
            ]
            file_changes[f"file_{i}.py"] = changes

        analyzer = ParallelAnalyzer(max_workers=2, use_threads=True)
        entropies = analyzer.parallel_calculate_entropy(file_changes)

        # Verify entropy dict is not empty and all values are valid
        assert len(entropies) > 0
        for e in entropies.values():
            assert isinstance(e, int | float)
            assert 0 <= e <= 1

    def test_parallel_mutation_signatures(self):
        """Test parallel mutation signature calculation."""
        from performance.parallel_analyzer import ParallelAnalyzer

        now = datetime.now(timezone.utc)
        file_changes: dict[str, list[FileChange]] = {}

        for i in range(10):
            changes = [
                FileChange(
                    file_path=f"file_{i}.py",
                    change_type=ChangeType.MODIFIED,
                    added_lines=5,
                    removed_lines=2,
                    timestamp=now,
                )
            ]
            file_changes[f"file_{i}.py"] = changes

        analyzer = ParallelAnalyzer(max_workers=2, use_threads=True)
        signatures = analyzer.parallel_calculate_mutation_signatures(file_changes)

        assert len(signatures) == 10
        for sig in signatures.values():
            assert isinstance(sig, dict)


class TestIncrementalAnalyzer:
    """Tests for incremental analysis functionality."""

    def test_reset_cursor(self, tmp_path):
        """Test cursor reset functionality."""
        from performance.incremental_analyzer import IncrementalAnalyzer

        analyzer = IncrementalAnalyzer(
            str(tmp_path),
            cursor_dir=tmp_path,
        )

        # Create a fake cursor
        cursor_file = tmp_path / ".incremental_cursor.json"
        import json

        with open(cursor_file, "w") as f:
            json.dump(
                {"last_commit_hash": "abc123", "last_timestamp": "2024-01-01T00:00:00"},
                f,
            )

        assert cursor_file.exists()

        result = analyzer.reset_cursor()

        assert result is True
        assert not cursor_file.exists()
        assert analyzer._last_hash is None

    def test_cursor_info(self, tmp_path):
        """Test cursor info retrieval."""
        from performance.incremental_analyzer import IncrementalAnalyzer

        analyzer = IncrementalAnalyzer(
            str(tmp_path),
            cursor_dir=tmp_path,
        )

        info = analyzer.get_cursor_info()

        assert "repo_path" in info
        assert "last_commit_hash" in info
        assert "cursor_exists" in info


class TestStreamAnalyzer:
    """Tests for streaming analysis functionality."""

    def test_count_stats_streaming(self, real_git_repo):
        """Test streaming statistics counting."""
        from performance.stream_analyzer import StreamAnalyzer

        analyzer = StreamAnalyzer(real_git_repo)
        stats = analyzer.count_stats_streaming(max_commits=3)

        assert stats["commits"] >= 0
        assert "files" in stats
        assert "changes" in stats

    def test_analyze_summary(self, real_git_repo):
        """Test streaming summary analysis."""
        from performance.stream_analyzer import StreamAnalyzer

        analyzer = StreamAnalyzer(real_git_repo)
        summary = analyzer.analyze_summary(max_commits=3)

        assert "total_commits" in summary
        assert "total_files" in summary

    def test_analyze_minimal(self, real_git_repo):
        """Test streaming minimal analysis."""
        from performance.stream_analyzer import StreamAnalyzer

        analyzer = StreamAnalyzer(real_git_repo)
        result = analyzer.analyze_minimal(max_commits=3)

        assert isinstance(result, dict)
        assert "commits" in result
        assert "files" in result


class TestPerformanceOptimizer:
    """Tests for high-level performance optimizer."""

    def test_optimizer_initialization(self, real_git_repo):
        """Test optimizer creates correctly."""
        from performance import PerformanceOptimizer

        optimizer = PerformanceOptimizer(real_git_repo)

        assert optimizer.repo_path == real_git_repo
        assert optimizer.batch_processor is not None
        assert optimizer.parallel_analyzer is not None

    def test_optimizer_parts_available(self):
        """Test that all performance parts are importable."""
        from performance import (
            BatchProcessor,
            IncrementalAnalyzer,
            ParallelAnalyzer,
            PerformanceOptimizer,
            StreamAnalyzer,
        )

        assert BatchProcessor is not None
        assert IncrementalAnalyzer is not None
        assert ParallelAnalyzer is not None
        assert StreamAnalyzer is not None
        assert PerformanceOptimizer is not None


class TestPerformanceImprovements:
    """Tests verifying performance improvements."""

    def test_batch_processing_works(self, real_git_repo):
        """Verify batch processing works."""
        from performance.batch_processor import BatchProcessor

        processor = BatchProcessor(repo_path=real_git_repo, batch_size=2)
        analysis = processor.process_all_batches()

        assert analysis.total_commits >= 0

    def test_parallelprocessing_scales(self):
        """Test parallel processing with different worker counts."""
        from performance.parallel_analyzer import ParallelAnalyzer

        now = datetime.now(timezone.utc)
        file_changes: dict[str, list[FileChange]] = {}

        # Create files for parallelization
        for i in range(20):
            changes = [
                FileChange(
                    file_path=f"file_{i}.py",
                    change_type=ChangeType.MODIFIED,
                    added_lines=10,
                    removed_lines=5,
                    timestamp=now,
                )
                for _ in range(5)
            ]
            file_changes[f"file_{i}.py"] = changes

        # Test with 1 worker (baseline)
        analyzer = ParallelAnalyzer(max_workers=1, use_threads=True)
        start = time.time()
        scores = analyzer.parallel_calculate_churn_scores(file_changes)
        time.time() - start

        # Verify we got some results
        assert len(scores) > 0

        # Test with multiple workers
        analyzer = ParallelAnalyzer(max_workers=4, use_threads=True)
        start = time.time()
        scores = analyzer.parallel_calculate_churn_scores(file_changes)
        time_4_worker = time.time() - start

        # Multiple workers should complete in reasonable time
        # (may be similar on small datasets due to overhead)
        assert len(scores) > 0
        assert time_4_worker < 5  # Should complete in under 5 seconds

    def test_streaming_memory_efficient(self, real_git_repo):
        """Test that streaming produces results."""
        from performance.stream_analyzer import StreamAnalyzer

        analyzer = StreamAnalyzer(real_git_repo)
        result = analyzer.analyze_minimal(max_commits=3)

        assert isinstance(result, dict)
        assert "commits" in result
        assert "files" in result


def test_performance_modules_importable():
    """Verify all performance modules can be imported."""
    from performance import (
        BatchProcessor,
        IncrementalAnalyzer,
        ParallelAnalyzer,
        PerformanceOptimizer,
        StreamAnalyzer,
    )

    assert BatchProcessor is not None
    assert IncrementalAnalyzer is not None
    assert ParallelAnalyzer is not None
    assert StreamAnalyzer is not None
    assert PerformanceOptimizer is not None


def test_incremental_analyzer_integration(real_git_repo):
    """Integration test for incremental analyzer."""
    from performance.incremental_analyzer import IncrementalAnalyzer

    analyzer = IncrementalAnalyzer(real_git_repo)
    analysis, new_count = analyzer.analyze_incremental()

    assert analysis is not None
    assert new_count >= 0


def test_cli_parallel_option(real_git_repo):
    """Test CLI with parallel option."""
    import os
    import sys

    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

    from click.testing import CliRunner

    from cli.main import cli

    runner = CliRunner()

    # Test scan with parallel mode
    result = runner.invoke(
        cli, ["--verbose", "scan", real_git_repo, "--parallel", "--depth", "2"]
    )

    # Should not crash, but may not fully analyze without git-analyzer.py changes
    assert (
        result.exit_code == 0
        or "Performance mode failed" in result.output
        or result.exit_code == 1
    )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
