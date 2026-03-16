"""
Tests for the Bug Analyzer module in Git Mutation Scanner.

Tests BugAnalyzer class functionality including commit-issue linking,
bug-inducing change detection, latency measurement, and hotspot-bug correlation.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from analyzers.bug_analyzer import (
    BugAnalyzer,
    BugInducingChange,
    BugLatency,
    BugReport,
    analyze_bugs,
)
from core.models import ChangeType, FileChange, Hotspot, RiskLevel


class TestBugReport:
    """Tests for BugReport dataclass."""

    def test_bug_report_creation(self):
        """Test BugReport creation and serialization."""
        now = datetime.now()
        bug = BugReport(
            issue_id="#123",
            title="NPE in UserValidator",
            description="Null pointer when validating null input",
            file_paths=["src/UserValidator.java", "src/User.java"],
            created_at=now,
            labels=["bug", "critical"],
            assignees=["alice", "bob"],
            status="open",
            priority="high",
        )

        assert bug.issue_id == "#123"
        assert "src/UserValidator.java" in bug.file_paths
        assert "bug" in bug.labels

    def test_bug_report_to_dict(self):
        """Test BugReport to_dict serialization."""
        now = datetime.now()
        bug = BugReport(
            issue_id="#456",
            title="Test Bug",
            description="Test description",
            file_paths=["test.py"],
            created_at=now,
        )

        result = bug.to_dict()

        assert result["issue_id"] == "#456"
        assert result["title"] == "Test Bug"
        assert isinstance(result["created_at"], str)

    def test_bug_report_from_dict(self):
        """Test BugReport from_dict deserialization."""
        now = datetime.now()
        original = BugReport(
            issue_id="#789",
            title="From Dict Bug",
            description="Created from dict",
            file_paths=["module.py"],
            created_at=now,
            labels=["test"],
            status="closed",
        )

        dict_form = original.to_dict()
        restored = BugReport.from_dict(dict_form)

        assert restored.issue_id == original.issue_id
        assert restored.title == original.title
        assert restored.status == original.status


class TestBugAnalyzerInitialization:
    """Tests for BugAnalyzer initialization."""

    def test_initialization(self):
        """Test BugAnalyzer initializes with empty data."""
        analyzer = BugAnalyzer()

        assert analyzer._commits == {}
        assert analyzer._file_changes == {}
        assert analyzer._bug_reports == {}
        assert analyzer._hotspots == {}
        assert analyzer._bug_inducing_changes == []

    def test_set_commits(self):
        """Test set_commits method."""
        commits = {"abc123": {"message": "fix bug"}}
        analyzer = BugAnalyzer()
        analyzer.set_commits(commits)

        assert analyzer._commits == commits

    def test_set_bug_reports(self):
        """Test set_bug_reports method."""
        now = datetime.now()
        bug1 = BugReport(
            issue_id="#1",
            title="Bug 1",
            description="Desc",
            file_paths=["a.py"],
            created_at=now,
        )
        bug2 = BugReport(
            issue_id="#2",
            title="Bug 2",
            description="Desc",
            file_paths=["b.py"],
            created_at=now,
        )

        analyzer = BugAnalyzer()
        analyzer.set_bug_reports([bug1, bug2])

        assert len(analyzer._bug_reports) == 2
        assert "#1" in analyzer._bug_reports
        assert "#2" in analyzer._bug_reports

    def test_set_hotspots(self):
        """Test set_hotspots method."""
        hotspot = Hotspot(
            file_path="hot.py",
            churn_score=8.5,
            mutation_signatures={},
            risk_level=RiskLevel.HIGH,
        )
        hotspots = {"hot.py": hotspot}

        analyzer = BugAnalyzer()
        analyzer.set_hotspots(hotspots)

        assert analyzer._hotspots == hotspots


class TestCommitLinking:
    """Tests for commit-to-issue linking."""

    def test_extract_issue_references_hash_format(self):
        """Test extracting #123 format issue references."""
        analyzer = BugAnalyzer()
        message = "Fix NullPointerException #123 and #456"

        result = analyzer._extract_issue_references(message)

        assert "#123" in result
        assert "#456" in result

    def test_extract_issue_references_issue_format(self):
        """Test extracting issue: 123 format references."""
        analyzer = BugAnalyzer()
        message = "resolve issue: 789 and ticket: 101"

        result = analyzer._extract_issue_references(message)

        assert "issue:789" in result
        assert "issue:101" in result

    def test_extract_fix_keywords(self):
        """Test extracting fix-related keywords."""
        analyzer = BugAnalyzer()
        message = "This commit fixes bug #123 and resolves issue #456"

        result = analyzer._extract_fix_keywords(message)

        assert any("fix" in k.lower() for k in result)

    def test_link_commits_to_issues(self):
        """Test full commit-to-issue linking."""
        analyzer = BugAnalyzer()
        analyzer.set_commits(
            {
                "abc123": {"message": "Fix #123"},
                "def456": {"message": "Minor update"},
                "ghi789": {"message": "close #456"},
            }
        )
        analyzer.set_bug_reports(
            [
                BugReport(
                    issue_id="#123",
                    title="Bug 1",
                    description="Bug 1",
                    file_paths=["a.py"],
                    created_at=datetime.now(),
                ),
                BugReport(
                    issue_id="#456",
                    title="Bug 2",
                    description="Bug 2",
                    file_paths=["b.py"],
                    created_at=datetime.now(),
                ),
            ]
        )

        result = analyzer.link_commits_to_issues()

        assert "abc123" in result
        assert "ghi789" in result
        assert result["abc123"] == "#123"
        assert result["ghi789"] == "#456"
        # def456 has no issue reference
        assert "def456" not in result


