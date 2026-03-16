"""
Tests for the Visualizers module in Git Mutation Scanner.

Tests BaseVisualizer class functionality including entropy distribution
plots, mutation spectrum visualizations, and hotspot timeline generation.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from analyzers.entropy_calculator import EntropyCalculator
from core.models import (
    ChangeType,
    Commit,
    FileChange,
    Hotspot,
    MutationType,
    RepositoryAnalysis,
    RiskLevel,
)
from visualizers.base_visualizer import BaseVisualizer


class MockAxes:
    """Mock axes object that simulates numpy array indexing.

    This class can be used in two modes:
    1. Single axis mode: when subplots is called without row/col args
       (e.g., plt.subplots(figsize=...))
    2. Multi-axis mode: when subplots is called with row/col args
       (e.g., plt.subplots(2, 2, figsize=...))
    """

    def __init__(self, axes_dict=None):
        """Initialize with a dict mapping index tuples to axes.

        If axes_dict is None, creates a single axes for single-axis usage.
        """
        if axes_dict is None:
            # Single axis mode (for plt.subplots(figsize=...) case)
            self._is_single = True
            self._single_ax = MagicMock()
            self._single_ax.xaxis = MagicMock()
            self._single_ax.yaxis = MagicMock()
            self._single_ax.xaxis.get_major_formatter.return_value = MagicMock()
            self._single_ax.xaxis.set_major_formatter.return_value = None
            self._single_ax.yaxis.get_major_formatter.return_value = MagicMock()
            self._single_ax.yaxis.set_major_formatter.return_value = None
        else:
            # Multi-axis mode (for plt.subplots(2, 2) or plt.subplots(1, 2) case)
            self._is_single = False
            self._axes = axes_dict

    def __getitem__(self, key):
        """Support both single index (e.g., axes[0]) and tuple index (e.g., axes[0, 0])."""
        if self._is_single:
            # For single axis mode, always return the same axis
            return self._single_ax
        if isinstance(key, tuple):
            return self._axes.get(key, MagicMock())
        return self._axes.get(key, MagicMock())

    def __getattr__(self, name):
        """Delegate unknown attributes to single axis when in single mode,
        or return MagicMock for other attributes."""
        if self._is_single:
            return getattr(self._single_ax, name)
        # For unknown attributes in multi-axis mode, return a MagicMock
        return MagicMock()

    def __call__(self, *args, **kwargs):
        """Make the object callable to handle any callable access."""
        return MagicMock()


class TestBaseVisualizerInitialization:
    """Tests for BaseVisualizer initialization."""

    def test_initialization_without_analysis(self):
        """Test visualizer can be initialized without analysis data."""
        visualizer = BaseVisualizer()
        assert visualizer.analysis is None
        assert visualizer.entropy_calculator is None
        assert visualizer.mutation_analyzer is None
        assert visualizer.hotspot_detector is None

    def test_initialization_with_analysis(self):
        """Test visualizer initializes with analysis data."""
        analysis = MagicMock(spec=RepositoryAnalysis)
        visualizer = BaseVisualizer(analysis=analysis)
        assert visualizer.analysis == analysis

    def test_initialization_with_entropy_calculator(self):
        """Test visualizer can be initialized with entropy calculator."""
        entropy_calc = MagicMock(spec=EntropyCalculator)
        visualizer = BaseVisualizer(entropy_calculator=entropy_calc)
        assert visualizer.entropy_calculator == entropy_calc

    def test_style_setup(self):
        """Test that visualization style is properly configured."""
        visualizer = BaseVisualizer()
        assert hasattr(visualizer, "palette")
        assert "entropy_high" in visualizer.palette
        assert "risk_critical" in visualizer.palette


class TestSetAnalysis:
    """Tests for set_analysis method."""

    def test_set_analysis(self):
        """Test setting analysis data."""
        visualizer = BaseVisualizer()
        analysis = MagicMock(spec=RepositoryAnalysis)
        result = visualizer.set_analysis(analysis)

        assert visualizer.analysis == analysis
        assert result == visualizer  # For chaining

    def test_set_analysis_resets_calculators(self):
        """Test that setting analysis resets analyzers."""
        visualizer = BaseVisualizer()
        visualizer.entropy_calculator = MagicMock()
        visualizer.mutation_analyzer = MagicMock()

        analysis = MagicMock(spec=RepositoryAnalysis)
        visualizer.set_analysis(analysis)

        assert visualizer.entropy_calculator is None
        assert visualizer.mutation_analyzer is None


class TestPlotEntropyDistribution:
    """Tests for plot_entropy_distribution method."""

    def test_plot_with_no_data(self):
        """Test plotting when no data is available."""
        from analyzers.entropy_calculator import EntropyCalculator

        visualizer = BaseVisualizer()

        with patch("matplotlib.pyplot.subplots") as mock_subplots:
            mock_fig = MagicMock()
            mock_axes = MockAxes(
                {
                    (0, 0): MagicMock(),
                    (0, 1): MagicMock(),
                    (1, 0): MagicMock(),
                    (1, 1): MagicMock(),
                }
            )
            mock_subplots.return_value = (mock_fig, mock_axes)

            mock_calc = MagicMock(spec=EntropyCalculator)
            mock_calc.get_entropy_distribution.return_value = {
                "combined_entropy": [],
                "time_entropy": [],
                "author_entropy": [],
                "change_type_entropy": [],
            }
            visualizer.entropy_calculator = mock_calc

            fig = visualizer.plot_entropy_distribution(show=False)

            assert fig is not None


class TestPlotMutationSpectrum:
    """Tests for plot_mutation_spectrum method."""

    def test_plot_with_no_hotspots(self):
        """Test plotting when no hotspots are available."""
        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.hotspots = []

        visualizer = BaseVisualizer(analysis=analysis)

        with patch("matplotlib.pyplot.subplots") as mock_subplots:
            mock_fig = MagicMock()
            mock_ax = MagicMock()
            mock_subplots.return_value = (mock_fig, mock_ax)

            fig = visualizer.plot_mutation_spectrum(show=False)

            assert fig is not None

    def test_plot_with_hotspots(self):
        """Test plotting with valid hotspot data."""
        now = datetime.now()
        hotspot = Hotspot(
            file_path="test.py",
            churn_score=5.0,
            mutation_signatures={
                MutationType.INSERTION: 0.3,
                MutationType.DELETION: 0.2,
                MutationType.SUBSTITUTION: 0.5,
            },
            risk_level=RiskLevel.MEDIUM,
            author_entropy=0.5,
            time_entropy=0.6,
            recent_commits=5,
            total_commits=10,
            first_commit=now - timedelta(days=50),
            last_commit=now,
        )

        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.hotspots = [hotspot]

        visualizer = BaseVisualizer(analysis=analysis)

        with patch("matplotlib.pyplot.Figure") as MockFigure:
            mock_fig = MagicMock()
            MockFigure.return_value = mock_fig

            with patch("matplotlib.pyplot.subplots") as mock_subplots:
                mock_subplots.return_value = (mock_fig, MagicMock())

                fig = visualizer.plot_mutation_spectrum(show=False, plot_type="bar")
                assert fig is not None

    def test_plot_different_types(self):
        """Test plotting with different plot types."""
        now = datetime.now()
        hotspot = Hotspot(
            file_path="test.py",
            churn_score=5.0,
            mutation_signatures={MutationType.SUBSTITUTION: 1.0},
            risk_level=RiskLevel.MEDIUM,
            author_entropy=0.5,
            time_entropy=0.6,
            recent_commits=5,
            total_commits=10,
            first_commit=now - timedelta(days=50),
            last_commit=now,
        )

        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.hotspots = [hotspot]

        visualizer = BaseVisualizer(analysis=analysis)

        # Test with bar plot
        with patch("matplotlib.pyplot.Figure"):
            with patch("matplotlib.pyplot.subplots") as mock_subplots:
                mock_subplots.return_value = (MagicMock(), MagicMock())
                fig = visualizer.plot_mutation_spectrum(show=False, plot_type="bar")
                assert fig is not None

        # Test with pie plot (default)
        with patch("matplotlib.pyplot.Figure"):
            with patch("matplotlib.pyplot.subplots") as mock_subplots:
                mock_subplots.return_value = (MagicMock(), MagicMock())
                fig = visualizer.plot_mutation_spectrum(show=False, plot_type="pie")
                assert fig is not None


class TestPlotHotspotsTimeline:
    """Tests for plot_hotspots_timeline method."""

    def test_plot_with_no_hotspots(self):
        """Test plotting when no hotspots are available."""
        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.hotspots = []
        analysis.commits = []

        visualizer = BaseVisualizer(analysis=analysis)

        with patch("matplotlib.pyplot.subplots") as mock_subplots:
            mock_fig = MagicMock()
            mock_axes = MockAxes(
                {
                    (0, 0): MagicMock(),
                    (0, 1): MagicMock(),
                    (1, 0): MagicMock(),
                    (1, 1): MagicMock(),
                }
            )
            mock_subplots.return_value = (mock_fig, mock_axes)

            fig = visualizer.plot_hotspots_timeline(show=False)

            assert fig is not None


class TestPlotRiskDistribution:
    """Tests for plot_risk_distribution method."""

    def test_plot_with_no_hotspots(self):
        """Test plotting when no hotspots are available."""
        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.hotspots = []

        visualizer = BaseVisualizer(analysis=analysis)

        with patch("matplotlib.pyplot.subplots") as mock_subplots:
            mock_fig = MagicMock()
            mock_ax = MagicMock()
            mock_subplots.return_value = (mock_fig, mock_ax)

            fig = visualizer.plot_risk_distribution(show=False)

            assert fig is not None

    def test_plot_with_hotspots(self):
        """Test plotting with valid hotspot data."""
        now = datetime.now()

        hotspots = [
            Hotspot(
                file_path="a.py",
                churn_score=8.0,
                mutation_signatures={},
                risk_level=RiskLevel.CRITICAL,
                author_entropy=0.5,
                time_entropy=0.6,
                recent_commits=5,
                total_commits=10,
                first_commit=now - timedelta(days=50),
                last_commit=now,
            ),
            Hotspot(
                file_path="b.py",
                churn_score=6.0,
                mutation_signatures={},
                risk_level=RiskLevel.HIGH,
                author_entropy=0.5,
                time_entropy=0.6,
                recent_commits=5,
                total_commits=10,
                first_commit=now - timedelta(days=50),
                last_commit=now,
            ),
            Hotspot(
                file_path="c.py",
                churn_score=4.0,
                mutation_signatures={},
                risk_level=RiskLevel.MEDIUM,
                author_entropy=0.5,
                time_entropy=0.6,
                recent_commits=5,
                total_commits=10,
                first_commit=now - timedelta(days=50),
                last_commit=now,
            ),
            Hotspot(
                file_path="d.py",
                churn_score=2.0,
                mutation_signatures={},
                risk_level=RiskLevel.LOW,
                author_entropy=0.5,
                time_entropy=0.6,
                recent_commits=5,
                total_commits=10,
                first_commit=now - timedelta(days=50),
                last_commit=now,
            ),
        ]

        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.hotspots = hotspots

        visualizer = BaseVisualizer(analysis=analysis)

        with patch("matplotlib.pyplot.subplots") as mock_subplots:
            mock_fig = MagicMock()
            mock_axes = [MagicMock(), MagicMock()]
            mock_subplots.return_value = (mock_fig, mock_axes)

            fig = visualizer.plot_risk_distribution(show=False)
            assert fig is not None


class TestPlotChurnScoreDistribution:
    """Tests for plot_churn_score_distribution method."""

    def test_plot_with_no_hotspots(self):
        """Test plotting when no hotspots are available."""
        analysis = MagicMock(spec=RepositoryAnalysis)
        analysis.hotspots = []

        visualizer = BaseVisualizer(analysis=analysis)

        with patch("matplotlib.pyplot.subplots") as mock_subplots:
            mock_fig = MagicMock()
            mock_axes = MockAxes(
                {
                    0: MagicMock(),
                    1: MagicMock(),
                }
            )
            mock_subplots.return_value = (mock_fig, mock_axes)

            fig = visualizer.plot_churn_score_distribution(show=False)

            assert fig is not None


class TestHelperMethods:
    """Tests for helper methods."""

    def test_get_mutation_color(self):
        """Test _get_mutation_color method."""
        visualizer = BaseVisualizer()

        assert (
            visualizer._get_mutation_color("insertion")
            == visualizer.palette["mutation_insertion"]
        )
        assert (
            visualizer._get_mutation_color("added")
            == visualizer.palette["mutation_insertion"]
        )
        assert (
            visualizer._get_mutation_color("deletion")
            == visualizer.palette["mutation_deletion"]
        )
        assert (
            visualizer._get_mutation_color("substitution")
            == visualizer.palette["mutation_substitution"]
        )
        # Unknown types default to mutation_substitution in type_mapping
        assert (
            visualizer._get_mutation_color("unknown")
            == visualizer.palette["mutation_substitution"]
        )

    def test_get_mutation_label(self):
        """Test _get_mutation_label method."""
        visualizer = BaseVisualizer()

        assert visualizer._get_mutation_label("insertion") == "Insertion (Add)"
        assert visualizer._get_mutation_label("added") == "Insertion (Add)"
        assert visualizer._get_mutation_label("deletion") == "Deletion (Remove)"
        assert visualizer._get_mutation_label("substitution") == "Substitution (Modify)"


class TestGenerateAllPlots:
    """Tests for generate_all_plots method."""

    def test_generate_all_plots(self, tmp_path):
        """Test generating all plots to a directory."""
        now = datetime.now()
        hotspot = Hotspot(
            file_path="test.py",
            churn_score=5.0,
            mutation_signatures={},
            risk_level=RiskLevel.MEDIUM,
            author_entropy=0.5,
            time_entropy=0.6,
            recent_commits=5,
            total_commits=10,
            first_commit=now - timedelta(days=50),
            last_commit=now,
        )

        # Note: Mock doesn't have files attribute which is needed for entropy calculation
        # For this test, we verify the method exists and returns correct structure
        # when all required attributes are mocked

        analysis = MagicMock()
        analysis.hotspots = [hotspot]
        # Add the files attribute needed for entropy calculation
        analysis.files = {}

        visualizer = BaseVisualizer(analysis=analysis)

        # Test that the method exists and returns correct structure
        # (actual plotting is tested in individual plot tests)
        saved = visualizer.generate_all_plots(str(tmp_path), show=False)

        # Should have generated all 5 plot types (with proper mock data)
        expected_plots = [
            "entropy_distribution",
            "mutation_spectrum",
            "hotspots_timeline",
            "risk_distribution",
            "churn_score_distribution",
        ]
        assert len(saved) == 5
        for plot_name in expected_plots:
            assert plot_name in saved

    def test_generate_all_plots_with_prefix(self, tmp_path):
        """Test generating all plots with prefix."""
        visualizer = BaseVisualizer()

        saved = visualizer.generate_all_plots(str(tmp_path), prefix="test_", show=False)

        # All saved paths should have the prefix
        for name, path in saved.items():
            assert name.startswith("test_") or "test_" in Path(path).name


class TestIntegration:
    """Integration tests for visualizers."""

    def test_full_visualization_workflow(self):
        """Test complete workflow from data to visualization."""
        now = datetime.now()
        timedelta(days=1)

        # Create realistic data
        commits = [
            Commit(
                hash=f"abc{i:04d}",
                author=f"Author{i % 3}",
                timestamp=now - timedelta(days=i),
                message=f"Commit {i}",
                parents=[],
            )
            for i in range(10)
        ]

        changes = [
            FileChange(
                file_path="test.py",
                change_type=ChangeType.MODIFIED,
                added_lines=10,
                removed_lines=5,
                size=100,
                timestamp=now - timedelta(days=i),
            )
            for i in range(5)
        ]

        hotspot = Hotspot(
            file_path="test.py",
            churn_score=4.5,
            mutation_signatures={
                MutationType.INSERTION: 0.2,
                MutationType.SUBSTITUTION: 0.8,
            },
            risk_level=RiskLevel.MEDIUM,
            author_entropy=0.6,
            time_entropy=0.5,
            recent_commits=3,
            total_commits=5,
            first_commit=now - timedelta(days=50),
            last_commit=now,
        )

        analysis = RepositoryAnalysis(
            repo_path="/test/repo",
            commits=commits,
            files={"test.py": changes},
            hotspots=[hotspot],
            date_range=(now - timedelta(days=100), now),
            total_commits=10,
            total_files=1,
            total_additions=50,
            total_deletions=25,
        )

        # Create visualizer
        visualizer = BaseVisualizer(analysis=analysis)

        # Test entropy distribution (mock seaborn to avoid blocking)
        with patch("seaborn.histplot"), patch("matplotlib.pyplot.show"):
            fig = visualizer.plot_entropy_distribution(show=False)
            assert fig is not None

        # Test mutation spectrum
        with patch("matplotlib.pyplot.show"):
            fig = visualizer.plot_mutation_spectrum(show=False)
            assert fig is not None

        # Test risk distribution
        with patch("seaborn.histplot"), patch("matplotlib.pyplot.show"):
            fig = visualizer.plot_risk_distribution(show=False)
            assert fig is not None

        # Test all together (skip actual file save for speed)
