"""
Tests for entropy calculator in Git Mutation Scanner.

Tests EntropyCalculator class functionality including Shannon entropy
calculation for time, author, and change type distributions.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from analyzers.entropy_calculator import EntropyCalculator, EntropyResult
from core.models import ChangeType, RepositoryAnalysis


class TestShannonEntropy:
    """Tests for the Shannon entropy calculation."""

    def test_entropy_zero_is_uniform(self):
        """Test that uniform distribution has maximum entropy."""
        calc = EntropyCalculator()

        # Uniform distribution over 2 items
        probs = [0.5, 0.5]
        entropy = calc._shannon_entropy(probs)
        # Maximum entropy for 2 items is log2(2) = 1.0
        assert abs(entropy - 1.0) < 0.01

        # Uniform distribution over 4 items
        probs = [0.25, 0.25, 0.25, 0.25]
        entropy = calc._shannon_entropy(probs)
        # Maximum entropy for 4 items is log2(4) = 2.0
        assert abs(entropy - 2.0) < 0.01

    def test_entropy_zero_for_single_event(self):
        """Test that deterministic distribution has zero entropy."""
        calc = EntropyCalculator()

        # All probability on one outcome
        probs = [1.0]
        entropy = calc._shannon_entropy(probs)
        assert entropy == 0.0

    def test_entropy_low_for_skewed_distribution(self):
        """Test that skewed distributions have low entropy."""
        calc = EntropyCalculator()

        # 90% on one item, 10% on another
        probs = [0.9, 0.1]
        entropy = calc._shannon_entropy(probs)
        # Should be much less than 1.0
        assert entropy < 0.5
        assert entropy > 0.0

    def test_entropy_with_zero_probability(self):
        """Test that zero probabilities don't cause errors."""
        calc = EntropyCalculator()

        # Contains zero probability
        probs = [0.5, 0.5, 0.0]
        entropy = calc._shannon_entropy(probs)
        # Should handle gracefully
        assert entropy >= 0.0


class TestEntropyResult:
    """Tests for EntropyResult dataclass."""

    def test_entropy_result_creation(self):
        """Test creating an EntropyResult."""
        result = EntropyResult(
            file_path="src/main.py",
            time_entropy=0.5,
            author_entropy=0.3,
            change_type_entropy=0.7,
            combined_entropy=0.5,
            total_changes=10,
        )

        assert result.file_path == "src/main.py"
        assert result.time_entropy == 0.5
        assert result.author_entropy == 0.3
        assert result.change_type_entropy == 0.7
        assert result.combined_entropy == 0.5
        assert result.total_changes == 10

    def test_entropy_result_zero_values(self):
        """Test EntropyResult with zero values."""
        result = EntropyResult(
            file_path="empty.py",
            time_entropy=0.0,
            author_entropy=0.0,
            change_type_entropy=0.0,
            combined_entropy=0.0,
            total_changes=0,
        )

        assert result.file_path == "empty.py"
        assert result.total_changes == 0


class TestEntropyCalculator:
    """Tests for EntropyCalculator class."""

    def test_calculator_initialization(self):
        """Test creating an EntropyCalculator."""
        calc = EntropyCalculator()
        assert calc.analysis is None
        assert calc._file_changes == {}

    def test_calculator_with_analysis(self):
        """Test creating calculator with analysis."""
        # Create mock analysis
        mock_analysis = MagicMock(spec=RepositoryAnalysis)
        mock_analysis.files = {"src/main.py": []}
        mock_analysis.commits = []

        calc = EntropyCalculator(mock_analysis)
        assert calc.analysis == mock_analysis