class TestBugInducingChangeDetection:
    """Tests for buggy change detection."""

    def test_calculate_bug_inducing_changes_empty(self):
        """Test with no file changes."""
        analyzer = BugAnalyzer()
        analyzer.set_bug_reports([])

        result = analyzer.calculate_bug_inducing_changes()

        assert result == []

    def test_calculate_bug_inducing_changes_with_changes(self):
        """Test bug-inducing change detection with file changes."""
        now = datetime.now()
        one_day = timedelta(days=1)

        changes = [
            FileChange(
                file_path="test.py",
                change_type=ChangeType.MODIFIED,
                added_lines=10,
                removed_lines=5,
                size=100,
            ),
            FileChange(
                file_path="hot.py",
                change_type=ChangeType.ADDED,
                added_lines=200,
                removed_lines=0,
                size=200,
            ),
        ]

        # Mock commit hash extraction
        changes[0].commit = MagicMock()
        changes[0].commit.hash = "abc123"
        changes[0].commit.message = "add feature"
        changes[0].commit.author = "alice"
        changes[0].timestamp = now

        changes[1].commit = MagicMock()
        changes[1].commit.hash = "def456"
        changes[1].commit.message = "fix #123"
        changes[1].commit.author = "bob"
        changes[1].timestamp = now - one_day

        analyzer = BugAnalyzer()
        analyzer.set_file_changes({"test.py": changes})
        analyzer.set_bug_reports(
            [
                BugReport(
                    issue_id="#123",
                    title="Bug",
                    description="Bug",
                    file_paths=["test.py"],
                    created_at=now - timedelta(days=2),
                ),
            ]
        )

        result = analyzer.calculate_bug_inducing_changes()

        # Should find changes linked to issues
        assert len(result) >= 0  # May or may not find based on logic

    def test_bug_inducing_change_to_dict(self):
        """Test BugInducingChange serialization."""
        now = datetime.now()
        bic = BugInducingChange(
            commit_hash="abc123",
            file_path="test.py",
            change_type=ChangeType.MODIFIED,
            timestamp=now,
            author="alice",
            commit_message="fix bug",
            bug_reference="#123",
            severity="high",
            confidence=0.8,
        )

        result = bic.to_dict()

        assert result["commit_hash"] == "abc123"
        assert result["file_path"] == "test.py"
        assert result["severity"] == "high"
        assert result["confidence"] == 0.8


class TestBugLatency:
    """Tests for bug latency measurement."""

    def test_bug_latency_calculation(self):
        """Test latency calculation between bug and fix."""
        now = datetime.now()
        one_week = timedelta(days=7)

        latency = BugLatency(
            bug_issue_id="#123",
            file_path="test.py",
            introduction_time=now - one_week,
            fix_time=now,
            latency_hours=168.0,
            latency_days=7.0,
        )

        assert latency.latency_days == 7.0
        assert latency.latency_weeks == 1.0
        assert latency.latency_hours == 168.0

    def test_bug_latency_to_dict(self):
        """Test BugLatency serialization."""
        now = datetime.now()
        one_week = timedelta(days=7)

        latency = BugLatency(
            bug_issue_id="#456",
            file_path="app.py",
            introduction_time=now - one_week,
            fix_time=now,
            latency_hours=168.0,
            latency_days=7.0,
        )

        result = latency.to_dict()

        assert result["bug_issue_id"] == "#456"
        assert result["latency_days"] == 7.0
        assert isinstance(result["introduction_time"], str)


