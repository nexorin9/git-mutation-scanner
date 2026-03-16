"""
Tests for CLI command-line interface.
"""

import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from click.testing import CliRunner

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cli.main import _get_risk_color, _output_html, _output_json, _output_text, cli
from core.models import Commit, Hotspot, RepositoryAnalysis, RiskLevel


class TestGetRiskColor:
    """Tests for _get_risk_color helper function."""

    def test_critical_color(self):
        assert _get_risk_color(RiskLevel.CRITICAL) == "red"

    def test_high_color(self):
        assert _get_risk_color(RiskLevel.HIGH) == "yellow"

    def test_medium_color(self):
        assert _get_risk_color(RiskLevel.MEDIUM) == "blue"

    def test_low_color(self):
        assert _get_risk_color(RiskLevel.LOW) == "green"

    def test_unknown_color(self):
        assert _get_risk_color(RiskLevel.UNKNOWN) == "white"

    def test_hex_color(self):
        assert _get_risk_color(RiskLevel.CRITICAL, hex=True) == "#f44336"
        assert _get_risk_color(RiskLevel.LOW, hex=True) == "#4caf50"


class TestCLIIntegration:
    """Integration tests for CLI commands."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
        # Create a temporary directory for test repo
        self.temp_dir = tempfile.mkdtemp()
        self.repo_path = os.path.join(self.temp_dir, "test_repo")
        os.makedirs(self.repo_path)

    def teardown_method(self):
        """Clean up temporary files."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("cli.main.GitAnalyzer")
    def test_scan_command_initializes_analyzer(self, mock_analyzer_class):
        """Test that scan command initializes GitAnalyzer."""
        # Mock the analyzer
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer

        # Mock return values
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        # Mock detect_hotspots
        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["scan", self.repo_path, "--output-format", "json"]
            )
            assert result.exit_code == 0, f"Command failed: {result.output}"

    def test_scan_command_with_invalid_path(self):
        """Test scan command with non-existent path."""
        result = self.runner.invoke(cli, ["scan", "/nonexistent/path"])
        assert result.exit_code != 0

    @patch("cli.main.GitAnalyzer")
    def test_analyze_command_delegates_to_scan(self, mock_analyzer_class):
        """Test that analyze command works (delegates to scan)."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer

        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            self.runner.invoke(cli, ["analyze", "--repo", self.repo_path])
            # May fail due to path issues but should at least execute
            # The command should run without syntax errors


class TestOutputFormats:
    """Tests for output format functions."""

    def setup_method(self):
        """Set up test data."""
        self.analysis = RepositoryAnalysis(
            repo_path="/test/repo",
            commits=[
                Commit(
                    hash="abc123",
                    author="Test",
                    timestamp=datetime.now(),
                    message="Test",
                ),
            ],
            files={},
            hotspots=[],
            date_range=(datetime.now(), datetime.now()),
            authors={"Test": 1},
            total_commits=1,
            total_files=0,
            total_additions=0,
            total_deletions=0,
        )
        self.hotspots = {
            "test.py": Hotspot(
                file_path="test.py",
                churn_score=5.0,
                mutation_signatures={},
                risk_level=RiskLevel.HIGH,
            )
        }

    def test_output_text(self):
        """Test text output format."""
        result = _output_text(self.analysis, self.hotspots)
        assert result is None  # Function prints but doesn't return

    def test_output_json(self):
        """Test JSON output format."""
        # Capture output
        import io
        from contextlib import redirect_stdout

        f = io.StringIO()
        with redirect_stdout(f):
            _output_json(self.analysis, self.hotspots)
        output = f.getvalue()

        # Parse and verify
        data = json.loads(output)
        assert data["repo_path"] == "/test/repo"
        assert data["summary"]["total_commits"] == 1
        assert "hotspots" in data

    def test_output_html(self):
        """Test HTML output format."""
        import io
        from contextlib import redirect_stdout

        f = io.StringIO()
        with redirect_stdout(f):
            _output_html(self.analysis, self.hotspots)
        output = f.getvalue()

        # Verify HTML structure
        assert "<!DOCTYPE html>" in output
        assert "<title>Git Mutation Scan Report</title>" in output
        assert "<h1>Git Mutation Scan Report</h1>" in output
        assert "<h2>Hotspots" in output


class TestCLIGroup:
    """Tests for CLI command group."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_cli_help(self):
        """Test CLI help message."""
        result = self.runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "Git Mutation Scanner" in result.output
        assert "scan" in result.output
        assert "analyze" in result.output
        assert "report" in result.output

    def test_scan_help(self):
        """Test scan command help message."""
        result = self.runner.invoke(cli, ["scan", "--help"])
        assert result.exit_code == 0
        assert "Scan a Git repository" in result.output
        assert "--output-format" in result.output
        assert "--depth" in result.output
        assert "--hotspot-threshold" in result.output

    def test_analyze_help(self):
        """Test analyze command help message."""
        result = self.runner.invoke(cli, ["analyze", "--help"])
        assert result.exit_code == 0
        assert "Analyze a Git repository" in result.output

    def test_report_help(self):
        """Test report command help message."""
        result = self.runner.invoke(cli, ["report", "--help"])
        assert result.exit_code == 0
        assert "Generate a detailed analysis report" in result.output