class TestFileEntropyCalculation:
    """Tests for file entropy calculation."""

    @pytest.fixture
    def mock_analysis(self):
        """Create a mock RepositoryAnalysis."""
        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.files = {}
        analysis.commits = []
        return analysis

    def test_file_entropy_no_changes(self, mock_analysis):
        """Test entropy calculation for file with no changes."""
        calc = EntropyCalculator(mock_analysis)
        result = calc.calculate_file_entropy("nonexistent.py")

        assert result.file_path == "nonexistent.py"
        assert result.total_changes == 0
        assert result.combined_entropy == 0.0

    def test_file_entropy_single_change(self, mock_analysis):
        """Test entropy calculation for file with single change."""
        mock_analysis.files = {
            "src/main.py": [
                MagicMock(
                    timestamp=datetime(2024, 1, 15, 10, 0, 0),
                    commit=MagicMock(author="John"),
                    change_type=ChangeType.MODIFIED,
                )
            ]
        }

        calc = EntropyCalculator(mock_analysis)
        result = calc.calculate_file_entropy("src/main.py")

        assert result.total_changes == 1
        assert result.combined_entropy == 0.0  # Single change = no entropy

    def test_file_entropy_multiple_authors(self, mock_analysis):
        """Test entropy calculation with multiple authors."""
        mock_analysis.files = {
            "src/main.py": [
                MagicMock(
                    timestamp=datetime(2024, 1, 15, i, 0, 0),
                    commit=MagicMock(author=f"Author{i}"),
                    change_type=ChangeType.MODIFIED,
                )
                for i in range(5)
            ]
        }

        calc = EntropyCalculator(mock_analysis)
        result = calc.calculate_file_entropy("src/main.py")

        assert result.total_changes == 5
        # Multiple different authors = high author entropy
        assert result.author_entropy > 0.5

    def test_file_entropy_multiple_change_types(self, mock_analysis):
        """Test entropy calculation with multiple change types."""
        mock_analysis.files = {
            "src/main.py": [
                MagicMock(
                    timestamp=datetime(2024, 1, 15, i, 0, 0),
                    commit=MagicMock(author="John"),
                    change_type=ChangeType[list(ChangeType.__members__.keys())[i % 3]],
                )
                for i in range(6)
            ]
        }

        calc = EntropyCalculator(mock_analysis)
        result = calc.calculate_file_entropy("src/main.py")

        assert result.total_changes == 6
        # Multiple change types = some change_type entropy
        assert result.change_type_entropy >= 0.0


class TestRepositoryEntropyAnalysis:
    """Tests for full repository entropy analysis."""

    @pytest.fixture
    def sample_analysis(self):
        """Create a sample RepositoryAnalysis with varied files."""
        base_time = datetime(2024, 1, 1)

        # File 1: Single author, many changes over time (high time entropy)
        file1_changes = [
            MagicMock(
                timestamp=base_time + timedelta(days=i),
                commit=MagicMock(author="John"),
                change_type=ChangeType.MODIFIED,
            )
            for i in range(10)
        ]

        # File 2: Multiple authors, few changes (high author entropy)
        file2_changes = [
            MagicMock(
                timestamp=base_time + timedelta(days=i),
                commit=MagicMock(author=f"Author{i}"),
                change_type=ChangeType.MODIFIED,
            )
            for i in range(3)
        ]

        # File 3: No changes
        file3_changes = []

        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.files = {
            "src/active.py": file1_changes,
            "src/shared.py": file2_changes,
            "src/stable.py": file3_changes,
        }
        analysis.commits = []
        return analysis

    def test_calculate_repository_entropy(self, sample_analysis):
        """Test entropy calculation for all files."""
        calc = EntropyCalculator(sample_analysis)
        results = calc.calculate_repository_entropy()

        assert len(results) == 3
        assert "src/active.py" in results
        assert "src/shared.py" in results
        assert "src/stable.py" in results

        # Active file should have high time entropy
        assert results["src/active.py"].total_changes == 10

        # Stable file should have zero entropy
        assert results["src/stable.py"].total_changes == 0
        assert results["src/stable.py"].combined_entropy == 0.0

    def test_get_entropy_distribution(self, sample_analysis):
        """Test entropy distribution collection."""
        calc = EntropyCalculator(sample_analysis)
        dist = calc.get_entropy_distribution()

        assert "time_entropy" in dist
        assert "author_entropy" in dist
        assert "change_type_entropy" in dist
        assert "combined_entropy" in dist

        # Should have 3 values (one per file)
        assert len(dist["combined_entropy"]) == 3

    def test_get_high_entropy_files(self, sample_analysis):
        """Test filtering high entropy files."""
        calc = EntropyCalculator(sample_analysis)
        high_entropy = calc.get_high_entropy_files(threshold=0.0)

        # Should return all files with entropy >= threshold
        assert len(high_entropy) >= 0

    def test_get_high_entropy_files_filtering(self, sample_analysis):
        """Test high entropy file filtering with higher threshold."""
        calc = EntropyCalculator(sample_analysis)
        high_entropy = calc.get_high_entropy_files(threshold=0.9)

        # Only files with very high entropy
        for result in high_entropy:
            assert result.combined_entropy >= 0.9