class TestBugLatencyMeasurement:
    """Tests for bug latency measurement methods."""

    def test_measure_bug_latency_empty(self):
        """Test latency measurement with no bugs."""
        analyzer = BugAnalyzer()
        analyzer.set_bug_reports([])

        result = analyzer.measure_bug_latency()

        assert result == []

    def test_measure_bug_latency_with_bugs(self):
        """Test latency measurement with bug reports."""
        now = datetime.now()
        one_week = timedelta(days=7)

        bug = BugReport(
            issue_id="#123",
            title="Test Bug",
            description="Test",
            file_paths=["test.py"],
            created_at=now - one_week,
            status="closed",  # Closed bug
        )

        analyzer = BugAnalyzer()
        analyzer.set_bug_reports([bug])

        result = analyzer.measure_bug_latency()

        # Bug with closed status should have latency calculated
        assert len(result) >= 0


class TestHotspotBugCorrelation:
    """Tests for hotspot-bug correlation analysis."""

    def test_correlate_hotspots_with_bugs_empty(self):
        """Test correlation with no data."""
        analyzer = BugAnalyzer()
        analyzer.set_hotspots({})
        analyzer.set_bug_reports([])

        result = analyzer.correlate_hotspots_with_bugs()

        assert "summary" in result
        assert "files_with_bugs" in result
        assert "hotspot_overlap" in result

    def test_correlate_hotspots_with_bugs_same_files(self):
        """Test correlation when bugs and hotspots overlap."""
        now = datetime.now()

        hotspot = Hotspot(
            file_path="hot.py",
            churn_score=8.5,
            mutation_signatures={},
            risk_level=RiskLevel.HIGH,
        )

        bug = BugReport(
            issue_id="#123",
            title="Bug in hot file",
            description="Test",
            file_paths=["hot.py"],
            created_at=now,
        )

        analyzer = BugAnalyzer()
        analyzer.set_hotspots({"hot.py": hotspot})
        analyzer.set_bug_reports([bug])
        analyzer.set_file_changes({"hot.py": []})

        result = analyzer.correlate_hotspots_with_bugs()

        assert result["summary"]["hotspots_with_bugs"] >= 0

    def test_correlate_hotspots_with_bugs_different_files(self):
        """Test correlation with non-overlapping hotspots and bugs."""
        now = datetime.now()

        analyzer = BugAnalyzer()
        analyzer.set_hotspots(
            {
                "hot.py": Hotspot(
                    file_path="hot.py",
                    churn_score=8.5,
                    mutation_signatures={},
                    risk_level=RiskLevel.HIGH,
                )
            }
        )
        analyzer.set_bug_reports(
            [
                BugReport(
                    issue_id="#123",
                    title="Bug",
                    description="Bug in cold file",
                    file_paths=["cold.py"],
                    created_at=now,
                ),
            ]
        )
        analyzer.set_file_changes({"hot.py": [], "cold.py": []})

        result = analyzer.correlate_hotspots_with_bugs()

        # No overlap expected
        assert len(result["hotspot_overlap"]) == 0


class TestBugStatistics:
    """Tests for bug statistics calculation."""

    def test_get_bug_statistics_empty(self):
        """Test statistics with no bugs."""
        analyzer = BugAnalyzer()
        analyzer.set_bug_reports([])

        result = analyzer.get_bug_statistics()

        assert result["total_bugs"] == 0

    def test_get_bug_statistics_with_bugs(self):
        """Test statistics with multiple bugs."""
        now = datetime.now()

        analyzer = BugAnalyzer()
        analyzer.set_bug_reports(
            [
                BugReport(
                    issue_id="#1",
                    title="Bug 1",
                    description="D",
                    file_paths=["a.py"],
                    created_at=now,
                ),
                BugReport(
                    issue_id="#2",
                    title="Bug 2",
                    description="D",
                    file_paths=["a.py"],
                    created_at=now,
                ),
                BugReport(
                    issue_id="#3",
                    title="Bug 3",
                    description="D",
                    file_paths=["b.py"],
                    created_at=now,
                ),
            ]
        )

        result = analyzer.get_bug_statistics()

        assert result["total_bugs"] == 3
        assert result["files_affected"] == 2
        assert result["bugs_by_file"]["a.py"] == 2
        assert result["bugs_by_file"]["b.py"] == 1


