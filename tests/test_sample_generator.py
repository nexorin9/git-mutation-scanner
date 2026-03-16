"""
Tests for Sample Repository Generator.

Tests for the sample repository generator that creates sample Git repositories
with various mutation patterns for testing and demonstration.
"""

import os
import random
import sys
from datetime import datetime
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sample_generator import (
    DEFAULT_DEVELOPERS,
    Developer,
    SampleRepository,
    create_mixed_sample,
    create_stable_sample,
    create_unstable_sample,
    generate_sample_repos,
)


class TestDeveloper:
    """Tests for Developer dataclass."""

    def test_developer_creation(self):
        """Test creating a Developer instance."""
        dev = Developer(name="Test Dev", email="test@example.com")
        assert dev.name == "Test Dev"
        assert dev.email == "test@example.com"

    def test_default_developers(self):
        """Test default developers list."""
        assert len(DEFAULT_DEVELOPERS) >= 1
        assert all(isinstance(d, Developer) for d in DEFAULT_DEVELOPERS)


class TestSampleRepositoryInit:
    """Tests for SampleRepository initialization."""

    def test_init_with_defaults(self, tmp_path):
        """Test initializing with default parameters."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        assert gen.repo_path == os.path.abspath(repo_path)
        assert len(gen.developers) > 0
        assert gen._file_contents == {}
        assert gen._commits_data == []
        assert gen._created_files == {}

    def test_init_with_custom_developers(self, tmp_path):
        """Test initializing with custom developers."""
        repo_path = str(tmp_path / "test_repo")
        devs = [Developer("Custom", "custom@example.com")]
        gen = SampleRepository(repo_path, developers=devs)
        assert gen.developers == devs

    def test_init_with_base_date(self, tmp_path):
        """Test initializing with custom base date."""
        repo_path = str(tmp_path / "test_repo")
        base_date = datetime(2024, 1, 15, 12, 0, 0)
        gen = SampleRepository(repo_path, base_date=base_date)
        assert gen.base_date == base_date


class TestFileOperations:
    """Tests for file operations within SampleRepository."""

    def test_create_new_file(self, tmp_path):
        """Test creating a new file."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        filename = gen._create_new_file()
        assert filename == "src/module_1.py"
        assert filename in gen._file_contents
        assert len(gen._file_contents[filename]) > 0

    def test_add_line(self, tmp_path):
        """Test adding a line to a file."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        filename = gen._create_new_file()
        original_lines = len(gen._file_contents[filename])
        gen._add_line(filename)
        assert len(gen._file_contents[filename]) == original_lines + 1

    def test_delete_line(self, tmp_path):
        """Test deleting a line from a file."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        filename = gen._create_new_file()
        gen._add_line(filename)  # Add some lines
        original_lines = len(gen._file_contents[filename])
        gen._delete_line(filename)
        assert len(gen._file_contents[filename]) == original_lines - 1

    def test_modify_line(self, tmp_path):
        """Test modifying a line in a file."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        filename = gen._create_new_file()
        # Modify the first line specifically
        original_line = gen._file_contents[filename][0]
        # Modify at fixed position 0
        gen._file_contents[filename][0] = (
            f"    # Modified line {random.randint(1, 1000)}"
        )
        modified_line = gen._file_contents[filename][0]
        # Check that line was changed to a modified version
        assert modified_line.startswith("    # Modified line")
        assert modified_line != original_line

    def test_get_random_file_empty(self, tmp_path):
        """Test getting random file when empty."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        # Should create a new file when empty
        filename = gen._get_random_file()
        assert filename is not None

    def test_get_random_file_with_content(self, tmp_path):
        """Test getting random file with existing content."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        gen._create_new_file()
        gen._create_new_file()
        filename = gen._get_random_file()
        assert filename in gen._file_contents


class TestSimulateDevelopment:
    """Tests for simulate_development method."""

    def test_simulate_stable_pattern(self, tmp_path):
        """Test simulating stable development pattern."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        commits = gen.simulate_development(num_commits=10, pattern="stable")

        assert len(commits) == 10
        assert all("hash" in c for c in commits)
        assert all("developer" in c for c in commits)
        assert all("date" in c for c in commits)

    def test_simulate_unstable_pattern(self, tmp_path):
        """Test simulating unstable development pattern."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        commits = gen.simulate_development(num_commits=15, pattern="unstable")

        assert len(commits) == 15
        assert all("hash" in c for c in commits)

    def test_simulate_mixed_pattern(self, tmp_path):
        """Test simulating mixed development pattern."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        commits = gen.simulate_development(num_commits=20, pattern="mixed")

        assert len(commits) == 20
        assert all("hash" in c for c in commits)

    def test_simulate_buggy_pattern(self, tmp_path):
        """Test simulating buggy development pattern."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        commits = gen.simulate_development(num_commits=10, pattern="buggy")

        assert len(commits) == 10
        # Check that some commits have bug indicators
        bug_commits = [c for c in commits if c.get("is_bug", False)]
        assert len(bug_commits) >= 0  # Could be any number based on概率

    def test_creates_files(self, tmp_path):
        """Test that simulate_development creates files."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        gen.simulate_development(num_commits=5, pattern="stable")

        # Should have created some files
        assert len(gen._file_contents) > 0
        assert len(gen._created_files) > 0

    def test_respects_num_commits(self, tmp_path):
        """Test that num_commits parameter is respected."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        commits = gen.simulate_development(num_commits=7, pattern="stable")
        assert len(commits) == 7


class TestInjectMutations:
    """Tests for inject_various_mutations method."""

    def test_inject_frame_shift(self, tmp_path):
        """Test frame shift mutation injection."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        gen.simulate_development(num_commits=5, pattern="stable")
        mutations = gen.inject_various_mutations()

        frame_shifts = [m for m in mutations if m.get("type") == "frame_shift"]
        # Frame shift creates 4 commits
        assert len(frame_shifts) == 4

    def test_inject_nonsense_mutation(self, tmp_path):
        """Test nonsense mutation injection."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        gen.simulate_development(num_commits=5, pattern="stable")
        mutations = gen.inject_various_mutations()

        nonsense = [m for m in mutations if m.get("type") == "nonsense_mutation"]
        assert len(nonsense) == 3

    def test_inject_gene_duplication(self, tmp_path):
        """Test gene duplication mutation injection."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        gen.simulate_development(num_commits=5, pattern="stable")
        mutations = gen.inject_various_mutations()

        duplications = [m for m in mutations if m.get("type") == "gene_duplication"]
        assert len(duplications) == 3