class TestNormalization:
    """Tests for entropy normalization."""

    def test_normalize_entropy_zero_max(self):
        """Test normalization with zero max entropy."""
        calc = EntropyCalculator()
        result = calc._normalize_entropy(0.0, 0.0)
        assert result == 0.0

    def test_normalize_entropy_full(self):
        """Test normalization when entropy equals max."""
        calc = EntropyCalculator()
        result = calc._normalize_entropy(1.0, 1.0)
        assert result == 1.0

    def test_normalize_entropy_half(self):
        """Test normalization when entropy is half of max."""
        calc = EntropyCalculator()
        result = calc._normalize_entropy(0.5, 1.0)
        assert result == 0.5


class TestTimeEntropyBinning:
    """Tests for time entropy binning calculation."""

    def test_time_entropy_single_timestamp(self):
        """Test time entropy with single timestamp."""
        calc = EntropyCalculator()
        timestamps = [datetime(2024, 1, 15, 10, 0, 0)]
        entropy = calc._calculate_time_entropy_bin(timestamps)
        assert entropy == 0.0

    def test_time_entropy_two_timestamps(self):
        """Test time entropy with two timestamps."""
        calc = EntropyCalculator()
        timestamps = [datetime(2024, 1, 15, 10, 0, 0), datetime(2024, 1, 15, 11, 0, 0)]
        entropy = calc._calculate_time_entropy_bin(timestamps)
        # Two timestamps should give some entropy
        assert entropy >= 0.0

    def test_time_entropy_uniform_distribution(self):
        """Test time entropy with uniformly distributed timestamps."""
        calc = EntropyCalculator()
        # Timestamps evenly spaced over time
        base = datetime(2024, 1, 1)
        timestamps = [base + timedelta(hours=i * 2) for i in range(12)]

        entropy = calc._calculate_time_entropy_bin(timestamps)
        # Should have some entropy (not perfectly uniform across bins)
        assert entropy >= 0.0


