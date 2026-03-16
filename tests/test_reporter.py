"""
Tests for the ReportGenerator in Git Mutation Scanner.

Tests report generation functionality including summary statistics,
hotspot reports, mutation spectra, and export to various formats.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from core.models import (
    Commit,
    Hotspot,
    MutationType,
    RepositoryAnalysis,
    RiskLevel,
)
from reporter import ReportGenerator, generate_report


class TestReportGenerator:
    """Tests for the ReportGenerator class."""

    def setup_method(self):
        """Set up test fixtures."""
        # Create mock analysis data
        self.commit = Commit(
            hash="abc123",
            author="Test Author",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            message="Initial commit",
        )

        self.hotspot = Hotspot(
            file_path="src/core/parser.py",
            churn_score=8.5,
            mutation_signatures={
                MutationType.INSERTION: 0.4,
                MutationType.DELETION: 0.3,
                MutationType.SUBSTITUTION: 0.2,
                MutationType.DUPLICATION: 0.1,
            },
            risk_level=RiskLevel.HIGH,
            author_entropy=1.5,
            time_entropy=2.0,
            recent_commits=15,
            total_commits=50,
            first_commit=datetime(2023, 1, 1),
            last_commit=datetime(2024, 1, 15),
        )

        self.analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={"src/core/parser.py": []},
            hotspots=[self.hotspot],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={"Test Author": 1, "Another Author": 5},
            total_commits=6,
            total_files=1,
            total_additions=100,
            total_deletions=30,
        )

    def test_generator_creation(self):
        """Test creating a ReportGenerator instance."""
        reporter = ReportGenerator(self.analysis)
        assert reporter.analysis == self.analysis

    def test_generate_summary(self):
        """Test generating summary statistics."""
        reporter = ReportGenerator(self.analysis)
        summary = reporter.generate_summary()

        assert "repository" in summary
        assert summary["repository"]["total_commits"] == 6
        assert summary["repository"]["total_files"] == 1
        assert summary["repository"]["total_additions"] == 100
        assert summary["repository"]["total_deletions"] == 30

        assert "date_range" in summary
        assert summary["date_range"]["start"] == "2023-01-01T00:00:00"

        assert "authors" in summary
        assert summary["authors"]["count"] == 2

        assert "hotspots" in summary
        assert summary["hotspots"]["total"] == 1

        assert "mutation_spectrum" in summary

    def test_generate_summary_empty_hotspots(self):
        """Test summary generation with no hotspots."""
        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=[],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={"Author": 1},
            total_commits=1,
            total_files=0,
        )

        reporter = ReportGenerator(analysis)
        summary = reporter.generate_summary()

        assert summary["hotspots"]["total"] == 0
        assert summary["hotspots"]["by_risk_level"] == {
            "low": 0,
            "medium": 0,
            "high": 0,
            "critical": 0,
            "unknown": 0,
        }

    def test_generate_hotspot_report(self):
        """Test generating hotspot report."""
        reporter = ReportGenerator(self.analysis)
        report = reporter.generate_hotspot_report()

        assert len(report) == 1
        hs = report[0]

        assert hs["file_path"] == "src/core/parser.py"
        assert hs["churn_score"] == 8.5
        assert hs["risk_level"] == "HIGH"
        assert hs["total_commits"] == 50
        assert hs["recent_commits_90d"] == 15
        assert hs["author_entropy"] == 1.5
        assert hs["time_entropy"] == 2.0
        assert "mutation_signatures" in hs

    def test_generate_hotspot_report_sorted(self):
        """Test that hotspot report is sorted by churn score."""
        hotspots = [
            Hotspot(
                file_path="src/low.py",
                churn_score=2.0,
                mutation_signatures={},
                risk_level=RiskLevel.LOW,
            ),
            Hotspot(
                file_path="src/high.py",
                churn_score=10.0,
                mutation_signatures={},
                risk_level=RiskLevel.HIGH,
            ),
            Hotspot(
                file_path="src/medium.py",
                churn_score=5.0,
                mutation_signatures={},
                risk_level=RiskLevel.MEDIUM,
            ),
        ]

        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=hotspots,
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=3,
        )

        reporter = ReportGenerator(analysis)
        report = reporter.generate_hotspot_report()

        # Should be sorted by churn_score descending
        assert report[0]["file_path"] == "src/high.py"
        assert report[0]["churn_score"] == 10.0
        assert report[1]["file_path"] == "src/medium.py"
        assert report[1]["churn_score"] == 5.0
        assert report[2]["file_path"] == "src/low.py"
        assert report[2]["churn_score"] == 2.0

    def test_generate_hotspot_report_no_hotspots(self):
        """Test hotspot report with no hotspots."""
        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=[],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=0,
        )

        reporter = ReportGenerator(analysis)
        report = reporter.generate_hotspot_report()

        assert len(report) == 0

    def test_generate_mutation_spectrum(self):
        """Test generating mutation spectrum data."""
        reporter = ReportGenerator(self.analysis)
        spectrum = reporter.generate_mutation_spectrum()

        assert "spectrum" in spectrum
        assert "distribution" in spectrum
        assert "top_mutated_files" in spectrum

        # Check spectrum contains mutation types
        for mut_type in MutationType:
            assert mut_type.value in spectrum["spectrum"]

    def test_generate_mutation_spectrum_empty(self):
        """Test mutation spectrum with empty hotspots."""
        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=[],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=0,
        )

        reporter = ReportGenerator(analysis)
        spectrum = reporter.generate_mutation_spectrum()

        assert spectrum["spectrum"] == {}
        assert spectrum["top_mutated_files"] == []
        assert spectrum["total_files_analyzed"] == 0

    def test_export_to_json(self):
        """Test exporting report to JSON."""
        reporter = ReportGenerator(self.analysis)
        json_str = reporter.export_to_json()

        # Should be valid JSON
        data = json.loads(json_str)

        assert "summary" in data
        assert "hotspots" in data
        assert "mutation_spectrum" in data

        assert data["summary"]["repository"]["total_commits"] == 6
        assert len(data["hotspots"]) == 1

    def test_export_to_json_file(self, tmp_path):
        """Test exporting report to JSON file."""
        reporter = ReportGenerator(self.analysis)
        output_file = tmp_path / "report.json"

        result = reporter.export_to_json(str(output_file))

        assert result == str(output_file)
        assert output_file.exists()

        data = json.loads(output_file.read_text())
        assert data["summary"]["repository"]["total_commits"] == 6

    def test_export_to_markdown(self):
        """Test exporting report to Markdown."""
        reporter = ReportGenerator(self.analysis)
        md = reporter.export_to_markdown()

        assert "# Git Mutation Scan Report" in md
        assert "## Summary" in md
        assert "## Hotspots" in md
        assert "## Mutation Spectrum" in md
        assert "## Authors" in md

        # Check for data presence
        assert "src/core/parser.py" in md
        assert "Test Author" in md
        assert "6" in md  # total commits

    def test_export_to_markdown_no_hotspots(self):
        """Test Markdown export with no hotspots."""
        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=[],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=0,
        )

        reporter = ReportGenerator(analysis)
        md = reporter.export_to_markdown()

        assert "# Git Mutation Scan Report" in md
        assert "*No hotspots detected.*" in md

    def test_export_to_html(self):
        """Test exporting report to HTML."""
        reporter = ReportGenerator(self.analysis)
        html = reporter.export_to_html()

        assert "<!DOCTYPE html>" in html
        assert "<html>" in html
        assert "<head>" in html
        assert "<body>" in html

        assert "<h1>Git Mutation Scan Report</h1>" in html
        assert "<h2>Summary</h2>" in html
        assert "<h2>Hotspots" in html
        assert "<h2>Mutation Spectrum</h2>" in html
        assert "<h2>Authors</h2>" in html

        # Check for data presence
        assert "src/core/parser.py" in html
        assert "Test Author" in html

    def test_export_to_html_file(self, tmp_path):
        """Test exporting report to HTML file."""
        reporter = ReportGenerator(self.analysis)
        output_file = tmp_path / "report.html"

        result = reporter.export_to_html(str(output_file))

        assert result == str(output_file)
        assert output_file.exists()

        content = output_file.read_text()
        assert "<h1>Git Mutation Scan Report</h1>" in content

    def test_export_to_html_no_hotspots(self):
        """Test HTML export with no hotspots."""
        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=[],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=0,
        )

        reporter = ReportGenerator(analysis)
        html = reporter.export_to_html()

        assert "No hotspots detected." in html

    def test_escape_html(self):
        """Test HTML escaping."""
        reporter = ReportGenerator(self.analysis)

        assert reporter._escape_html("<script>") == "&lt;script&gt;"
        assert reporter._escape_html("a & b") == "a &amp; b"
        assert reporter._escape_html('"quoted"') == "&quot;quoted&quot;"

    def test_format_date_range(self):
        """Test date range formatting."""
        reporter = ReportGenerator(self.analysis)

        date_range = reporter._format_date_range()
        assert "2023-01-01" in date_range
        assert "2024-01-15" in date_range

    def test_format_date_range_none(self):
        """Test date range formatting with None values."""
        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[],
            files={},
            hotspots=[],
            date_range=(None, None),
            authors={},
            total_commits=0,
            total_files=0,
        )

        reporter = ReportGenerator(analysis)
        assert reporter._format_date_range() == "N/A"

    def test_export_formats_consistency(self):
        """Test that all export formats contain the same data."""
        reporter = ReportGenerator(self.analysis)

        json_str = reporter.export_to_json()
        md = reporter.export_to_markdown()
        html = reporter.export_to_html()

        json.loads(json_str)

        # All should contain repository path
        assert self.analysis.repo_path in md
        assert self.analysis.repo_path in html

        # All should contain summary data
        assert str(self.analysis.total_commits) in md
        assert str(self.analysis.total_commits) in html
        assert str(self.analysis.total_commits) in json_str


class TestGenerateReportConvenienceFunction:
    """Tests for the generate_report convenience function."""

    def setup_method(self):
        """Set up test fixtures."""
        # Create mock analysis data
        self.commit = Commit(
            hash="abc123",
            author="Test Author",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            message="Initial commit",
        )

        self.analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={"src/core/parser.py": []},
            hotspots=[],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={"Test Author": 1, "Another Author": 5},
            total_commits=6,
            total_files=1,
            total_additions=100,
            total_deletions=30,
        )

    def test_generate_report_text(self):
        """Test generating text report."""
        ReportGenerator(self.analysis)
        result = generate_report(self.analysis, format="text")

        assert "# Git Mutation Scan Report" in result
        assert "## Summary" in result

    def test_generate_report_markdown(self):
        """Test generating markdown report."""
        result = generate_report(self.analysis, format="markdown")

        assert "# Git Mutation Scan Report" in result
        assert "## Summary" in result

    def test_generate_report_md(self):
        """Test generating markdown report with 'md' extension."""
        result = generate_report(self.analysis, format="md")

        assert "# Git Mutation Scan Report" in result

    def test_generate_report_html(self):
        """Test generating HTML report."""
        result = generate_report(self.analysis, format="html")

        assert "<!DOCTYPE html>" in result
        assert "<h1>Git Mutation Scan Report</h1>" in result

    def test_generate_report_json(self):
        """Test generating JSON report."""
        result = generate_report(self.analysis, format="json")

        data = json.loads(result)
        assert "summary" in data
        assert "hotspots" in data

    def test_generate_report_default_format(self):
        """Test default format falls back to text."""
        result = generate_report(self.analysis)

        assert "# Git Mutation Scan Report" in result


class TestReportGeneratorEdgeCases:
    """Tests for edge cases in ReportGenerator."""

    def setup_method(self):
        """Set up test fixtures."""
        self.commit = Commit(
            hash="abc123",
            author="Test Author",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            message="Initial commit",
        )

        self.hotspot = Hotspot(
            file_path="src/core/parser.py",
            churn_score=8.5,
            mutation_signatures={
                MutationType.INSERTION: 0.4,
                MutationType.DELETION: 0.3,
                MutationType.SUBSTITUTION: 0.2,
                MutationType.DUPLICATION: 0.1,
            },
            risk_level=RiskLevel.HIGH,
            author_entropy=1.5,
            time_entropy=2.0,
            recent_commits=15,
            total_commits=50,
            first_commit=datetime(2023, 1, 1),
            last_commit=datetime(2024, 1, 15),
        )

        self.analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={"src/core/parser.py": []},
            hotspots=[self.hotspot],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={"Test Author": 1, "Another Author": 5},
            total_commits=6,
            total_files=1,
            total_additions=100,
            total_deletions=30,
        )

    def test_empty_author_list(self):
        """Test report with empty authors."""
        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=[],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=0,
        )

        reporter = ReportGenerator(analysis)

        md = reporter.export_to_markdown()
        assert "No author data available." in md

        html = reporter.export_to_html()
        assert "No author data available." in html

    def test_multiple_hotspots_different_risks(self):
        """Test report with multiple hotspots of different risk levels."""
        hotspots = [
            Hotspot(
                file_path="critical.py",
                churn_score=8.5,
                mutation_signatures={},
                risk_level=RiskLevel.CRITICAL,
            ),
            Hotspot(
                file_path="high.py",
                churn_score=7.0,
                mutation_signatures={},
                risk_level=RiskLevel.HIGH,
            ),
            Hotspot(
                file_path="medium.py",
                churn_score=4.0,
                mutation_signatures={},
                risk_level=RiskLevel.MEDIUM,
            ),
            Hotspot(
                file_path="low.py",
                churn_score=1.5,
                mutation_signatures={},
                risk_level=RiskLevel.LOW,
            ),
        ]

        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=hotspots,
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=4,
        )

        reporter = ReportGenerator(analysis)
        report = reporter.generate_hotspot_report()

        assert len(report) == 4
        assert report[0]["risk_level"] == "CRITICAL"
        assert report[1]["risk_level"] == "HIGH"
        assert report[2]["risk_level"] == "MEDIUM"
        assert report[3]["risk_level"] == "LOW"

    def test_hotspot_with_empty_mutation_signatures(self):
        """Test hotspot with empty mutation signatures."""
        hotspot = Hotspot(
            file_path="src/file.py",
            churn_score=5.0,
            mutation_signatures={},
            risk_level=RiskLevel.MEDIUM,
        )

        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=[hotspot],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=1,
        )

        reporter = ReportGenerator(analysis)
        report = reporter.generate_hotspot_report()

        assert len(report) == 1
        assert report[0]["mutation_signatures"] == {}

    def test_mutation_spectrum_normalization(self):
        """Test that mutation spectrum values sum to approximately 100%."""
        hotspot = Hotspot(
            file_path="src/file.py",
            churn_score=5.0,
            mutation_signatures={
                MutationType.INSERTION: 0.4,
                MutationType.DELETION: 0.3,
                MutationType.SUBSTITUTION: 0.2,
                MutationType.DUPLICATION: 0.1,
            },
            risk_level=RiskLevel.MEDIUM,
        )

        analysis = RepositoryAnalysis(
            repo_path="/path/to/repo",
            commits=[self.commit],
            files={},
            hotspots=[hotspot],
            date_range=(datetime(2023, 1, 1), datetime(2024, 1, 15)),
            authors={},
            total_commits=1,
            total_files=1,
        )

        reporter = ReportGenerator(analysis)
        spectrum = reporter.generate_mutation_spectrum()

        total = sum(spectrum["spectrum"].values())
        assert 99.9 <= total <= 100.1, f"Expected ~100%, got {total}%"

    def test_generated_timestamp_in_summary(self):
        """Test that summary includes generated timestamp."""
        reporter = ReportGenerator(self.analysis)
        summary = reporter.generate_summary()

        assert "generated_at" in summary
        assert "T" in summary["generated_at"]  # ISO format