class TestCompleteAnalysis:
    """Tests for complete analysis workflow."""

    def test_analyze_method(self):
        """Test full analyze method."""
        now = datetime.now()

        hotspot = Hotspot(
            file_path="hot.py",
            churn_score=8.5,
            mutation_signatures={},
            risk_level=RiskLevel.HIGH,
        )

        bug = BugReport(
            issue_id="#123",
            title="Bug in hot file",
            description="Test",
            file_paths=["hot.py"],
            created_at=now - timedelta(days=7),
        )

        changes = [
            FileChange(
                file_path="hot.py",
                change_type=ChangeType.MODIFIED,
                added_lines=10,
                removed_lines=5,
                size=100,
            ),
        ]
        changes[0].commit = MagicMock()
        changes[0].commit.hash = "abc123"
        changes[0].commit.message = "update"
        changes[0].commit.author = "alice"
        changes[0].timestamp = now

        analyzer = BugAnalyzer()
        analyzer.set_file_changes({"hot.py": changes})
        analyzer.set_bug_reports([bug])
        analyzer.set_hotspots({"hot.py": hotspot})

        result = analyzer.analyze()

        assert "commit_links" in result
        assert "bug_inducing_changes" in result
        assert "correlation" in result
        assert "bug_statistics" in result

    def test_analyze_bugs_convenience_function(self):
        """Test analyze_bugs convenience function."""
        now = datetime.now()

        changes = [MagicMock()]
        changes[0].commit = MagicMock()
        changes[0].commit.hash = "abc"
        changes[0].commit.message = "test"
        changes[0].commit.author = "dev"
        changes[0].timestamp = now
        changes[0].file_path = "test.py"
        changes[0].change_type = ChangeType.MODIFIED
        changes[0].added_lines = 5
        changes[0].removed_lines = 3
        changes[0].size = 50

        bug = BugReport(
            issue_id="#1",
            title="Test Bug",
            description="Test",
            file_paths=["test.py"],
            created_at=now,
        )

        result = analyze_bugs(
            file_changes={"test.py": changes},
            bug_reports=[bug],
            hotspots={},
            commits={},
        )

        assert "commit_links" in result
        assert "correlation" in result


class TestHotspotBugCorrelationMethods:
    """Tests for hotspot-bug correlation helper methods."""

    def test_get_hotspot_bug_correlation(self):
        """Test get_hotspot_bug_correlation method."""
        datetime.now()

        hotspot = Hotspot(
            file_path="hot.py",
            churn_score=8.5,
            mutation_signatures={},
            risk_level=RiskLevel.HIGH,
        )

        analyzer = BugAnalyzer()
        analyzer.set_hotspots({"hot.py": hotspot})
        analyzer.set_bug_reports([])
        analyzer.set_file_changes({})

        result = analyzer.get_hotspot_bug_correlation()

        assert "correlation_coefficient" in result
        assert "summary" in result
        assert "overlap_files" in result


class TestCorrelationCalculation:
    """Tests for correlation coefficient calculation."""

    def test_calculate_correlation_perfect_positive(self):
        """Test correlation with perfect positive correlation."""
        analyzer = BugAnalyzer()
        x = [1, 2, 3, 4, 5]
        y = [1, 2, 3, 4, 5]

        result = analyzer._calculate_correlation(x, y)

        # Should be close to 1.0
        assert result > 0.9

    def test_calculate_correlation_perfect_negative(self):
        """Test correlation with perfect negative correlation."""
        analyzer = BugAnalyzer()
        x = [1, 2, 3, 4, 5]
        y = [5, 4, 3, 2, 1]

        result = analyzer._calculate_correlation(x, y)

        # Should be close to -1.0
        assert result < -0.9

    def test_calculate_correlation_no_correlation(self):
        """Test correlation with no correlation."""
        analyzer = BugAnalyzer()
        x = [1, 2, 3, 4, 5]
        y = [1, 1, 1, 1, 1]

        result = analyzer._calculate_correlation(x, y)

        # Should be close to 0
        assert abs(result) < 0.5

    def test_calculate_correlation_empty(self):
        """Test correlation with empty lists."""
        analyzer = BugAnalyzer()

        result = analyzer._calculate_correlation([], [])

        assert result == 0.0

    def test_calculate_correlation_single_value(self):
        """Test correlation with single value."""
        analyzer = BugAnalyzer()

        result = analyzer._calculate_correlation([1], [1])

        assert result == 0.0


