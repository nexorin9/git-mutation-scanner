"""
Tests for Mutation Spectrum Analyzer in Git Mutation Scanner.

Tests MutationAnalyzer class functionality including mutation signature
extraction, pattern detection, and frequency calculation.
"""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from analyzers.mutation_analyzer import (
    MutationAnalyzer,
    MutationSignature,
    analyze_mutation_spectrum,
)
from core.models import ChangeType, FileChange


class TestMutationSignature:
    """Tests for MutationSignature dataclass."""

    def test_create_signature(self):
        """Test creating a MutationSignature."""
        sig = MutationSignature(file_path="test.py")
        assert sig.file_path == "test.py"
        assert sig.total_mutations == 0

    def test_signature_with_counts(self):
        """Test MutationSignature with mutation counts."""
        sig = MutationSignature(
            file_path="test.py",
            insertion_count=5,
            deletion_count=3,
            substitution_count=10,
            total_mutations=18,
        )
        assert sig.total_mutations == 18
        assert sig.substitution_rate == 10 / 18
        assert sig.insertion_rate == 5 / 18
        assert sig.deletion_rate == 3 / 18

    def test_signature_empty_rates(self):
        """Test mutation rates for empty signature."""
        sig = MutationSignature(file_path="test.py")
        assert sig.substitution_rate == 0.0
        assert sig.insertion_rate == 0.0
        assert sig.deletion_rate == 0.0

    def test_signature_to_dict(self):
        """Test MutationSignature to_dict method."""
        sig = MutationSignature(
            file_path="test.py",
            insertion_count=5,
            deletion_count=3,
            substitution_count=10,
            total_mutations=18,
        )
        d = sig.to_dict()
        assert d["file_path"] == "test.py"
        assert d["total_mutations"] == 18
        assert d["substitution_rate"] == 10 / 18

    def test_signature_from_dict(self):
        """Test MutationSignature from_dict method."""
        data = {
            "file_path": "test.py",
            "insertion_count": 5,
            "deletion_count": 3,
            "substitution_count": 10,
            "duplication_count": 2,
            "renaming_count": 1,
            "total_mutations": 21,
        }
        sig = MutationSignature.from_dict(data)
        assert sig.file_path == "test.py"
        assert sig.insertion_count == 5
        assert sig.total_mutations == 21


