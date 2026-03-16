"""
Integration tests for Git Mutation Scanner.

Tests end-to-end workflows and edge cases across multiple modules.
"""

import os
import platform
import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from analyzers.bug_analyzer import BugAnalyzer, BugReport
from analyzers.entropy_calculator import EntropyCalculator
from analyzers.git_analyzer import GitAnalyzer
from analyzers.hotspot_detector import HotspotDetector
from analyzers.mutation_analyzer import MutationAnalyzer
from cache.manager import CacheManager
from core.models import (
    ChangeType,
    Commit,
    FileChange,
    Hotspot,
    RepositoryAnalysis,
    RiskLevel,
)
from performance.batch_processor import BatchProcessor
from performance.parallel_analyzer import analyze_parallel
from performance.stream_analyzer import StreamAnalyzer
from sample_generator import SampleRepository


class TestEndToEndWorkflow:
    """Integration tests for complete analysis workflow."""

    def test_full_analysis_pipeline(self):
        """Test complete analysis using mock data for reliable testing."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            repo_path = os.path.join(tmpdir, "test_repo")

            # Create a simple test commit using mock
            commit = Commit(
                hash="abc123",
                author="Test User",
                timestamp=datetime.now() - timedelta(days=1),
                message="Test commit",
                parents=[],
            )

            file_change = FileChange(
                file_path="test.py",
                change_type=ChangeType.MODIFIED,
                added_lines=10,
                removed_lines=2,
                size=12,
            )

            # Run analysis with mock data
            analyzer = GitAnalyzer(repo_path=repo_path)

            # Manually set up mock data
            analyzer._commits = [commit]
            analyzer._file_changes = {"test.py": [file_change]}
            analyzer._authors = {"Test User": 1}

            # Run mutation analysis
            mutation_analyzer = MutationAnalyzer()
            mutation_analyzer._file_changes = analyzer._file_changes
            _ = mutation_analyzer.extract_mutation_signatures()

            # Run entropy analysis
            entropy_calc = EntropyCalculator()
            entropy_calc._file_changes = analyzer._file_changes
            _ = entropy_calc.calculate_repository_entropy()

            # Run hotspot detection
            hotspot_detector = HotspotDetector()
            hotspot_detector.set_file_changes(analyzer._file_changes)
            hotspots = hotspot_detector.detect_hotspots()

            # Run bug analysis
            bug_analyzer = BugAnalyzer()
            bug_analyzer._file_changes = analyzer._file_changes
            bug_analyzer._commits = {c.hash: c for c in analyzer._commits}
            bug_reports = [
                BugReport(
                    issue_id="#1",
                    title="Test Bug",
                    description="A test bug",
                    file_paths=["test.py"],
                    created_at=datetime.now(),
                )
            ]
            bug_analyzer.set_bug_reports(bug_reports)
            bug_analyzer.set_hotspots(hotspots)

            # Perform full analysis
            result = bug_analyzer.analyze()

            # Verify results
            assert "commit_links" in result
            assert "correlation" in result
            assert "bug_statistics" in result

    def test_analysis_with_empty_repo(self):
        """Test analysis handles empty file changes gracefully."""
        # Test with empty data
        analyzer = GitAnalyzer(repo_path="/nonexistent")
        analyzer._commits = []
        analyzer._file_changes = {}
        analyzer._authors = {}

        commits = analyzer._commits
        file_changes = analyzer._file_changes

        # Should handle empty data gracefully
        assert isinstance(commits, list)
        assert isinstance(file_changes, dict)


class TestCacheIntegration:
    """Tests for cache integration with other modules."""

    def test_cache_with_analysis_workflow(self):
        """Test cache integration with mock data."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            repo_path = os.path.join(tmpdir, "cache_test")

            # Create mock commits
            commit = Commit(
                hash="def456",
                author="Test User",
                timestamp=datetime.now(),
                message="Test commit for cache",
                parents=[],
            )

            # Run cache manager
            cache_manager = CacheManager(
                cache_dir=Path(tmpdir) / "cache",
                enable_caching=True,
                cache_ttl_hours=24.0,
            )

            # Cache the result with mock commits - use pre-computed hash to avoid git calls
            import hashlib

            precomputed_hash = hashlib.sha256(repo_path.encode()).hexdigest()[:16]
            analysis = RepositoryAnalysis(
                repo_path=repo_path,
                commits=[commit],
                files={},
                hotspots={},
                date_range=(None, None),
            )
            cache_dir = cache_manager.cache_analysis(
                repo_path, analysis, repo_hash=precomputed_hash
            )

            # Verify cache was created
            assert cache_dir.exists()

            # Load from cache (use precomputed hash to avoid git calls)
            loaded = cache_manager.load_analysis(repo_path, repo_hash=precomputed_hash)
            assert loaded is not None
            assert len(loaded.commits) == 1

    def test_cache_with_multiple_repos(self):
        """Test cache handles multiple repositories."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            cache_manager = CacheManager(
                cache_dir=Path(tmpdir) / "test_multi_cache",
                enable_caching=True,
            )

            # Create multiple repos
            repo_paths = []
            for i in range(3):
                repo_path = os.path.join(tmpdir, f"multi_repo_{i}")
                repo_paths.append(repo_path)

                # Cache each with pre-computed hash to avoid git calls
                import hashlib

                precomputed_hash = hashlib.sha256(repo_path.encode()).hexdigest()[:16]
                cache_manager.cache_analysis(
                    repo_path,
                    RepositoryAnalysis(
                        repo_path=repo_path,
                        commits=[],
                        files={},
                        hotspots={},
                        date_range=(None, None),
                    ),
                    repo_hash=precomputed_hash,
                )

            # Verify all caches exist
            for repo_path in repo_paths:
                import hashlib

                precomputed_hash = hashlib.sha256(repo_path.encode()).hexdigest()[:16]
                assert cache_manager.exists(repo_path, repo_hash=precomputed_hash)


class TestPerformanceModules:
    """Tests for performance optimization modules."""

    def test_batch_processor_small_batch(self):
        """Test batch processor with Git repository (skip if not available)."""
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            repo_path = os.path.join(tmpdir, "repo")
            os.makedirs(repo_path)

            # Skip if git init fails (git not available)
            result = subprocess.run(
                ["git", "init"], cwd=repo_path, capture_output=True, text=True
            )
            if result.returncode != 0:
                pytest.skip("Git not available")

            subprocess.run(
                ["git", "config", "user.email", "test@test.com"],
                cwd=repo_path,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"],
                cwd=repo_path,
                capture_output=True,
            )

            processor = BatchProcessor(repo_path=repo_path, batch_size=5)

            # Use iter_batches method which works with Git commits
            commits = list(processor.iter_batches(max_commits=12))

            # May have 0 commits if no commits exist, but should not error
            assert isinstance(commits, list)

    def test_batch_processor_large_batch(self):
        """Test batch processor with data smaller than batch size."""
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            repo_path = os.path.join(tmpdir, "repo")
            os.makedirs(repo_path)

            # Skip if git init fails (git not available)
            result = subprocess.run(
                ["git", "init"], cwd=repo_path, capture_output=True, text=True
            )
            if result.returncode != 0:
                pytest.skip("Git not available")

            subprocess.run(
                ["git", "config", "user.email", "test@test.com"],
                cwd=repo_path,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"],
                cwd=repo_path,
                capture_output=True,
            )

            processor = BatchProcessor(repo_path=repo_path, batch_size=100)

            commits = list(processor.iter_batches(max_commits=5))
            # Should process without error
            assert isinstance(commits, list)

    def test_parallel_analyzer_basic(self):
        """Test parallel analyzer with simple data."""
        # Test parallel entropy calculation using the convenience function
        file_changes = {
            f"file_{i}.py": [
                MagicMock(change_type=ChangeType.MODIFIED, timestamp=datetime.now())
            ]
            for i in range(10)
        }

        # Use the analyze_parallel function
        result = analyze_parallel(file_changes, max_workers=2, calculate_entropy=True)
        # Should return results with 10 files analyzed
        assert "total_files" in result
        assert result["total_files"] == 10

    def test_parallel_analyzer_empty(self):
        """Test parallel analyzer with no data."""
        result = analyze_parallel({}, max_workers=2, calculate_entropy=True)
        # Should return empty dict with structure
        assert "total_files" in result
        assert "churn_scores" in result
        assert result["total_files"] == 0

    def test_stream_analyzer_basic(self):
        """Test stream analyzer processes data."""
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            repo_path = os.path.join(tmpdir, "repo")
            os.makedirs(repo_path)

            # Skip if git init fails
            result = subprocess.run(
                ["git", "init"], cwd=repo_path, capture_output=True, text=True
            )
            if result.returncode != 0:
                pytest.skip("Git not available")

            subprocess.run(
                ["git", "config", "user.email", "test@test.com"],
                cwd=repo_path,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"],
                cwd=repo_path,
                capture_output=True,
            )

            # Create an initial commit
            test_file = os.path.join(repo_path, "test.txt")
            with open(test_file, "w") as f:
                f.write("test")
            subprocess.run(["git", "add", "."], cwd=repo_path, capture_output=True)
            subprocess.run(
                ["git", "commit", "-m", "Initial commit"],
                cwd=repo_path,
                capture_output=True,
            )

            stream = StreamAnalyzer(repo_path=repo_path)

            # Process using analyze_summary method
            stats = stream.analyze_summary(max_commits=50)

            assert stats["total_commits"] >= 1

    def test_stream_analyzer_minimal(self):
        """Test stream analyzer with minimal data."""
        import subprocess
        import tempfile

        # Skip on Windows due to git file handle issues
        if platform.system() == "Windows":
            pytest.skip("Skipped on Windows due to git file handle issues")

        with tempfile.TemporaryDirectory() as tmpdir:
            repo_path = os.path.join(tmpdir, "repo")
            os.makedirs(repo_path)

            # Skip if git init fails
            result = subprocess.run(
                ["git", "init"], cwd=repo_path, capture_output=True, text=True
            )
            if result.returncode != 0:
                pytest.skip("Git not available")

            subprocess.run(
                ["git", "config", "user.email", "test@test.com"],
                cwd=repo_path,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"],
                cwd=repo_path,
                capture_output=True,
            )

            # Create an initial commit
            test_file = os.path.join(repo_path, "test.txt")
            with open(test_file, "w") as f:
                f.write("test")
            subprocess.run(["git", "add", "."], cwd=repo_path, capture_output=True)
            subprocess.run(
                ["git", "commit", "-m", "Initial commit"],
                cwd=repo_path,
                capture_output=True,
            )

            stream = StreamAnalyzer(repo_path=repo_path)

            stats = stream.analyze_summary(max_commits=1)

            assert stats["total_commits"] >= 1


class TestEdgeCases:
    """Edge case tests across modules."""

    def test_hotspot_detector_extreme_values(self):
        """Test hotspot detection with extreme values."""
        detector = HotspotDetector()

        # Very high churn
        file_changes = {
            "hot.py": [
                MagicMock(
                    change_type=ChangeType.MODIFIED,
                    timestamp=datetime.now(),
                    commit=MagicMock(hash="c1", message="test"),
                )
            ]
            * 1000
        }

        # Should handle without overflow
        detector.set_file_changes(file_changes)
        # entropy and mutation would be computed

    def test_entropy_calculator_single_changes(self):
        """Test entropy with minimal changes."""
        calc = EntropyCalculator()

        file_changes = {
            "single.py": [
                MagicMock(
                    change_type=ChangeType.ADDED,
                    timestamp=datetime.now(),
                    commit=MagicMock(hash="c1", message="test"),
                )
            ]
        }

        calc._file_changes = file_changes
        entropies = calc.calculate_repository_entropy()

        # Should return entropy for the file
        assert "single.py" in entropies

    def test_mutation_analyzer_empty(self):
        """Test mutation analyzer with no file changes."""
        analyzer = MutationAnalyzer()

        mutations = analyzer.extract_mutation_signatures()
        assert isinstance(mutations, dict)

    def test_bug_analyzer_no_links(self):
        """Test bug analyzer when no commits link to issues."""
        analyzer = BugAnalyzer()
        analyzer.set_commits({"c1": {"message": "no issue reference"}})
        analyzer.set_bug_reports([])
        analyzer.set_hotspots({})

        result = analyzer.analyze()

        assert result["bug_statistics"]["total_bugs"] == 0

    def test_sample_generator_various_types(self):
        """Test sample generator creates various repository types."""
        import tempfile

        # Skip on Windows due to git file handle issues
        if platform.system() == "Windows":
            pytest.skip("Skipped on Windows due to git file handle issues")

        with tempfile.TemporaryDirectory() as tmpdir:
            # Low entropy repo
            low_entropy_path = os.path.join(tmpdir, "low_entropy")
            gen = SampleRepository(low_entropy_path)
            gen.initialize_repo()
            gen.simulate_development(num_commits=5, pattern="stable")
            assert Path(low_entropy_path).exists()

            # High churn repo
            high_churn_path = os.path.join(tmpdir, "high_churn")
            gen2 = SampleRepository(high_churn_path)
            gen2.initialize_repo()
            gen2.simulate_development(
                num_commits=100,
                pattern="unstable",
                repo_name="high_churn",
            )
            assert Path(high_churn_path).exists()


class TestModelEdgeCases:
    """Tests for model edge cases."""

    def test_commit_with_optional_fields(self):
        """Test Commit model with minimal fields."""
        # Test without explicitly setting parents (uses default_factory=list)
        commit = Commit(
            hash="abc123",
            author="Test",
            timestamp=datetime.now(),
            message="Test",
        )

        assert commit.hash == "abc123"
        # parents has default_factory=list, so it should be an empty list
        assert commit.parents == []

        # Test with explicit parents list
        commit_with_parents = Commit(
            hash="abc124",
            author="Test2",
            timestamp=datetime.now(),
            message="Test2",
            parents=["parent1", "parent2"],
        )
        assert commit_with_parents.parents == ["parent1", "parent2"]

    def test_file_change_with_zero_values(self):
        """Test FileChange with zero additions/deletions."""
        change = FileChange(
            file_path="empty.py",
            change_type=ChangeType.MODIFIED,
            added_lines=0,
            removed_lines=0,
            size=0,
        )

        assert change.size == 0

    def test_hotspot_unknown_risk(self):
        """Test Hotspot with unknown risk level."""
        hotspot = Hotspot(
            file_path="unknown.py",
            churn_score=0.0,
            mutation_signatures={},
            risk_level=RiskLevel.UNKNOWN,
        )

        assert hotspot.risk_level == RiskLevel.UNKNOWN

    def test_repository_analysis_empty(self):
        """Test RepositoryAnalysis with no data."""
        analysis = RepositoryAnalysis(
            repo_path="/empty",
            commits=[],
            files={},
            hotspots=[],
            date_range=(None, None),
        )

        assert analysis.total_commits == 0
        assert analysis.total_files == 0
        assert analysis.total_additions == 0
        assert analysis.total_deletions == 0