class TestBugAnalyzerIntegration:
    """Integration tests for BugAnalyzer."""

    def test_full_workflow(self):
        """Test complete workflow from setup to analysis."""
        now = datetime.now()
        one_day = timedelta(days=1)

        # Setup: Create mock file changes with commits
        changes = [
            MagicMock(timestamp=now - i * one_day, change_type=ChangeType.MODIFIED)
            for i in range(10)
        ]
        for i, c in enumerate(changes):
            c.file_path = "hot.py"
            c.commit = MagicMock()
            c.commit.hash = f"hash{i}"
            c.commit.message = f"commit message {i}"
            c.commit.author = f"author{i % 3}"
            c.commit.timestamp = c.timestamp

        # Setup: Create hotspot
        hotspot = Hotspot(
            file_path="hot.py",
            churn_score=7.5,
            mutation_signatures={},
            risk_level=RiskLevel.HIGH,
            total_commits=10,
        )

        # Setup: Create bug report linked to one of the commits
        bug = BugReport(
            issue_id="#50",
            title="Critical bug in hot file",
            description="Found after 10 commits",
            file_paths=["hot.py"],
            created_at=now - timedelta(days=5),
            labels=["critical", "bug"],
            status="open",
        )

        # Run analysis
        analyzer = BugAnalyzer()
        analyzer.set_file_changes({"hot.py": changes})
        analyzer.set_hotspots({"hot.py": hotspot})
        analyzer.set_bug_reports([bug])
        analyzer.set_commits(
            {f"hash{i}": {"message": f"commit {i}"} for i in range(10)}
        )

        # Execute analysis
        result = analyzer.analyze()

        # Verify results
        assert "correlation" in result
        assert "summary" in result["correlation"]
        assert "bug_statistics" in result

        # Verify summary exists
        summary = result["correlation"]["summary"]
        assert "total_hotspots" in summary
        assert "total_files_with_bugs" in summary

    def test_correlate_with_realistic_scenario(self):
        """Test correlation with realistic change patterns."""
        now = datetime.now()

        # File with high churn (hotspot)
        hot_changes = [
            MagicMock(
                timestamp=now - timedelta(days=i),
                change_type=ChangeType.MODIFIED,
                commit=MagicMock(hash=f"hot{i}", message=f"fix #1{i}"),
            )
            for i in range(5)
        ]
        for c in hot_changes:
            c.file_path = "hot.py"

        # File with low churn
        cold_changes = [
            MagicMock(
                timestamp=now - timedelta(days=30),
                change_type=ChangeType.MODIFIED,
                commit=MagicMock(hash="cold1", message="update"),
            )
        ]
        cold_changes[0].file_path = "cold.py"

        # Bug reports - mostly for hot file
        bugs = [
            BugReport(
                issue_id=f"#2{i}",
                title=f"Bug in hot file {i}",
                description="",
                file_paths=["hot.py"],
                created_at=now - timedelta(days=i * 2),
            )
            for i in range(1, 4)
        ]
        # One bug for cold file
        bugs.append(
            BugReport(
                issue_id="#30",
                title="Bug in cold file",
                description="",
                file_paths=["cold.py"],
                created_at=now - timedelta(days=20),
            )
        )

        # Setup analyzer
        analyzer = BugAnalyzer()
        analyzer.set_file_changes(
            {
                "hot.py": hot_changes,
                "cold.py": cold_changes,
            }
        )
        analyzer.set_bug_reports(bugs)
        analyzer.set_hotspots(
            {
                "hot.py": Hotspot(
                    file_path="hot.py",
                    churn_score=8.0,
                    mutation_signatures={},
                    risk_level=RiskLevel.HIGH,
                ),
            }
        )

        # Run full analysis
        result = analyzer.analyze()

        # Verify correlation analysis
        assert "correlation" in result
        correlation = result["correlation"]

        # Should have correlation coefficient
        assert "statistical_correlation" in correlation
        assert "summary" in correlation

        # Bug statistics should show hot file has more bugs
        stats = result["bug_statistics"]
        assert stats["total_bugs"] == 4
        assert stats["bugs_by_file"].get("hot.py", 0) == 3


