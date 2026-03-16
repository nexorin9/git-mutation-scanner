"""
Base Visualizer Module for Git Mutation Scanner.

Provides fundamental visualization functionality using matplotlib and seaborn.
Includes methods for plotting entropy distributions, mutation spectra,
and hotspot timelines with biological-inspired styling.
"""

import math
from datetime import datetime
from pathlib import Path
from typing import Optional

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import seaborn as sns

from analyzers.entropy_calculator import EntropyCalculator
from analyzers.hotspot_detector import HotspotDetector
from analyzers.mutation_analyzer import MutationAnalyzer
from core.models import Hotspot, RepositoryAnalysis


class BaseVisualizer:
    """
    Base visualizer for Git mutation analysis results.

    Provides methods to create biological-inspired visualizations of
    code evolution patterns, including:
    - Entropy distributions (how chaotic changes are over time)
    - Mutation spectra (types of changes distribution)
    - Hotspot timelines (how risk evolves over time)

    Visual style uses matplotlib/seaborn with customizable themes.
    """

    def __init__(
        self,
        analysis: Optional[RepositoryAnalysis] = None,
        entropy_calculator: Optional[EntropyCalculator] = None,
        mutation_analyzer: Optional[MutationAnalyzer] = None,
        hotspot_detector: Optional[HotspotDetector] = None,
    ):
        """
        Initialize the visualizer with analysis data.

        Args:
            analysis: RepositoryAnalysis containing scan results
            entropy_calculator: Pre-configured EntropyCalculator instance
            mutation_analyzer: Pre-configured MutationAnalyzer instance
            hotspot_detector: Pre-configured HotspotDetector instance
        """
        self.analysis = analysis
        self.entropy_calculator = entropy_calculator
        self.mutation_analyzer = mutation_analyzer
        self.hotspot_detector = hotspot_detector

        # Set up visualization style
        self._setup_style()

    def _setup_style(self) -> None:
        """Configure matplotlib and seaborn styling for publication-quality plots."""
        # Use seaborn style with custom palette inspired by biological visualization
        sns.set_theme(style="whitegrid", font_scale=1.1)

        # Define a biological-inspired color palette
        self.palette = {
            "mutation_insertion": "#2ecc71",  # Green for new code
            "mutation_deletion": "#e74c3c",  # Red for removed code
            "mutation_substitution": "#3498db",  # Blue for modifications
            "mutation_duplication": "#9b59b6",  # Purple for copied code
            "mutation_renaming": "#f39c12",  # Orange for renamed files
            "risk_critical": "#c0392b",  # Dark red for critical
            "risk_high": "#e67e22",  # Orange for high
            "risk_medium": "#f1c40f",  # Yellow for medium
            "risk_low": "#27ae60",  # Green for low
            "entropy_high": "#e74c3c",  # Red for high entropy
            "entropy_medium": "#f39c12",  # Orange for medium entropy
            "entropy_low": "#2ecc71",  # Green for low entropy
        }

    def set_analysis(self, analysis: RepositoryAnalysis) -> "BaseVisualizer":
        """
        Set or update the analysis data.

        Args:
            analysis: RepositoryAnalysis to visualize

        Returns:
            Self for method chaining
        """
        self.analysis = analysis

        # Reset analyzers if analysis changes
        self.entropy_calculator = None
        self.mutation_analyzer = None
        self.hotspot_detector = None

        return self

    def _get_entropy_calculator(self) -> EntropyCalculator:
        """Get or create entropy calculator from analysis data."""
        if self.entropy_calculator:
            return self.entropy_calculator

        if not self.analysis:
            raise ValueError("Analysis data not set")

        self.entropy_calculator = EntropyCalculator(self.analysis)
        return self.entropy_calculator

    def _get_mutation_analyzer(self) -> MutationAnalyzer:
        """Get or create mutation analyzer from analysis data."""
        if self.mutation_analyzer:
            return self.mutation_analyzer

        if not self.analysis:
            raise ValueError("Analysis data not set")

        self.mutation_analyzer = MutationAnalyzer()
        self.mutation_analyzer.set_file_changes(self.analysis.files)
        return self.mutation_analyzer

    def _get_hotspot_detector(self) -> HotspotDetector:
        """Get or create hotspot detector from analysis data."""
        if self.hotspot_detector:
            return self.hotspot_detector

        if not self.analysis:
            raise ValueError("Analysis data not set")

        self.hotspot_detector = HotspotDetector()
        self.hotspot_detector.set_file_changes(self.analysis.files)
        return self.hotspot_detector

    def plot_entropy_distribution(
        self,
        output_path: Optional[str] = None,
        show: bool = True,
        title: Optional[str] = None,
        figsize: tuple[int, int] = (12, 10),
    ) -> plt.Figure:
        """
        Create a histogram visualization of entropy distributions.

        Shows four subplots:
        - Overall combined entropy distribution
        - Time entropy (change timing distribution)
        - Author entropy (contributor distribution)
        - Change type entropy (add/modify/delete distribution)

        Biological analogy: Like showing the distribution of mutation rates
        across different genes in a genome.

        Args:
            output_path: Optional path to save the figure (PNG, SVG, etc.)
            show: Whether to display the figure
            title: Custom title for the plot
            figsize: Figure size as (width, height) in inches

        Returns:
            Matplotlib figure object
        """
        entropy_calc = self._get_entropy_calculator()

        # Get entropy distributions
        dist = entropy_calc.get_entropy_distribution()
        combined_entropies = dist["combined_entropy"]

        # Create figure with subplots
        fig, axes = plt.subplots(2, 2, figsize=figsize)

        # Set title
        if title is None:
            title = "Git Mutation Entropy Distribution"
        fig.suptitle(title, fontsize=14, fontweight="bold", y=0.98)

        # 1. Overall entropy distribution
        if combined_entropies:
            sns.histplot(
                combined_entropies,
                bins=20,
                kde=True,
                ax=axes[0, 0],
                color=self.palette["entropy_medium"],
                edgecolor="black",
                alpha=0.7,
            )
            axes[0, 0].set_xlabel("Combined Entropy", fontsize=11)
            axes[0, 0].set_ylabel("File Count", fontsize=11)
            axes[0, 0].set_title(
                "Overall Entropy Distribution", fontsize=12, fontweight="bold"
            )
            axes[0, 0].axvline(
                x=sum(combined_entropies) / len(combined_entropies),
                color="red",
                linestyle="--",
                linewidth=2,
                label=f"Mean: {sum(combined_entropies) / len(combined_entropies):.3f}",
            )
            axes[0, 0].legend()
        else:
            axes[0, 0].text(
                0.5,
                0.5,
                "No data available",
                ha="center",
                va="center",
                transform=axes[0, 0].transAxes,
                fontsize=12,
            )
            axes[0, 0].set_title(
                "Overall Entropy Distribution", fontsize=12, fontweight="bold"
            )

        # 2. Time entropy distribution
        time_ent = dist["time_entropy"]
        if time_ent:
            sns.histplot(
                time_ent,
                bins=20,
                kde=True,
                ax=axes[0, 1],
                color=self.palette["entropy_low"],
                edgecolor="black",
                alpha=0.7,
            )
            axes[0, 1].set_xlabel("Time Entropy", fontsize=11)
            axes[0, 1].set_ylabel("File Count", fontsize=11)
            axes[0, 1].set_title(
                "Change Timing Entropy (Predictability)", fontsize=12, fontweight="bold"
            )
        else:
            axes[0, 1].text(
                0.5,
                0.5,
                "No data available",
                ha="center",
                va="center",
                transform=axes[0, 1].transAxes,
                fontsize=12,
            )
            axes[0, 1].set_title(
                "Change Timing Entropy", fontsize=12, fontweight="bold"
            )

        # 3. Author entropy distribution
        author_ent = dist["author_entropy"]
        if author_ent:
            sns.histplot(
                author_ent,
                bins=20,
                kde=True,
                ax=axes[1, 0],
                color=self.palette["entropy_high"],
                edgecolor="black",
                alpha=0.7,
            )
            axes[1, 0].set_xlabel("Author Entropy", fontsize=11)
            axes[1, 0].set_ylabel("File Count", fontsize=11)
            axes[1, 0].set_title(
                "Author Distribution Entropy ( Responsibility)",
                fontsize=12,
                fontweight="bold",
            )
        else:
            axes[1, 0].text(
                0.5,
                0.5,
                "No data available",
                ha="center",
                va="center",
                transform=axes[1, 0].transAxes,
                fontsize=12,
            )
            axes[1, 0].set_title(
                "Author Distribution Entropy", fontsize=12, fontweight="bold"
            )

        # 4. Change type entropy distribution
        type_ent = dist["change_type_entropy"]
        if type_ent:
            sns.histplot(
                type_ent,
                bins=20,
                kde=True,
                ax=axes[1, 1],
                color=self.palette["mutation_substitution"],
                edgecolor="black",
                alpha=0.7,
            )
            axes[1, 1].set_xlabel("Change Type Entropy", fontsize=11)
            axes[1, 1].set_ylabel("File Count", fontsize=11)
            axes[1, 1].set_title(
                "Change Type Distribution Entropy", fontsize=12, fontweight="bold"
            )
        else:
            axes[1, 1].text(
                0.5,
                0.5,
                "No data available",
                ha="center",
                va="center",
                transform=axes[1, 1].transAxes,
                fontsize=12,
            )
            axes[1, 1].set_title(
                "Change Type Distribution Entropy", fontsize=12, fontweight="bold"
            )

        plt.tight_layout()

        # Save if output path provided
        if output_path:
            fig.savefig(output_path, dpi=150, bbox_inches="tight")

        if show:
            plt.show()

        return fig

    def plot_mutation_spectrum(
        self,
        output_path: Optional[str] = None,
        show: bool = True,
        title: Optional[str] = None,
        figsize: tuple[int, int] = (10, 8),
        plot_type: str = "pie",
    ) -> plt.Figure:
        """
        Create a mutation spectrum visualization.

        Shows the distribution of mutation types across all files:
        - Insertion (green): New code added
        - Deletion (red): Code removed
        - Substitution (blue): Code modified
        - Duplication (purple): Code copied
        - Renaming (orange): Files renamed

        Biological analogy: Like a mutation spectrum showing which types
        of mutations occur most frequently in a genome.

        Args:
            output_path: Optional path to save the figure
            show: Whether to display the figure
            title: Custom title for the plot
            figsize: Figure size as (width, height)
            plot_type: "pie" for pie chart, "bar" for bar chart, "radar" for radar chart

        Returns:
            Matplotlib figure object
        """
        if not self.analysis or not self.analysis.hotspots:
            # Create empty figure with message
            fig, ax = plt.subplots(figsize=figsize)
            ax.text(
                0.5,
                0.5,
                "No mutation data available",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=14,
                fontweight="bold",
            )
            ax.set_title("Mutation Spectrum", fontsize=14, fontweight="bold")
            if output_path:
                fig.savefig(output_path, dpi=150, bbox_inches="tight")
            if show:
                plt.show()
            return fig

        # Aggregate mutation frequencies
        mutation_counts = {
            "insertion": 0,
            "deletion": 0,
            "substitution": 0,
            "duplication": 0,
            "renaming": 0,
        }

        for hotspot in self.analysis.hotspots:
            # Map Hotspot mutation_signatures to our counts
            for mut_type, freq in hotspot.mutation_signatures.items():
                type_name = (
                    mut_type.value if hasattr(mut_type, "value") else str(mut_type)
                )
                if type_name in mutation_counts:
                    mutation_counts[type_name] += int(freq * 100)

        # Filter out zero counts
        valid_types = {k: v for k, v in mutation_counts.items() if v > 0}

        if not valid_types:
            # Create empty figure
            fig, ax = plt.subplots(figsize=figsize)
            ax.text(
                0.5,
                0.5,
                "No mutation data available",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=14,
                fontweight="bold",
            )
            ax.set_title("Mutation Spectrum", fontsize=14, fontweight="bold")
            if output_path:
                fig.savefig(output_path, dpi=150, bbox_inches="tight")
            if show:
                plt.show()
            return fig

        # Create figure
        fig = plt.figure(figsize=figsize)

        if plot_type.lower() == "bar":
            # Bar chart version
            ax = fig.add_subplot(111)
            types = list(valid_types.keys())
            counts = list(valid_types.values())

            # Map types to colors
            colors = [self._get_mutation_color(t) for t in types]

            bars = ax.bar(types, counts, color=colors, edgecolor="black", alpha=0.8)
            ax.set_xlabel("Mutation Type", fontsize=12)
            ax.set_ylabel("Count", fontsize=12)
            ax.set_title(
                "Mutation Spectrum (Bar Chart)", fontsize=14, fontweight="bold"
            )

            # Add count labels on bars
            for bar, count in zip(bars, counts, strict=False):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 1,
                    str(count),
                    ha="center",
                    va="bottom",
                    fontsize=10,
                )

        elif plot_type.lower() == "radar":
            # Radar chart version - good for comparing distributions
            ax = fig.add_subplot(111, polar=True)

            categories = list(valid_types.keys())
            values = list(valid_types.values())

            # Normalize values for radar chart
            max_val = max(values) if max(values) > 0 else 1
            normalized = [v / max_val for v in values]

            # Create angle array
            angles = [
                n / float(len(categories)) * 2 * math.pi for n in range(len(categories))
            ]
            angles += angles[:1]  # Close the loop
            normalized += normalized[:1]

            # Plot
            ax.plot(
                angles,
                normalized,
                "o-",
                linewidth=2,
                color=self.palette["mutation_substitution"],
            )
            ax.fill(
                angles,
                normalized,
                alpha=0.25,
                color=self.palette["mutation_substitution"],
            )

            # Setup labels
            ax.set_xticks(angles[:-1])
            ax.set_xticklabels(categories, fontsize=11)

            # Add title
            ax.set_title(
                "Mutation Spectrum (Radar Chart)",
                fontsize=14,
                fontweight="bold",
                pad=20,
            )

            # Remove y-axis labels
            ax.yaxis.set_ticklabels([])

        else:  # Default pie chart
            ax = fig.add_subplot(111)

            # Prepare data
            labels = [self._get_mutation_label(t) for t in valid_types.keys()]
            sizes = list(valid_types.values())
            colors = [self._get_mutation_color(t) for t in valid_types.keys()]

            # Create pie chart with explosion for largest slice
            maximize = sizes.index(max(sizes))
            explode = [0.1 if i == maximize else 0 for i in range(len(sizes))]

            wedges, texts, autotexts = ax.pie(
                sizes,
                explode=explode,
                labels=labels,
                colors=colors,
                autopct="%1.1f%%",
                startangle=90,
                shadow=True,
                textprops={"fontsize": 11},
            )

            # Equal aspect ratio ensures pie is drawn as circle
            ax.axis("equal")

            ax.set_title(
                "Mutation Spectrum (Pie Chart)", fontsize=14, fontweight="bold"
            )

        plt.tight_layout()

        if output_path:
            fig.savefig(output_path, dpi=150, bbox_inches="tight")

        if show:
            plt.show()

        return fig

    def plot_hotspots_timeline(
        self,
        output_path: Optional[str] = None,
        show: bool = True,
        title: Optional[str] = None,
        figsize: tuple[int, int] = (14, 8),
        time_resolution: str = "month",
    ) -> plt.Figure:
        """
        Create a timeline visualization of hotspots over time.

        Shows:
        - Hotspot count over time
        - Average churn score over time
        - Risk level distribution over time

        Biological analogy: Like an evolutionary timeline showing
        when significant mutations occurred in a lineage.

        Args:
            output_path: Optional path to save the figure
            show: Whether to display the figure
            title: Custom title for the plot
            figsize: Figure size as (width, height)
            time_resolution: "day", "week", "month", or "year"

        Returns:
            Matplotlib figure object
        """
        if not self.analysis or not self.analysis.hotspots:
            fig, ax = plt.subplots(figsize=figsize)
            ax.text(
                0.5,
                0.5,
                "No hotspot data available",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=14,
                fontweight="bold",
            )
            ax.set_title("Hotspot Timeline", fontsize=14, fontweight="bold")
            if output_path:
                fig.savefig(output_path, dpi=150, bbox_inches="tight")
            if show:
                plt.show()
            return fig

        # Parse commits to get date ranges
        commits = self.analysis.commits if hasattr(self.analysis, "commits") else []
        if commits and hasattr(commits[0], "timestamp"):
            dates = [c.timestamp for c in commits if hasattr(c, "timestamp")]
        else:
            dates = []

        if not dates:
            fig, ax = plt.subplots(figsize=figsize)
            ax.text(
                0.5,
                0.5,
                "No timestamp data available",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=14,
                fontweight="bold",
            )
            ax.set_title("Hotspot Timeline", fontsize=14, fontweight="bold")
            if output_path:
                fig.savefig(output_path, dpi=150, bbox_inches="tight")
            if show:
                plt.show()
            return fig

        # Determine date binning based on resolution
        min(dates)
        max(dates)

        # Create figure with subplots
        fig, axes = plt.subplots(2, 2, figsize=figsize)
        fig.suptitle(
            "Hotspot Timeline Analysis", fontsize=14, fontweight="bold", y=0.98
        )

        # Helper function for binning dates
        def get_bin(date: datetime) -> datetime:
            """Get the bin date for a given date based on resolution."""
            if time_resolution == "day":
                return date.replace(hour=0, minute=0, second=0, microsecond=0)
            elif time_resolution == "week":
                return (date - datetime.timedelta(days=date.weekday())).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
            elif time_resolution == "month":
                return date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            elif time_resolution == "year":
                return date.replace(
                    month=1, day=1, hour=0, minute=0, second=0, microsecond=0
                )
            else:
                return date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # Bin hotspots by date
        hotspot_bins: dict[datetime, list[Hotspot]] = {}
        for hotspot in self.analysis.hotspots:
            if hotspot.first_commit:
                bin_date = get_bin(hotspot.first_commit)
                if bin_date not in hotspot_bins:
                    hotspot_bins[bin_date] = []
                hotspot_bins[bin_date].append(hotspot)

        # 1. Hotspot count over time
        if hotspot_bins:
            sorted_bins = sorted(hotspot_bins.keys())
            counts = [len(hotspot_bins[d]) for d in sorted_bins]

            axes[0, 0].fill_between(
                sorted_bins,
                counts,
                alpha=0.3,
                color=self.palette["risk_high"],
                label="Hotspot Count",
            )
            axes[0, 0].plot(
                sorted_bins, counts, color=self.palette["risk_high"], linewidth=2
            )
            axes[0, 0].set_xlabel("Time", fontsize=11)
            axes[0, 0].set_ylabel("Hotspot Count", fontsize=11)
            axes[0, 0].set_title(
                "Hotspot Count Over Time", fontsize=12, fontweight="bold"
            )
            axes[0, 0].legend()
            axes[0, 0].grid(True, alpha=0.3)
        else:
            axes[0, 0].text(
                0.5,
                0.5,
                "No hotspot data",
                ha="center",
                va="center",
                transform=axes[0, 0].transAxes,
                fontsize=11,
            )
            axes[0, 0].set_title(
                "Hotspot Count Over Time", fontsize=12, fontweight="bold"
            )

        # 2. Average churn score over time
        if hotspot_bins:
            avg_churns = []
            for d in sorted_bins:
                if hotspot_bins[d]:
                    avg = sum(h.churn_score for h in hotspot_bins[d]) / len(
                        hotspot_bins[d]
                    )
                    avg_churns.append(avg)
                else:
                    avg_churns.append(0)

            axes[0, 1].fill_between(
                sorted_bins,
                avg_churns,
                alpha=0.3,
                color=self.palette["risk_critical"],
                label="Avg Churn Score",
            )
            axes[0, 1].plot(
                sorted_bins,
                avg_churns,
                color=self.palette["risk_critical"],
                linewidth=2,
            )
            axes[0, 1].set_xlabel("Time", fontsize=11)
            axes[0, 1].set_ylabel("Average Churn Score", fontsize=11)
            axes[0, 1].set_title(
                "Average Churn Score Over Time", fontsize=12, fontweight="bold"
            )
            axes[0, 1].legend()
            axes[0, 1].grid(True, alpha=0.3)
        else:
            axes[0, 1].text(
                0.5,
                0.5,
                "No data available",
                ha="center",
                va="center",
                transform=axes[0, 1].transAxes,
                fontsize=11,
            )
            axes[0, 1].set_title(
                "Average Churn Score Over Time", fontsize=12, fontweight="bold"
            )

        # 3. Risk level distribution over time (stacked bar)
        risk_colors = {
            "critical": self.palette["risk_critical"],
            "high": self.palette["risk_high"],
            "medium": self.palette["risk_medium"],
            "low": self.palette["risk_low"],
        }

        if hotspot_bins:
            risk_counts = {level: [] for level in risk_colors.keys()}
            for d in sorted_bins:
                counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
                for h in hotspot_bins[d]:
                    risk_key = (
                        h.risk_level.value
                        if hasattr(h.risk_level, "value")
                        else str(h.risk_level)
                    )
                    if risk_key in counts:
                        counts[risk_key] += 1
                for level in risk_counts:
                    risk_counts[level].append(counts[level])

            axes[1, 0].stackplot(
                sorted_bins,
                risk_counts.values(),
                labels=risk_counts.keys(),
                colors=risk_colors.values(),
                alpha=0.7,
            )
            axes[1, 0].set_xlabel("Time", fontsize=11)
            axes[1, 0].set_ylabel("Count", fontsize=11)
            axes[1, 0].set_title(
                "Risk Level Distribution Over Time", fontsize=12, fontweight="bold"
            )
            axes[1, 0].legend(loc="upper left")
            axes[1, 0].grid(True, alpha=0.3)
        else:
            axes[1, 0].text(
                0.5,
                0.5,
                "No risk data available",
                ha="center",
                va="center",
                transform=axes[1, 0].transAxes,
                fontsize=11,
            )
            axes[1, 0].set_title(
                "Risk Level Distribution Over Time", fontsize=12, fontweight="bold"
            )

        # 4. Cumulative hotspot count
        if hotspot_bins and counts:
            cumulative = []
            total = 0
            for c in counts:
                total += c
                cumulative.append(total)

            axes[1, 1].fill_between(
                sorted_bins,
                cumulative,
                alpha=0.3,
                color=self.palette["mutation_substitution"],
                label="Cumulative",
            )
            axes[1, 1].plot(
                sorted_bins,
                cumulative,
                color=self.palette["mutation_substitution"],
                linewidth=2,
            )
            axes[1, 1].set_xlabel("Time", fontsize=11)
            axes[1, 1].set_ylabel("Cumulative Count", fontsize=11)
            axes[1, 1].set_title(
                "Cumulative Hotspot count", fontsize=12, fontweight="bold"
            )
            axes[1, 1].legend()
            axes[1, 1].grid(True, alpha=0.3)
        else:
            axes[1, 1].text(
                0.5,
                0.5,
                "No data available",
                ha="center",
                va="center",
                transform=axes[1, 1].transAxes,
                fontsize=11,
            )
            axes[1, 1].set_title(
                "Cumulative Hotspot count", fontsize=12, fontweight="bold"
            )

        # Format x-axis with better date labels
        for ax in axes.flat:
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
            ax.xaxis.set_major_locator(
                mdates.MonthLocator(interval=max(1, len(sorted_bins) // 10))
            )
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha="right")

        plt.tight_layout()

        if output_path:
            fig.savefig(output_path, dpi=150, bbox_inches="tight")

        if show:
            plt.show()

        return fig

    def plot_risk_distribution(
        self,
        output_path: Optional[str] = None,
        show: bool = True,
        title: Optional[str] = None,
        figsize: tuple[int, int] = (10, 6),
    ) -> plt.Figure:
        """
        Create a risk level distribution visualization.

        Shows the distribution of files across different risk levels
        (critical, high, medium, low) as a bar chart and pie chart side by side.

        Args:
            output_path: Optional path to save the figure
            show: Whether to display the figure
            title: Custom title for the plot
            figsize: Figure size as (width, height)

        Returns:
            Matplotlib figure object
        """
        if not self.analysis or not self.analysis.hotspots:
            fig, ax = plt.subplots(figsize=figsize)
            ax.text(
                0.5,
                0.5,
                "No hotspot data available",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=14,
                fontweight="bold",
            )
            ax.set_title("Risk Distribution", fontsize=14, fontweight="bold")
            if output_path:
                fig.savefig(output_path, dpi=150, bbox_inches="tight")
            if show:
                plt.show()
            return fig

        # Count hotspots by risk level
        risk_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for hotspot in self.analysis.hotspots:
            risk_key = (
                hotspot.risk_level.value
                if hasattr(hotspot.risk_level, "value")
                else str(hotspot.risk_level)
            )
            if risk_key in risk_counts:
                risk_counts[risk_key] += 1

        # Create side-by-side bar and pie charts
        fig, axes = plt.subplots(1, 2, figsize=figsize)
        fig.suptitle(
            title or "Risk Distribution Analysis",
            fontsize=14,
            fontweight="bold",
            y=0.95,
        )

        # Bar chart
        categories = list(risk_counts.keys())
        values = list(risk_counts.values())

        colors = [self.palette.get(f"risk_{c}", "#999999") for c in categories]

        bars = axes[0].bar(
            categories, values, color=colors, edgecolor="black", alpha=0.8
        )
        axes[0].set_xlabel("Risk Level", fontsize=12)
        axes[0].set_ylabel("File Count", fontsize=12)
        axes[0].set_title("Distribution by Risk Level", fontsize=12, fontweight="bold")

        # Add value labels on bars
        for bar, value in zip(bars, values, strict=False):
            axes[0].text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.5,
                str(value),
                ha="center",
                va="bottom",
                fontsize=11,
                fontweight="bold",
            )

        # Pie chart
        pie_categories = [c for c, v in risk_counts.items() if v > 0]
        pie_values = [risk_counts[c] for c in pie_categories]
        pie_colors = [self.palette.get(f"risk_{c}", "#999999") for c in pie_categories]
        pie_labels = [
            f"{c.capitalize()} ({v})"
            for c, v in zip(pie_categories, pie_values, strict=False)
        ]

        axes[1].pie(
            pie_values,
            labels=pie_labels,
            colors=pie_colors,
            autopct="%1.1f%%",
            startangle=90,
            shadow=True,
            textprops={"fontsize": 10},
        )
        axes[1].set_title("Risk Level Breakdown", fontsize=12, fontweight="bold")
        axes[1].axis("equal")

        plt.tight_layout()

        if output_path:
            fig.savefig(output_path, dpi=150, bbox_inches="tight")

        if show:
            plt.show()

        return fig

    def plot_churn_score_distribution(
        self,
        output_path: Optional[str] = None,
        show: bool = True,
        title: Optional[str] = None,
        figsize: tuple[int, int] = (10, 6),
    ) -> plt.Figure:
        """
        Create a churn score distribution visualization.

        Shows the distribution of churn scores across files with:
        - Histogram of scores
        - Cumulative distribution
        - Risk level thresholds marked

        Args:
            output_path: Optional path to save the figure
            show: Whether to display the figure
            title: Custom title for the plot
            figsize: Figure size as (width, height)

        Returns:
            Matplotlib figure object
        """
        if not self.analysis or not self.analysis.hotspots:
            fig, ax = plt.subplots(figsize=figsize)
            ax.text(
                0.5,
                0.5,
                "No hotspot data available",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=14,
                fontweight="bold",
            )
            ax.set_title("Churn Score Distribution", fontsize=14, fontweight="bold")
            if output_path:
                fig.savefig(output_path, dpi=150, bbox_inches="tight")
            if show:
                plt.show()
            return fig

        # Get churn scores
        churn_scores = [h.churn_score for h in self.analysis.hotspots]

        # Create figure with subplots
        fig, axes = plt.subplots(1, 2, figsize=figsize)
        fig.suptitle(
            title or "Churn Score Distribution", fontsize=14, fontweight="bold", y=0.95
        )

        # Histogram
        sns.histplot(
            churn_scores,
            bins=20,
            kde=True,
            ax=axes[0],
            color=self.palette["risk_high"],
            edgecolor="black",
            alpha=0.7,
        )
        axes[0].set_xlabel("Churn Score", fontsize=12)
        axes[0].set_ylabel("File Count", fontsize=12)
        axes[0].set_title(
            "Distribution of Churn Scores", fontsize=12, fontweight="bold"
        )

        # Add risk level thresholds
        axes[0].axvline(
            x=2.0,
            color="green",
            linestyle="--",
            linewidth=1,
            label="Low~Medium threshold",
        )
        axes[0].axvline(
            x=5.0,
            color="orange",
            linestyle="--",
            linewidth=1,
            label="Medium~High threshold",
        )
        axes[0].axvline(
            x=7.0,
            color="red",
            linestyle="--",
            linewidth=1,
            label="High~Critical threshold",
        )
        axes[0].legend(fontsize=9)

        # Box plot
        axes[1].boxplot(
            churn_scores,
            vert=True,
            patch_artist=True,
            boxprops={"facecolor": self.palette["risk_high"], "alpha": 0.7},
            capprops={"color": "black"},
            whiskerprops={"color": "black"},
            medianprops={"color": "red", "linewidth": 2},
        )
        axes[1].set_ylabel("Churn Score", fontsize=12)
        axes[1].set_title("Churn Score Box Plot", fontsize=12, fontweight="bold")

        # Add statistics text
        mean_score = sum(churn_scores) / len(churn_scores) if churn_scores else 0
        median_score = (
            sorted(churn_scores)[len(churn_scores) // 2] if churn_scores else 0
        )
        axes[1].text(
            0.5,
            0.95,
            f"Mean: {mean_score:.2f}\nMedian: {median_score:.2f}",
            transform=axes[1].transAxes,
            va="top",
            ha="center",
            bbox={"boxstyle": "round", "facecolor": "wheat", "alpha": 0.5},
        )

        plt.tight_layout()

        if output_path:
            fig.savefig(output_path, dpi=150, bbox_inches="tight")

        if show:
            plt.show()

        return fig

    def _get_mutation_color(self, mutation_type: str) -> str:
        """Get color for a mutation type."""
        type_mapping = {
            "insertion": "mutation_insertion",
            "added": "mutation_insertion",
            "deletion": "mutation_deletion",
            "deleted": "mutation_deletion",
            "substitution": "mutation_substitution",
            "modified": "mutation_substitution",
            "duplication": "mutation_duplication",
            "copied": "mutation_duplication",
            "renaming": "mutation_renaming",
            "renamed": "mutation_renaming",
        }
        key = type_mapping.get(mutation_type.lower(), "mutation_substitution")
        return self.palette.get(key, "#999999")

    def _get_mutation_label(self, mutation_type: str) -> str:
        """Get display label for a mutation type."""
        labels = {
            "insertion": "Insertion (Add)",
            "added": "Insertion (Add)",
            "deletion": "Deletion (Remove)",
            "deleted": "Deletion (Remove)",
            "substitution": "Substitution (Modify)",
            "modified": "Substitution (Modify)",
            "duplication": "Duplication (Copy)",
            "copied": "Duplication (Copy)",
            "renaming": "Renaming",
            "renamed": "Renaming",
        }
        return labels.get(mutation_type.lower(), mutation_type)

    def generate_all_plots(
        self,
        output_dir: str,
        prefix: str = "",
        show: bool = False,
    ) -> dict[str, str]:
        """
        Generate all available plots and save them to a directory.

        Args:
            output_dir: Directory to save plots
            prefix: Filename prefix
            show: Whether to display plots after saving

        Returns:
            Dict mapping plot name to saved file path
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        saved_plots: dict[str, str] = {}

        # Generate each plot
        plots_config = [
            (
                "entropy_distribution",
                self.plot_entropy_distribution,
                {
                    "output_path": output_path / f"{prefix}entropy_distribution.png",
                    "show": False,
                },
            ),
            (
                "mutation_spectrum",
                self.plot_mutation_spectrum,
                {
                    "output_path": output_path / f"{prefix}mutation_spectrum.png",
                    "show": False,
                },
            ),
            (
                "hotspots_timeline",
                self.plot_hotspots_timeline,
                {
                    "output_path": output_path / f"{prefix}hotspots_timeline.png",
                    "show": False,
                },
            ),
            (
                "risk_distribution",
                self.plot_risk_distribution,
                {
                    "output_path": output_path / f"{prefix}risk_distribution.png",
                    "show": False,
                },
            ),
            (
                "churn_score_distribution",
                self.plot_churn_score_distribution,
                {
                    "output_path": output_path
                    / f"{prefix}churn_score_distribution.png",
                    "show": False,
                },
            ),
        ]

        for name, plot_func, kwargs in plots_config:
            try:
                plot_func(**kwargs)
                saved_plots[name] = str(kwargs["output_path"])
                # Close figures after each plot to free resources
                import matplotlib.pyplot as plt

                plt.close("all")
            except Exception as e:
                print(f"Warning: Could not generate plot '{name}': {e}")

        return saved_plots