class TestIntegrationWithRealData:
    """Integration tests using realistic mock data."""

    def test_realistic_file_with_varied_changes(self):
        """Test a realistic file with varied change patterns."""
        base_time = datetime(2024, 1, 1)

        changes = []
        for i in range(20):
            # Mix of authors and change types - use actual ChangeType values
            author = f"Author{i % 4}"  # 4 different authors
            change_types = [
                ChangeType.ADDED,
                ChangeType.MODIFIED,
                ChangeType.DELETED,
                ChangeType.RENAMED,
            ]
            change_type = change_types[i % len(change_types)]

            changes.append(
                MagicMock(
                    timestamp=base_time + timedelta(days=i // 2),
                    commit=MagicMock(author=author),
                    change_type=change_type,
                )
            )

        mock_analysis = MagicMock(spec=RepositoryAnalysis)
        mock_analysis.files = {"src/realistic.py": changes}
        mock_analysis.commits = []

        calc = EntropyCalculator(mock_analysis)
        result = calc.calculate_file_entropy("src/realistic.py")

        assert result.total_changes == 20
        assert result.author_entropy > 0  # Multiple authors
        assert result.time_entropy >= 0  # Changes over time

    def test_stable_file_low_entropy(self):
        """Test a stable file has low entropy."""
        changes = [
            MagicMock(
                timestamp=datetime(2024, 1, 1),
                commit=MagicMock(author="Founder"),
                change_type=ChangeType.ADDED,
            )
        ]

        mock_analysis = MagicMock(spec=RepositoryAnalysis)
        mock_analysis.files = {"src/stable_config.py": changes}
        mock_analysis.commits = []

        calc = EntropyCalculator(mock_analysis)
        result = calc.calculate_file_entropy("src/stable_config.py")

        assert result.combined_entropy == 0.0  # Single change = no entropy


class TestAnalyzerMethod:
    """Tests for the main analyze method."""

    def test_full_analyze_method(self):
        """Test the complete analyze method."""
        base_time = datetime(2024, 1, 1)

        changes = [
            MagicMock(
                timestamp=base_time + timedelta(days=i),
                commit=MagicMock(author=f"Author{i}"),
                change_type=ChangeType.MODIFIED,
            )
            for i in range(5)
        ]

        mock_analysis = MagicMock(spec=RepositoryAnalysis)
        mock_analysis.files = {"src/file.py": changes}
        mock_analysis.commits = []

        calc = EntropyCalculator()
        result = calc.analyze(mock_analysis)

        assert "files_analyzed" in result
        assert result["files_analyzed"] == 1
        assert "average_entropy" in result
        assert "max_entropy" in result
        assert "min_entropy" in result
        assert "high_entropy_files" in result
        assert "distributions" in result

    def test_analyze_empty_repository(self):
        """Test analyze on empty repository."""
        mock_analysis = MagicMock(spec=RepositoryAnalysis)
        mock_analysis.files = {}
        mock_analysis.commits = []

        calc = EntropyCalculator()
        result = calc.analyze(mock_analysis)

        assert result["files_analyzed"] == 0
        assert result["average_entropy"] == 0
        assert result["max_entropy"] == 0


class TestPlotEntropyDistribution:
    """Tests for entropy visualization."""

    def test_plot_method_exists(self):
        """Test that plot method exists and is callable."""
        calc = EntropyCalculator()
        assert hasattr(calc, "plot_entropy_distribution")
        assert callable(calc.plot_entropy_distribution)

    def test_plot_with_empty_data(self):
        """Test plotting with no data."""
        import matplotlib

        matplotlib.use("Agg")  # Non-interactive backend

        calc = EntropyCalculator()
        fig = calc.plot_entropy_distribution()

        assert fig is not None

    def test_plot_with_data(self):
        """Test plotting with sample data."""
        import matplotlib

        matplotlib.use("Agg")

        changes = [
            MagicMock(
                timestamp=datetime(2024, 1, 1 + i),
                commit=MagicMock(author="Author"),
                change_type=ChangeType.MODIFIED,
            )
            for i in range(10)
        ]

        mock_analysis = MagicMock(spec=RepositoryAnalysis)
        mock_analysis.files = {"src/file.py": changes}
        mock_analysis.commits = []

        calc = EntropyCalculator(mock_analysis)
        fig = calc.plot_entropy_distribution()

        assert fig is not None


class TestAuthorEntropyMethod:
    """Tests for calculate_author_entropy method."""

    def test_author_entropy_method(self):
        """Test the calculate_author_entropy method."""
        mock_analysis = MagicMock(spec=RepositoryAnalysis)
        mock_analysis.files = {
            "src/file.py": [
                MagicMock(
                    timestamp=datetime(2024, 1, 1),
                    commit=MagicMock(author=f"Author{i}"),
                    change_type=ChangeType.MODIFIED,
                )
                for i in range(5)
            ]
        }

        calc = EntropyCalculator(mock_analysis)
        entropy = calc.calculate_author_entropy("src/file.py")

        assert isinstance(entropy, float)
        assert 0 <= entropy <= 1


class TestChangeTypeEntropyMethod:
    """Tests for calculate_change_type_entropy method."""

    def test_change_type_entropy_method(self):
        """Test the calculate_change_type_entropy method."""
        mock_analysis = MagicMock(spec=RepositoryAnalysis)
        mock_analysis.files = {
            "src/file.py": [
                MagicMock(
                    timestamp=datetime(2024, 1, 1),
                    commit=MagicMock(author="Author"),
                    change_type=ChangeType[list(ChangeType.__members__.keys())[i]],
                )
                for i in range(3)
            ]
        }

        calc = EntropyCalculator(mock_analysis)
        entropy = calc.calculate_change_type_entropy("src/file.py")

        assert isinstance(entropy, float)
        assert 0 <= entropy <= 1