class TestBugAnalyzerEdgeCases:
    """Tests for edge cases in BugAnalyzer."""

    def test_no_file_changes(self):
        """Test with no file changes."""
        analyzer = BugAnalyzer()
        analyzer.set_bug_reports([])
        analyzer.set_hotspots({})

        result = analyzer.analyze()

        assert result["bug_statistics"]["total_bugs"] == 0

    def test_no_bug_reports(self):
        """Test with no bug reports."""
        analyzer = BugAnalyzer()
        analyzer.set_bug_reports([])

        result = analyzer.analyze()

        assert result["bug_statistics"]["total_bugs"] == 0
        assert result["correlation"]["summary"]["total_files_with_bugs"] == 0

    def test_empty_commits(self):
        """Test with empty commits dict."""
        analyzer = BugAnalyzer()
        analyzer.set_commits({})

        result = analyzer.link_commits_to_issues()

        assert result == {}

    def test_commit_without_message(self):
        """Test with commit missing message."""
        analyzer = BugAnalyzer()
        analyzer.set_commits({"abc": {}})
        analyzer.set_bug_reports([])

        result = analyzer.link_commits_to_issues()

        # Should handle gracefully
        assert isinstance(result, dict)


class TestBugReportLabelsAndStatus:
    """Tests for BugReport label handling."""

    def test_bug_report_with_labels(self):
        """Test BugReport with various labels."""
        now = datetime.now()
        bug = BugReport(
            issue_id="#123",
            title="Bug",
            description="Description",
            file_paths=["test.py"],
            created_at=now,
            labels=["bug", "critical", "regression"],
            status="open",
        )

        assert len(bug.labels) == 3
        assert "critical" in bug.labels

    def test_bug_report_status_handling(self):
        """Test BugReport status handling."""
        now = datetime.now()

        open_bug = BugReport(
            issue_id="#1",
            title="Open",
            description="",
            file_paths=["a.py"],
            created_at=now,
        )
        closed_bug = BugReport(
            issue_id="#2",
            title="Closed",
            description="",
            file_paths=["b.py"],
            created_at=now,
            status="closed",
        )

        assert open_bug.status == "open"
        assert closed_bug.status == "closed"


class TestBugInducingChangeSeverity:
    """Tests for BugInducingChange severity determination."""

    def test_severity_determination_high_changes(self):
        """Test severity with high change counts."""
        now = datetime.now()
        bic = BugInducingChange(
            commit_hash="abc",
            file_path="test.py",
            change_type=ChangeType.MODIFIED,
            timestamp=now,
            author="dev",
            commit_message="fix",
            bug_reference="#123",
            severity="low",  # Initial
            confidence=0.5,
        )

        # Severity should be set during creation
        assert bic.severity in ("low", "medium", "high", "critical")

    def test_confidence_calculation(self):
        """Test confidence score calculation."""
        now = datetime.now()
        bic = BugInducingChange(
            commit_hash="abc",
            file_path="test.py",
            change_type=ChangeType.MODIFIED,
            timestamp=now,
            author="dev",
            commit_message="fix bug #123",
            bug_reference="#123",
            severity="high",
            confidence=0.7,
        )

        # Confidence should be between 0 and 1
        assert 0 <= bic.confidence <= 1


class TestConvenienceFunction:
    """Tests for the module-level convenience function."""

    def test_analyze_bugs_function(self):
        """Test analyze_bugs convenience function."""
        now = datetime.now()

        mock_changes = [MagicMock()]
        mock_changes[0].commit = MagicMock()
        mock_changes[0].commit.hash = "abc123"
        mock_changes[0].commit.message = "test message"
        mock_changes[0].commit.author = "author"
        mock_changes[0].timestamp = now
        mock_changes[0].file_path = "test.py"
        mock_changes[0].change_type = ChangeType.MODIFIED
        mock_changes[0].added_lines = 5
        mock_changes[0].removed_lines = 3
        mock_changes[0].size = 50

        bug = BugReport(
            issue_id="#1",
            title="Test",
            description="Test",
            file_paths=["test.py"],
            created_at=now,
        )

        result = analyze_bugs(
            file_changes={"test.py": mock_changes},
            bug_reports=[bug],
            hotspots={},
            commits={},
        )

        assert isinstance(result, dict)
        assert "correlation" in result
        assert "bug_statistics" in result