class TestMutationAnalyzer:
    """Tests for MutationAnalyzer class."""

    def test_analyzer_initialization(self):
        """Test creating a MutationAnalyzer instance."""
        analyzer = MutationAnalyzer()
        assert analyzer.file_changes == {}
        assert len(analyzer._mutation_signatures) == 0
        assert len(analyzer._mutation_patterns) == 0

    def test_analyzer_with_file_changes(self):
        """Test MutationAnalyzer with initial file changes."""
        file_changes = {
            "test.py": [],
        }
        analyzer = MutationAnalyzer(file_changes)
        assert analyzer.file_changes == file_changes

    def test_set_file_changes(self):
        """Test set_file_changes method."""
        analyzer = MutationAnalyzer()
        file_changes = {"test.py": []}
        result = analyzer.set_file_changes(file_changes)
        assert result is analyzer  # For chaining
        assert analyzer.file_changes == file_changes

    def test_extract_mutation_signatures_empty(self):
        """Test extract_mutation_signatures with empty data."""
        analyzer = MutationAnalyzer()
        sigs = analyzer.extract_mutation_signatures()
        assert sigs == {}

    def test_extract_mutation_signatures_simple(self):
        """Test extract_mutation_signatures with simple data."""

        # Mock change objects
        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "test.py": [
                MockChange("added"),
                MockChange("added"),
                MockChange("modified"),
                MockChange("deleted"),
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        sigs = analyzer.extract_mutation_signatures()

        assert "test.py" in sigs
        assert sigs["test.py"].insertion_count == 2
        assert sigs["test.py"].substitution_count == 1
        assert sigs["test.py"].deletion_count == 1
        assert sigs["test.py"].total_mutations == 4

    def test_extract_mutation_signatures_from_models(self):
        """Test extract_mutation_signatures with FileChange objects."""
        file_changes = {
            "test.py": [
                FileChange("test.py", ChangeType.ADDED, 10, 0, 100),
                FileChange("test.py", ChangeType.MODIFIED, 5, 2, 103),
                FileChange("test.py", ChangeType.DELETED, 0, 50, 0),
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        sigs = analyzer.extract_mutation_signatures()

        assert sigs["test.py"].insertion_count == 1
        assert sigs["test.py"].substitution_count == 1
        assert sigs["test.py"].deletion_count == 1

    def test_extract_mutation_signatures_dict_data(self):
        """Test extract_mutation_signatures with dictionary data."""
        file_changes = {
            "test.py": [
                {"change_type": "added"},
                {"change_type": "modified"},
                {"change_type": "deleted"},
                {"change_type": "renamed"},
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        sigs = analyzer.extract_mutation_signatures()

        assert sigs["test.py"].insertion_count == 1
        assert sigs["test.py"].substitution_count == 1
        assert sigs["test.py"].deletion_count == 1
        assert sigs["test.py"].renaming_count == 1


class TestMutationFrequency:
    """Tests for mutation frequency calculation."""

    def test_calculate_mutation_frequency_empty(self):
        """Test calculate_mutation_frequency with no data."""
        analyzer = MutationAnalyzer()
        freq = analyzer.calculate_mutation_frequency()
        assert all(v == 0.0 for v in freq.values())

    def test_calculate_mutation_frequency_simple(self):
        """Test calculate_mutation_frequency with simple data."""

        # Mock change objects
        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "file1.py": [MockChange("added"), MockChange("added")],
            "file2.py": [MockChange("modified"), MockChange("modified")],
            "file3.py": [MockChange("deleted")],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        freq = analyzer.calculate_mutation_frequency()

        # 5 total: 2 insertion, 2 substitution, 1 deletion
        assert abs(freq["insertion"] - 2 / 5) < 0.01
        assert abs(freq["substitution"] - 2 / 5) < 0.01
        assert abs(freq["deletion"] - 1 / 5) < 0.01


class TestPatternDetection:
    """Tests for mutation pattern detection."""

    def test_detect_patterns_empty(self):
        """Test detect_mutation_patterns with no data."""
        analyzer = MutationAnalyzer()
        patterns = analyzer.detect_mutation_patterns()
        assert patterns == []

    def test_detect_frame_shift_pattern(self):
        """Test detection of frame_shift pattern."""

        # frame_shift: sequential modifications (>= 3 modifications, >= 4 total)
        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "unstable.py": [
                MockChange("modified"),
                MockChange("modified"),
                MockChange("modified"),
                MockChange("added"),  # 4 total, 3 modifications
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        patterns = analyzer.detect_mutation_patterns()

        frame_shift_patterns = [p for p in patterns if p.pattern_name == "frame_shift"]
        assert len(frame_shift_patterns) == 1
        assert frame_shift_patterns[0].file_path == "unstable.py"
        assert frame_shift_patterns[0].occurrences == 3

    def test_detect_nonsense_mutation_pattern(self):
        """Test detection of nonsense_mutation pattern."""

        # nonsense_mutation: high deletion rate (> 0.4)
        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "deprecated.py": [
                MockChange("deleted"),
                MockChange("deleted"),
                MockChange("deleted"),
                MockChange("added"),  # 3/4 = 0.75 deletions
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        patterns = analyzer.detect_mutation_patterns()

        nonsense_patterns = [
            p for p in patterns if p.pattern_name == "nonsense_mutation"
        ]
        assert len(nonsense_patterns) == 1

    def test_detect_gene_duplication_pattern(self):
        """Test detection of gene_duplication pattern."""

        # gene_duplication: >= 3 additions
        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "feature_rich.py": [
                MockChange("added"),
                MockChange("added"),
                MockChange("added"),
                MockChange("added"),
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        patterns = analyzer.detect_mutation_patterns()

        duplication_patterns = [
            p for p in patterns if p.pattern_name == "gene_duplication"
        ]
        assert len(duplication_patterns) == 1
        assert duplication_patterns[0].occurrences == 4

    def test_detect_operon_pattern(self):
        """Test detection of operon pattern."""

        # operon: >= 3 different change types
        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "mixed.py": [
                MockChange("added"),
                MockChange("modified"),
                MockChange("deleted"),
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        patterns = analyzer.detect_mutation_patterns()

        operon_patterns = [p for p in patterns if p.pattern_name == "operon"]
        assert len(operon_patterns) == 1
        assert operon_patterns[0].occurrences == 3

    def test_detect_point_mutation_pattern(self):
        """Test detection of point_mutation pattern."""

        # point_mutation: >= 2 modifications with <= 5 total
        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "cleanup.py": [
                MockChange("modified"),
                MockChange("modified"),
                MockChange("added"),  # 3 total, 2 modifications
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        patterns = analyzer.detect_mutation_patterns()

        point_patterns = [p for p in patterns if p.pattern_name == "point_mutation"]
        assert len(point_patterns) == 1

    def test_detect_patterns_multiple_files(self):
        """Test pattern detection across multiple files."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "unstable.py": [
                MockChange("modified"),
                MockChange("modified"),
                MockChange("modified"),
                MockChange("added"),
            ],
            "clean.py": [MockChange("added"), MockChange("added")],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        patterns = analyzer.detect_mutation_patterns()

        # Should find pattern in unstable.py but not clean.py
        unstable_patterns = [p for p in patterns if p.file_path == "unstable.py"]
        assert len(unstable_patterns) >= 1

        clean_patterns = [p for p in patterns if p.file_path == "clean.py"]
        assert len(clean_patterns) == 0


class TestHighMutationFiles:
    """Tests for high mutation file detection."""

    def test_get_high_mutation_files_empty(self):
        """Test get_high_mutation_files with no data."""
        analyzer = MutationAnalyzer()
        high_mut = analyzer.get_high_mutation_files(threshold=0.5)
        assert high_mut == []

    def test_get_high_mutation_files_simple(self):
        """Test get_high_mutation_files with simple data."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "stable.py": [
                MockChange("added"),  # 0% problematic
            ],
            "unstable.py": [
                MockChange("modified"),
                MockChange("modified"),
                MockChange("modified"),
                MockChange("deleted"),  # 100% problematic
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        high_mut = analyzer.get_high_mutation_files(threshold=0.5)

        assert "unstable.py" in high_mut
        assert "stable.py" not in high_mut


class TestMutationComplexity:
    """Tests for mutation complexity calculation."""

    def test_calculate_mutation_complexity_single_type(self):
        """Test complexity for file with single mutation type."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "added_only.py": [MockChange("added"), MockChange("added")],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        complexity = analyzer.calculate_mutation_complexity("added_only.py")

        # Only 1 out of 5 mutation types used
        assert complexity == 1 / 5

    def test_calculate_mutation_complexity_multiple_types(self):
        """Test complexity for file with multiple mutation types."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "mixed.py": [
                MockChange("added"),
                MockChange("modified"),
                MockChange("deleted"),
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        complexity = analyzer.calculate_mutation_complexity("mixed.py")

        # 3 out of 5 mutation types used
        assert complexity == 3 / 5

    def test_calculate_mutation_complexity_unknown_file(self):
        """Test complexity for unknown file."""
        analyzer = MutationAnalyzer()
        complexity = analyzer.calculate_mutation_complexity("unknown.py")
        assert complexity == 0.0


class TestMutationSpectrum:
    """Tests for mutation spectrum generation."""

    def test_generate_mutation_spectrum(self):
        """Test generate_mutation_spectrum method."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "test.py": [
                MockChange("added"),
                MockChange("modified"),
                MockChange("deleted"),
            ],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        analyzer.detect_mutation_patterns()

        spectrum = analyzer.generate_mutation_spectrum()

        assert "global_frequency" in spectrum
        assert "per_file_signatures" in spectrum
        assert "detected_patterns" in spectrum
        assert "test.py" in spectrum["per_file_signatures"]


class TestStatistics:
    """Tests for mutation statistics."""

    def test_get_statistics_empty(self):
        """Test get_statistics with no data."""
        analyzer = MutationAnalyzer()
        stats = analyzer.get_statistics()

        assert stats["total_files"] == 0
        assert stats["total_mutations"] == 0

    def test_get_statistics_simple(self):
        """Test get_statistics with simple data."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "file1.py": [MockChange("added")],
            "file2.py": [MockChange("modified")],
        }

        analyzer = MutationAnalyzer(file_changes)
        analyzer.extract_mutation_signatures()
        stats = analyzer.get_statistics()

        assert stats["total_files"] == 2
        assert stats["total_mutations"] == 2
        assert stats["avg_mutations_per_file"] == 1.0


class TestFullAnalysis:
    """Tests for full analysis workflow."""

    def test_analyze_method(self):
        """Test the complete analyze() method."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "test.py": [
                MockChange("added"),
                MockChange("modified"),
                MockChange("deleted"),
            ],
        }

        analyzer = MutationAnalyzer()
        result = analyzer.analyze(file_changes)

        assert "signatures" in result
        assert "patterns" in result
        assert "statistics" in result
        assert "spectrum" in result
        assert "test.py" in result["signatures"]


class TestConvenienceFunction:
    """Tests for the analyze_mutation_spectrum convenience function."""

    def test_analyze_mutation_spectrum_dict(self):
        """Test analyze_mutation_spectrum with dict format."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "test.py": [MockChange("added")],
        }

        result = analyze_mutation_spectrum(file_changes, output_format="dict")

        assert "signatures" in result
        assert "patterns" in result

    def test_analyze_mutation_spectrum_spectrum(self):
        """Test analyze_mutation_spectrum with spectrum format."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "test.py": [MockChange("added")],
        }

        result = analyze_mutation_spectrum(file_changes, output_format="spectrum")

        assert "global_frequency" in result
        assert "per_file_signatures" in result
        assert "detected_patterns" in result


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_single_change_file(self):
        """Test with a file having only one change."""

        class MockChange:
            def __init__(self, change_type):
                self.change_type = type("obj", (object,), {"value": change_type})()

        file_changes = {
            "new.py": [MockChange("added")],
        }

        analyzer = MutationAnalyzer(file_changes)
        sigs = analyzer.extract_mutation_signatures()

        assert sigs["new.py"].insertion_count == 1
        assert sigs["new.py"].total_mutations == 1

    def test_empty_file_changes(self):
        """Test with empty file changes dict."""
        analyzer = MutationAnalyzer({})
        sigs = analyzer.extract_mutation_signatures()
        assert sigs == {}

    def test_file_with_no_changes(self):
        """Test with file that has empty change list."""
        file_changes = {
            "empty.py": [],
        }

        analyzer = MutationAnalyzer(file_changes)
        sigs = analyzer.extract_mutation_signatures()

        assert "empty.py" in sigs
        assert sigs["empty.py"].total_mutations == 0
