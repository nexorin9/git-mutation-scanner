"""
Entropy Calculator Module.

Calculates entropy metrics for Git repository files, measuring the
randomness and complexity of code changes over time.
"""

import math
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

import matplotlib.pyplot as plt
import seaborn as sns

from core.models import FileChange, RepositoryAnalysis


@dataclass
class EntropyResult:
    """Result of entropy calculation for a file."""

    file_path: str
    time_entropy: float  # Shannon entropy of change timing
    author_entropy: float  # Shannon entropy of author distribution
    change_type_entropy: float  # Shannon entropy of change type distribution
    combined_entropy: float  # Combined entropy score
    total_changes: int


class EntropyCalculator:
    """
    Calculates entropy metrics for Git repository files.

    Modelled after biological entropy - the measure of disorder or
    randomness in a system. In code, high entropy files have unpredictable,
    chaotic change patterns.
    """

    def __init__(self, analysis: Optional[RepositoryAnalysis] = None):
        """
        Initialize the EntropyCalculator.

        Args:
            analysis: Optional RepositoryAnalysis to pre-load data
        """
        self.analysis = analysis
        self._file_changes: dict[str, list[FileChange]] = {}
        self._commits: list[datetime] = []

        if analysis:
            # Handle both real RepositoryAnalysis and mock objects
            if isinstance(analysis.files, dict):
                self._file_changes = analysis.files
            elif hasattr(analysis, "files"):
                self._file_changes = {}
            if hasattr(analysis, "commits"):
                self._commits = [
                    c.timestamp for c in analysis.commits if hasattr(c, "timestamp")
                ]

    def _shannon_entropy(self, probabilities: list[float]) -> float:
        """
        Calculate Shannon entropy from a list of probabilities.

        H = -Σ(p_i * log2(p_i))

        Args:
            probabilities: List of probabilities (must sum to 1)

        Returns:
            Shannon entropy value (0 to infinity)
        """
        entropy = 0.0
        for p in probabilities:
            if p > 0:  # Avoid log(0)
                entropy -= p * math.log2(p)
        return entropy

    def _normalize_entropy(self, entropy: float, max_entropy: float) -> float:
        """
        Normalize entropy to 0-1 range.

        Args:
            entropy: Raw entropy value
            max_entropy: Maximum possible entropy for this distribution

        Returns:
            Normalized entropy between 0 and 1
        """
        if max_entropy == 0:
            return 0.0
        return entropy / max_entropy

    def calculate_file_entropy(self, file_path: str) -> EntropyResult:
        """
        Calculate entropy metrics for a single file.

        Measures:
        - Time entropy: How evenly changes are distributed over time
        - Author entropy: How many different authors changed the file
        - Change type entropy: Distribution of add/modify/delete operations

        Args:
            file_path: Path to the file

        Returns:
            EntropyResult with all entropy metrics
        """
        changes = self._file_changes.get(file_path, [])
        if not changes:
            return EntropyResult(
                file_path=file_path,
                time_entropy=0.0,
                author_entropy=0.0,
                change_type_entropy=0.0,
                combined_entropy=0.0,
                total_changes=0,
            )

        # Time entropy: calculate time intervals between changes
        timestamps = sorted([c.timestamp for c in changes])
        time_entropy = 0.0
        time_entropy_norm = 0.0
        if len(timestamps) > 1:
            # Calculate intervals between consecutive changes
            intervals = []
            for i in range(1, len(timestamps)):
                interval = (timestamps[i] - timestamps[i - 1]).total_seconds()
                intervals.append(interval)

            # Normalize intervals to probabilities
            total_interval = sum(intervals)
            if total_interval > 0:
                # Use slide window to create bins for entropy calculation
                time_entropy = self._calculate_time_entropy_bin(timestamps)

        # Normalize time entropy using max possible for our bin count
        # With up to 10 bins, max entropy is log2(10) ≈ 3.32
        max_time_entropy = (
            math.log2(min(len(timestamps), 10)) if len(timestamps) > 1 else 0
        )
        if max_time_entropy > 0:
            time_entropy_norm = self._normalize_entropy(time_entropy, max_time_entropy)

        # Author entropy: distribution of authors
        authors = [
            c.commit.author if hasattr(c, "commit") and c.commit else "unknown"
            for c in changes
        ]
        author_counts = Counter(authors)
        author_probs = [count / len(changes) for count in author_counts.values()]
        num_authors = len(author_counts)
        max_author_entropy = math.log2(num_authors) if num_authors > 1 else 0
        author_entropy = self._shannon_entropy(author_probs)
        author_entropy_norm = self._normalize_entropy(
            author_entropy, max_author_entropy
        )

        # Change type entropy: distribution of change types
        change_types = [c.change_type for c in changes]
        type_counts = Counter(change_types)
        type_probs = [count / len(changes) for count in type_counts.values()]
        num_types = len(type_counts)
        max_type_entropy = math.log2(num_types) if num_types > 1 else 0
        change_type_entropy = self._shannon_entropy(type_probs)
        change_type_entropy_norm = self._normalize_entropy(
            change_type_entropy, max_type_entropy
        )

        # Combined entropy: weighted average
        # Give higher weight to time entropy as it indicates stability
        combined_entropy = (
            0.4 * time_entropy_norm
            + 0.3 * author_entropy_norm
            + 0.3 * change_type_entropy_norm
        )

        return EntropyResult(
            file_path=file_path,
            time_entropy=time_entropy_norm,
            author_entropy=author_entropy_norm,
            change_type_entropy=change_type_entropy_norm,
            combined_entropy=combined_entropy,
            total_changes=len(changes),
        )

    def _calculate_time_entropy_bin(self, timestamps: list[datetime]) -> float:
        """
        Calculate time entropy using time bins.

        Divides the time period into bins and calculates entropy
        of changes per bin.

        Args:
            timestamps: Sorted list of timestamps

        Returns:
            Normalized time entropy
        """
        if len(timestamps) < 2:
            return 0.0

        # Use number of changes to determine bin count
        # More changes = more granular bins
        num_changes = len(timestamps)
        num_bins = min(num_changes, 10)  # Max 10 bins

        if num_bins < 2:
            return 0.0

        # Create time bins
        min_time = timestamps[0]
        max_time = timestamps[-1]
        total_duration = (max_time - min_time).total_seconds()

        if total_duration == 0:
            return 0.0

        # Distribute timestamps into bins
        bin_counts = [0] * num_bins
        for ts in timestamps:
            # Calculate relative position
            rel_pos = (ts - min_time).total_seconds() / total_duration
            bin_idx = min(int(rel_pos * num_bins), num_bins - 1)
            bin_counts[bin_idx] += 1

        # Calculate entropy from bin distribution
        bin_probs = [count / num_changes for count in bin_counts]
        max_entropy = math.log2(num_bins)
        entropy = self._shannon_entropy(bin_probs)

        return self._normalize_entropy(entropy, max_entropy)

    def calculate_author_entropy(self, file_path: str) -> float:
        """
        Calculate author entropy for a file.

        High author entropy means many different authors changed the file,
        indicating shared responsibility or lack of clear ownership.

        Args:
            file_path: Path to the file

        Returns:
            Normalized author entropy (0-1)
        """
        result = self.calculate_file_entropy(file_path)
        return result.author_entropy

    def calculate_change_type_entropy(self, file_path: str) -> float:
        """
        Calculate change type entropy for a file.

        High change type entropy means the file sees all types of changes
        (adds, modifies, deletes) relatively evenly.

        Args:
            file_path: Path to the file

        Returns:
            Normalized change type entropy (0-1)
        """
        result = self.calculate_file_entropy(file_path)
        return result.change_type_entropy

    def calculate_repository_entropy(self) -> dict[str, EntropyResult]:
        """
        Calculate entropy for all files in the repository.

        Returns:
            Dict mapping file paths to EntropyResult
        """
        results = {}
        for file_path in self._file_changes.keys():
            results[file_path] = self.calculate_file_entropy(file_path)
        return results

    def get_entropy_distribution(self) -> dict[str, list[float]]:
        """
        Get entropy values across all files for statistical analysis.

        Returns:
            Dict with lists of entropy values
        """
        results = self.calculate_repository_entropy()

        return {
            "time_entropy": [r.time_entropy for r in results.values()],
            "author_entropy": [r.author_entropy for r in results.values()],
            "change_type_entropy": [r.change_type_entropy for r in results.values()],
            "combined_entropy": [r.combined_entropy for r in results.values()],
        }

    def plot_entropy_distribution(
        self, output_path: Optional[str] = None
    ) -> plt.Figure:
        """
        Create a histogram visualization of entropy distributions.

        Args:
            output_path: Optional path to save the figure

        Returns:
            Matplotlib figure object
        """
        dist = self.get_entropy_distribution()
        entropies = dist["combined_entropy"]

        if not entropies:
            # Create empty figure
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.text(
                0.5,
                0.5,
                "No data available",
                ha="center",
                va="center",
                transform=ax.transAxes,
            )
            if output_path:
                fig.savefig(output_path, dpi=150, bbox_inches="tight")
            return fig

        # Create figure with subplots
        fig, axes = plt.subplots(2, 2, figsize=(12, 10))
        fig.suptitle(
            "Git Mutation Entropy Distribution", fontsize=14, fontweight="bold"
        )

        # Overall entropy distribution
        sns.histplot(entropies, bins=20, kde=True, ax=axes[0, 0], color="skyblue")
        axes[0, 0].set_xlabel("Combined Entropy")
        axes[0, 0].set_ylabel("File Count")
        axes[0, 0].set_title("Overall Entropy Distribution")

        # Time entropy distribution
        time_ent = dist["time_entropy"]
        if time_ent:
            sns.histplot(time_ent, bins=20, kde=True, ax=axes[0, 1], color="lightgreen")
            axes[0, 1].set_xlabel("Time Entropy")
            axes[0, 1].set_ylabel("File Count")
            axes[0, 1].set_title("Change Timing Entropy")

        # Author entropy distribution
        author_ent = dist["author_entropy"]
        if author_ent:
            sns.histplot(
                author_ent, bins=20, kde=True, ax=axes[1, 0], color="lightcoral"
            )
            axes[1, 0].set_xlabel("Author Entropy")
            axes[1, 0].set_ylabel("File Count")
            axes[1, 0].set_title("Author Distribution Entropy")

        # Change type entropy distribution
        type_ent = dist["change_type_entropy"]
        if type_ent:
            sns.histplot(type_ent, bins=20, kde=True, ax=axes[1, 1], color="plum")
            axes[1, 1].set_xlabel("Change Type Entropy")
            axes[1, 1].set_ylabel("File Count")
            axes[1, 1].set_title("Change Type Distribution Entropy")

        plt.tight_layout()

        if output_path:
            fig.savefig(output_path, dpi=150, bbox_inches="tight")

        return fig

    def get_high_entropy_files(self, threshold: float = 0.7) -> list[EntropyResult]:
        """
        Get files with entropy above threshold.

        Args:
            threshold: Minimum combined entropy to qualify as high

        Returns:
            List of EntropyResult for high-entropy files
        """
        results = self.calculate_repository_entropy()
        high_entropy = [r for r in results.values() if r.combined_entropy >= threshold]
        return sorted(high_entropy, key=lambda x: x.combined_entropy, reverse=True)

    def analyze(self, analysis: Optional[RepositoryAnalysis] = None) -> dict[str, Any]:
        """
        Perform complete entropy analysis.

        Args:
            analysis: Optional RepositoryAnalysis (uses instance if not provided)

        Returns:
            Dict with analysis results
        """
        if analysis:
            self.analysis = analysis
            self._file_changes = analysis.files

        results = self.calculate_repository_entropy()
        distribution = self.get_entropy_distribution()

        return {
            "files_analyzed": len(results),
            "average_entropy": sum(r.combined_entropy for r in results.values())
            / len(results)
            if results
            else 0,
            "max_entropy": max(
                (r.combined_entropy for r in results.values()), default=0
            ),
            "min_entropy": min(
                (r.combined_entropy for r in results.values()), default=0
            ),
            "high_entropy_files": self.get_high_entropy_files(),
            "distributions": distribution,
        }