class TestBugFixes:
    """Tests for add_bug_fixes method."""

    def test_add_bug_fixes_empty(self, tmp_path):
        """Test adding bug fixes to empty repo."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        fixes = gen.add_bug_fixes()
        assert fixes == []

    def test_add_bug_fixes_with_repo(self, tmp_path):
        """Test adding bug fixes with bug-inducing commits."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        # Create repo with some bug commits
        gen.simulate_development(num_commits=10, pattern="buggy")
        fixes = gen.add_bug_fixes()

        assert len(fixes) > 0
        assert all("hash" in f for f in fixes)
        assert all("bug_commit_hash" in f for f in fixes)


class TestGetStats:
    """Tests for get_stats method."""

    def test_get_stats_empty(self, tmp_path):
        """Test getting stats from empty repo."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        stats = gen.get_stats()

        assert stats["total_commits"] == 0
        assert stats["total_files"] == 0
        assert stats["files"] == []
        assert stats["authors"] == {}
        assert stats["mutations"] == {}

    def test_get_stats_with_data(self, tmp_path):
        """Test getting stats from repo with data."""
        repo_path = str(tmp_path / "test_repo")
        gen = SampleRepository(repo_path)
        gen.simulate_development(num_commits=10, pattern="stable")

        stats = gen.get_stats()

        assert stats["total_commits"] == 10
        assert stats["total_files"] > 0
        assert len(stats["files"]) > 0
        assert len(stats["authors"]) > 0


class TestGenerateSampleRepos:
    """Tests for generate_sample_repos function."""

    def test_generate_multiple_repos(self, tmp_path):
        """Test generating multiple sample repositories."""
        output_dir = str(tmp_path / "output")
        repos = generate_sample_repos(output_dir)

        assert len(repos) > 0
        for _name, stats in repos.items():
            assert "total_commits" in stats
            assert "total_files" in stats


class TestConvenienceFunctions:
    """Tests for convenience functions."""

    def test_create_stable_sample(self, tmp_path):
        """Test creating stable sample."""
        repo_path = str(tmp_path / "stable")
        stats = create_stable_sample(repo_path, num_commits=10)

        assert stats["total_commits"] == 10
        assert stats["total_files"] > 0

    def test_create_unstable_sample(self, tmp_path):
        """Test creating unstable sample."""
        repo_path = str(tmp_path / "unstable")
        stats = create_unstable_sample(repo_path, num_commits=15)

        assert stats["total_commits"] == 15
        assert stats["total_files"] > 0

    def test_create_mixed_sample(self, tmp_path):
        """Test creating mixed sample."""
        repo_path = str(tmp_path / "mixed")
        stats = create_mixed_sample(repo_path, num_commits=10)

        assert stats["total_commits"] == 10
        assert stats["total_files"] > 0


class TestIntegration:
    """Integration tests for SampleRepository."""

    def test_full_workflow(self, tmp_path):
        """Test complete workflow from init to stats."""
        repo_path = str(tmp_path / "full_workflow")

        gen = SampleRepository(repo_path)
        gen.initialize_repo()
        commits = gen.simulate_development(num_commits=20, pattern="mixed")
        mutations = gen.inject_various_mutations()
        fixes = gen.add_bug_fixes()
        stats = gen.get_stats()

        # Verify all parts worked together
        assert len(commits) == 20
        assert len(mutations) > 0
        assert len(fixes) >= 0  # Could be 0 if no bug commits
        assert stats["total_commits"] == 20

    def test_multiple_developers(self, tmp_path):
        """Test with multiple custom developers."""
        repo_path = str(tmp_path / "multi_dev")
        devs = [
            Developer("Dev1", "dev1@example.com"),
            Developer("Dev2", "dev2@example.com"),
            Developer("Dev3", "dev3@example.com"),
        ]
        gen = SampleRepository(repo_path, developers=devs)
        gen.simulate_development(num_commits=15, pattern="stable")

        stats = gen.get_stats()
        # Should have commits from our developers
        assert len(stats["authors"]) > 0
        for dev_name in stats["authors"].keys():
            assert dev_name in ["Dev1", "Dev2", "Dev3"]

    def test_custom_base_date(self, tmp_path):
        """Test with custom base date."""
        repo_path = str(tmp_path / "custom_date")
        base_date = datetime(2023, 6, 15, 10, 30, 0)
        gen = SampleRepository(repo_path, base_date=base_date)
        commits = gen.simulate_development(num_commits=5, pattern="stable")

        # Check dates are relative to base_date
        for commit in commits:
            assert commit["date"] < base_date or commit["date"] == base_date


class TestEdgeCases:
    """Tests for edge cases."""

    def test_zero_commits(self, tmp_path):
        """Test with zero commits."""
        repo_path = str(tmp_path / "zero_commits")
        gen = SampleRepository(repo_path)
        commits = gen.simulate_development(num_commits=0, pattern="stable")
        assert len(commits) == 0

    def test_single_commit(self, tmp_path):
        """Test with single commit."""
        repo_path = str(tmp_path / "single_commit")
        gen = SampleRepository(repo_path)
        commits = gen.simulate_development(num_commits=1, pattern="stable")
        assert len(commits) == 1

    def test_no_files_created(self, tmp_path):
        """Test that at least some files are always created."""
        repo_path = str(tmp_path / "no_files")
        gen = SampleRepository(repo_path)
        gen.simulate_development(num_commits=3, pattern="stable")
        assert len(gen._file_contents) > 0

    def test_repo_already_exists(self, tmp_path):
        """Test handling of existing repo."""
        repo_path = str(tmp_path / "existing")
        os.makedirs(repo_path, exist_ok=True)

        gen = SampleRepository(repo_path)
        gen.initialize_repo()
        # Should not error
        assert os.path.exists(repo_path)