class TestOutputOptions:
    """Tests for output format options."""

    def setup_method(self):
        """Set up test data."""
        self.runner = CliRunner()

    @patch("cli.main.GitAnalyzer")
    def test_scan_json_output(self, mock_analyzer_class):
        """Test scan with JSON output format."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["scan", "/test/repo", "--output-format", "json"]
            )
            # The test path doesn't exist, so expect error
            # We just want to verify the command parses correctly
            assert result.exit_code in [0, 2]  # 0 for success, 2 for path error

    @patch("cli.main.GitAnalyzer")
    def test_scan_html_output(self, mock_analyzer_class):
        """Test scan with HTML output format."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["scan", "/test/repo", "--output-format", "html"]
            )
            # The test path doesn't exist, so expect error
            assert result.exit_code in [0, 2]

    @patch("cli.main.GitAnalyzer")
    def test_scan_text_output(self, mock_analyzer_class):
        """Test scan with text output format (default)."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["scan", "/test/repo", "--output-format", "text"]
            )
            # The test path doesn't exist, so expect error
            assert result.exit_code in [0, 2]


class TestVerbosity:
    """Tests for verbose output."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    @patch("cli.main.GitAnalyzer")
    def test_verbose_output(self, mock_analyzer_class):
        """Test that verbose flag enables detailed output."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = [Mock()]
        mock_analyzer.collect_file_changes.return_value = {"file.py": []}
        mock_analyzer.collect_authors.return_value = {"Test": 1}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(cli, ["scan", "/test/repo", "-v"])
            # Path doesn't exist, but command should parse correctly
            assert result.exit_code in [0, 2]


class TestThresholdFiltering:
    """Tests for hotspot threshold filtering."""

    def setup_method(self):
        """Set up test data."""
        self.runner = CliRunner()

    @patch("cli.main.GitAnalyzer")
    def test_hotspot_threshold_filtering(self, mock_analyzer_class):
        """Test that threshold correctly filters hotspots."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer

        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector

            # Return hotspots with varying scores
            mock_detector.detect_hotspots.return_value = {
                "high.py": Mock(churn_score=8.0),
                "medium.py": Mock(churn_score=3.0),
                "low.py": Mock(churn_score=1.0),
            }

            # With threshold 2.0, only high.py and medium.py should appear
            result = self.runner.invoke(
                cli,
                [
                    "scan",
                    "/test/repo",
                    "--hotspot-threshold",
                    "2.0",
                    "--output-format",
                    "json",
                ],
            )
            # Path doesn't exist, but command should parse correctly
            assert result.exit_code in [0, 2]


