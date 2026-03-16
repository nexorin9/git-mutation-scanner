"""
Tests for the Hotspot Detector module in Git Mutation Scanner.

Tests HotspotDetector class functionality including churn score calculation,
hotspot detection, and risk level classification.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from analyzers.hotspot_detector import ChurnConfig, HotspotDetector, detect_hotspots
from core.models import ChangeType, Hotspot, RiskLevel


class TestChurnScoreCalculation:
    """Tests for churn score calculation."""

    def test_calculate_churn_score_with_minimal_changes(self):
        """Test churn score calculation with minimal changes."""
        now = datetime.now()
        one_day = timedelta(days=1)

        changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(5)
        ]

        detector = HotspotDetector()
        detector.set_file_changes({"test.py": changes})

        score = detector.calculate_churn_score("test.py", now)
        assert score >= 0
        assert score <= 10

    def test_calculate_churn_score_high_churn_file(self):
        """Test churn score for a highly churned file."""
        now = datetime.now()
        one_day = timedelta(days=1)

        changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(20)
        ]

        detector = HotspotDetector()
        detector.set_file_changes({"frequent.py": changes})

        score = detector.calculate_churn_score("frequent.py", now)
        assert score > 5

    def test_calculate_churn_score_with_no_changes(self):
        """Test churn score for file with no changes."""
        detector = HotspotDetector()
        detector.set_file_changes({})

        score = detector.calculate_churn_score("nonexistent.py")
        assert score == 0

    def test_calculate_churn_score_with_few_changes(self):
        """Test churn score for file with fewer than minimum changes."""
        now = datetime.now()
        one_day = timedelta(days=1)

        changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(2)
        ]

        detector = HotspotDetector()
        detector.set_file_changes({"sparse.py": changes})

        score = detector.calculate_churn_score("sparse.py", now)
        assert score == 0


class TestHotspotDetection:
    """Tests for hotspot detection."""

    def test_detect_hotspots_returns_correct_files(self):
        """Test that detect_hotspots identifies hotspot files."""
        now = datetime.now()
        one_day = timedelta(days=1)

        high_churn_changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(10)
        ]

        low_churn_changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(2)
        ]

        file_changes = {
            "hot.py": high_churn_changes,
            "cold.py": low_churn_changes,
        }

        detector = HotspotDetector()
        detector.set_file_changes(file_changes)

        hotspots = detector.detect_hotspots(now)

        assert "hot.py" in hotspots
        assert "cold.py" not in hotspots

    def test_detect_hotspots_with_various_change_types(self):
        """Test hotspot detection with mixed change types."""
        now = datetime.now()
        one_day = timedelta(days=1)

        changes = [
            MagicMock(timestamp=now, change_type=ChangeType.ADDED),
            MagicMock(timestamp=now - one_day, change_type=ChangeType.MODIFIED),
            MagicMock(timestamp=now - 2 * one_day, change_type=ChangeType.DELETED),
            MagicMock(timestamp=now - 3 * one_day, change_type=ChangeType.MODIFIED),
        ]

        detector = HotspotDetector()
        detector.set_file_changes({"mixed.py": changes})

        hotspots = detector.detect_hotspots(now)

        assert "mixed.py" in hotspots
        assert hotspots["mixed.py"].total_commits == 4

    def test_hotspot_has_correct_risk_level(self):
        """Test that hotspots have correct risk levels."""
        now = datetime.now()
        one_day = timedelta(days=1)

        changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(30)
        ]

        detector = HotspotDetector()
        detector.set_file_changes({"very_hot.py": changes})

        hotspots = detector.detect_hotspots(now)

        assert "very_hot.py" in hotspots
        hotspot = hotspots["very_hot.py"]
        assert isinstance(hotspot.risk_level, RiskLevel)


class TestRiskLevelFiltering:
    """Tests for risk level filtering."""

    def test_get_high_risk_files(self):
        """Test filtering high risk files."""
        now = datetime.now()
        one_day = timedelta(days=1)

        file_changes = {}
        for name, count in [("low.py", 3), ("med.py", 8), ("high.py", 20)]:
            changes = [
                MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
                for i in range(count)
            ]
            file_changes[name] = changes

        detector = HotspotDetector()
        detector.set_file_changes(file_changes)
        detector.detect_hotspots(now)

        high_risk = detector.get_high_risk_files(RiskLevel.HIGH)

        for hotspot in high_risk:
            assert hotspot.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]


class TestAnalyzeMethod:
    """Tests for the analyze method."""

    def test_analyze_method_returns_complete_results(self):
        """Test the analyze method returns complete results."""
        now = datetime.now()
        one_day = timedelta(days=1)

        changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(10)
        ]

        file_changes = {"test.py": changes}

        detector = HotspotDetector()
        result = detector.analyze(file_changes, now)

        assert "summary" in result
        assert "hotspots" in result
        assert "total_files_analyzed" in result["summary"]
        assert "hotspots_found" in result["summary"]


class TestHotspotStatistics:
    """Tests for hotspot statistics calculation."""

    def test_hotspot_statistics(self):
        """Test hotspot statistics calculation."""
        now = datetime.now()
        one_day = timedelta(days=1)

        file_changes = {}
        for name, count in [("a.py", 5), ("b.py", 10), ("c.py", 15)]:
            changes = [
                MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
                for i in range(count)
            ]
            file_changes[name] = changes

        detector = HotspotDetector()
        detector.set_file_changes(file_changes)
        detector.detect_hotspots(now)

        stats = detector.get_hotspot_statistics()

        assert "total_hotspots" in stats
        assert "average_churn_score" in stats
        assert "hotspots_by_risk" in stats
        assert stats["total_hotspots"] > 0


class TestConvenienceFunction:
    """Tests for the module-level convenience function."""

    def test_convenience_function(self):
        """Test the module-level convenience function."""
        now = datetime.now()
        one_day = timedelta(days=1)

        changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(10)
        ]

        file_changes = {"test.py": changes}

        hotspots = detect_hotspots(file_changes)

        assert isinstance(hotspots, dict)


class TestTimeDecay:
    """Tests for time decay calculation."""

    def test_time_decay_weight(self):
        """Test time decay calculation."""
        now = datetime.now()
        one_day = timedelta(days=1)

        recent_timestamps = [now - i * one_day for i in range(5)]
        old_timestamps = [now - timedelta(days=90) - i * one_day for i in range(5)]

        detector = HotspotDetector()

        recent_weight = detector._calculate_time_decay_weight(recent_timestamps, now)
        old_weight = detector._calculate_time_decay_weight(old_timestamps, now)

        assert recent_weight > old_weight
        assert recent_weight > 0.5


class TestChurnConfig:
    """Tests for ChurnConfig."""

    def test_default_config(self):
        """Test default configuration values."""
        config = ChurnConfig()

        assert config.time_decay_half_life_days == 30.0
        assert config.min_changes_for_hotspot == 3
        assert config.entropy_threshold == 0.5
        assert config.mutation_threshold == 0.4

    def test_custom_config(self):
        """Test custom configuration values."""
        config = ChurnConfig(
            time_decay_half_life_days=7.0,
            min_changes_for_hotspot=5,
            entropy_threshold=0.7,
            mutation_threshold=0.6,
        )

        assert config.time_decay_half_life_days == 7.0
        assert config.min_changes_for_hotspot == 5
        assert config.entropy_threshold == 0.7
        assert config.mutation_threshold == 0.6


class TestHotspotToDict:
    """Tests for Hotspot serialization."""

    def test_hotspot_to_dict(self):
        """Test Hotspot to_dict method."""
        now = datetime.now()
        hotspot = Hotspot(
            file_path="test.py",
            churn_score=7.5,
            mutation_signatures={},
            risk_level=RiskLevel.HIGH,
            author_entropy=0.6,
            time_entropy=0.8,
            recent_commits=5,
            total_commits=15,
            first_commit=now - timedelta(days=100),
            last_commit=now,
        )

        result = hotspot.to_dict()

        assert result["file_path"] == "test.py"
        assert result["churn_score"] == 7.5
        assert result["risk_level"] == "high"
        assert result["author_entropy"] == 0.6
        assert result["time_entropy"] == 0.8

    def test_hotspot_from_dict(self):
        """Test Hotspot from_dict method."""
        now = datetime.now()
        original = Hotspot(
            file_path="test.py",
            churn_score=7.5,
            mutation_signatures={},
            risk_level=RiskLevel.HIGH,
            author_entropy=0.6,
            time_entropy=0.8,
            recent_commits=5,
            total_commits=15,
            first_commit=now - timedelta(days=100),
            last_commit=now,
        )

        dict_form = original.to_dict()
        restored = Hotspot.from_dict(dict_form)

        assert restored.file_path == original.file_path
        assert restored.churn_score == original.churn_score
        assert restored.risk_level == original.risk_level


class TestIntegration:
    """Integration tests for hotspot detection."""

    def test_full_workflow(self):
        """Test complete workflow from file changes to hotspot detection."""
        now = datetime.now()
        one_day = timedelta(days=1)

        # Create multiple files with different churn patterns
        file_changes = {
            "stable.py": [
                MagicMock(
                    timestamp=now - timedelta(days=100),
                    change_type=ChangeType.ADDED,
                    commit=MagicMock(author="John"),
                )
            ],
            "moderate.py": [
                MagicMock(
                    timestamp=now - i * one_day,
                    change_type=ChangeType.MODIFIED,
                    commit=MagicMock(author=f"Author{i}"),
                )
                for i in range(8)
            ],
            "volatile.py": [
                MagicMock(
                    timestamp=now - i * one_day,
                    change_type=list(ChangeType.__members__.values())[
                        i % len(ChangeType.__members__)
                    ],
                    commit=MagicMock(author=f"Author{i % 3}"),
                )
                for i in range(25)
            ],
        }

        detector = HotspotDetector()
        detector.set_file_changes(file_changes)

        # Run full analysis
        result = detector.analyze(file_changes, now)

        assert result["summary"]["total_files_analyzed"] == 3
        assert result["summary"]["hotspots_found"] > 0

        # Check hotspots have correct structure
        for _fp, hotspot_dict in result["hotspots"].items():
            assert "file_path" in hotspot_dict
            assert "churn_score" in hotspot_dict
            assert "risk_level" in hotspot_dict
            assert "total_commits" in hotspot_dict