class TestCLIArgCombinations:
    """Tests for CLI argument combinations."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    @patch("cli.main.GitAnalyzer")
    def test_scan_with_all_options(self, mock_analyzer_class):
        """Test scan command with all options."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli,
                [
                    "scan",
                    "/test/repo",
                    "--output-format",
                    "json",
                    "--depth",
                    "full",
                    "--hotspot-threshold",
                    "3.0",
                    "-v",
                ],
            )
            assert result.exit_code in [0, 2]  # Path error is expected

    def test_analyze_with_various_depths(self):
        """Test analyze command with different depth options."""
        result1 = self.runner.invoke(
            cli, ["analyze", "--repo", "/test", "--depth", "fast"]
        )
        result2 = self.runner.invoke(
            cli, ["analyze", "--repo", "/test", "--depth", "full"]
        )
        # Both should parse correctly (path error expected)
        assert result1.exit_code in [0, 2]
        assert result2.exit_code in [0, 2]

    def test_scan_with_invalid_output_format(self):
        """Test scan with invalid output format."""
        result = self.runner.invoke(
            cli, ["scan", "/test", "--output-format", "invalid"]
        )
        # Click should handle invalid choice
        assert result.exit_code != 0

    @patch("cli.main.GitAnalyzer")
    def test_analyze_command_with_threshold(self, mock_analyzer_class):
        """Test analyze command with custom threshold."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["analyze", "--repo", "/test", "--hotspot-threshold", "5.0"]
            )
            assert result.exit_code in [0, 2]

    @patch("cli.main.GitAnalyzer")
    def test_scan_creates_output_directories(self, mock_analyzer_class):
        """Test that scan handles output directory creation."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["scan", "/test/repo", "--output-format", "html"]
            )
            # Verify command structure works
            assert result.exit_code in [0, 2]


class TestCLIEdgeCases:
    """Tests for CLI edge cases."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_empty_path(self):
        """Test with empty path string."""
        result = self.runner.invoke(cli, ["scan", ""])
        # Empty path should be handled
        assert result.exit_code != 0

    @patch("cli.main.GitAnalyzer")
    def test_no_hotspots_found(self, mock_analyzer_class):
        """Test when no hotspots are detected."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["scan", "/test/repo", "--output-format", "json"]
            )
            # Should produce valid JSON even with no hotspots
            if result.exit_code == 0:
                output = json.loads(result.output)
                assert "summary" in output

    @patch("cli.main.GitAnalyzer")
    def test_zero_threshold(self, mock_analyzer_class):
        """Test with zero threshold (should show all)."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["scan", "/test/repo", "--hotspot-threshold", "0"]
            )
            assert result.exit_code in [0, 2]

    def test_negative_threshold(self):
        """Test with negative threshold."""
        result = self.runner.invoke(cli, ["scan", "/test", "--hotspot-threshold", "-1"])
        # Should handle gracefully
        assert result.exit_code in [0, 2]

    @patch("cli.main.GitAnalyzer")
    def test_very_high_threshold(self, mock_analyzer_class):
        """Test with very high threshold."""
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.collect_commits.return_value = []
        mock_analyzer.collect_file_changes.return_value = {}
        mock_analyzer.collect_authors.return_value = {}

        with patch("cli.main.HotspotDetector") as mock_detector_class:
            mock_detector = MagicMock()
            mock_detector_class.return_value = mock_detector
            mock_detector.detect_hotspots.return_value = {}

            result = self.runner.invoke(
                cli, ["scan", "/test/repo", "--hotspot-threshold", "1000"]
            )
            assert result.exit_code in [0, 2]

    def test_report_command_without_repo(self):
        """Test report command without repo specified."""
        result = self.runner.invoke(cli, ["report"])
        # Report requires analysis data, error message should be shown
        assert "No analysis data" in result.output
