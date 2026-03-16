"""
Hotspot Detector Module.

Detects high-risk files (hotspots) in Git repositories based on entropy,
mutation analysis, and temporal patterns. Uses biological concepts of
mutation hotspots to identify code files with high change frequency
and bug correlation potential.
"""

import statistics as stats
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Optional

from analyzers.entropy_calculator import EntropyCalculator
from analyzers.mutation_analyzer import MutationAnalyzer, MutationType
from core.models import FileChange, Hotspot, RiskLevel


@dataclass
class ChurnConfig:
    """Configuration for hotspot detection."""

    time_decay_half_life_days: float = 30.0  # Half-life for time decay
    min_changes_for_hotspot: int = 3  # Minimum changes to consider
    entropy_threshold: float = 0.5  # Minimum entropy to be a hotspot
    mutation_threshold: float = 0.4  # Minimum mutation rate
    weight_entropy: float = 0.3  # Weight for entropy in churn score
    weight_mutation: float = 0.3  # Weight for mutation frequency
    weight_recent: float = 0.2  # Weight for recent activity
    weight_author_entropy: float = 0.2  # Weight for author distribution


class HotspotDetector:
    """
    Detects high-risk files (hotspots) in Git repositories.

    A hotspot is a file with:
    - High entropy (unpredictable change patterns)
    - High mutation frequency (frequent changes)
    - Recent activity (time-decayed weight)
    - Complex mutation patterns

    Biological inspiration: Hotspots are regions of the genome
    with higher-than-average mutation rates, often associated
    with disease or evolutionary pressure.
    """

    def __init__(self, config: Optional[ChurnConfig] = None):
        """
        Initialize the HotspotDetector.

        Args:
            config: Optional configuration for detection parameters
        """
        self.config = config or ChurnConfig()
        self._file_changes: dict[str, list[FileChange]] = {}
        self._hotspots: dict[str, Hotspot] = {}
        self._entropy_calculator: Optional[EntropyCalculator] = None
        self._mutation_analyzer: Optional[MutationAnalyzer] = None

    def set_file_changes(
        self, file_changes: dict[str, list[FileChange]]
    ) -> "HotspotDetector":
        """
        Set file changes data for analysis.

        Args:
            file_changes: Dict mapping file paths to FileChange lists

        Returns:
            Self for method chaining
        """
        self._file_changes = file_changes
        self._hotspots = {}
        self._entropy_calculator = None
        self._mutation_analyzer = None
        return self

    def _calculate_time_decay_weight(
        self, timestamps: list[datetime], current_time: datetime
    ) -> float:
        """
        Calculate time-decayed weight for changes.

        Recent changes have higher weight, following exponential decay.

        Args:
            timestamps: List of change timestamps
            current_time: Reference time for decay calculation

        Returns:
            Normalized time decay weight (0-1)
        """
        if not timestamps:
            return 0.0

        # Normalize to timezone-naive
        timestamps = [self._normalize_timestamp(ts) for ts in timestamps]
        current_time = self._normalize_timestamp(current_time)

        half_life_seconds = self.config.time_decay_half_life_days * 24 * 3600

        # Calculate decay factors for each change
        weights = []
        for ts in timestamps:
            age_seconds = (current_time - ts).total_seconds()
            if age_seconds < 0:
                age_seconds = 0  # Future commits
            # Exponential decay: e^(-ln(2) * age / half_life)
            weight = 2 ** (-age_seconds / half_life_seconds)
            weights.append(weight)

        # Normalize to 0-1 range
        max_weight = len(timestamps)  # All recent = max
        if max_weight == 0:
            return 0.0

        return sum(weights) / max_weight

    def calculate_churn_score(
        self, file_path: str, analysis_time: Optional[datetime] = None
    ) -> float:
        """
        Calculate churn score for a single file.

        Churn score is a composite metric combining:
        - Entropy (change pattern randomness)
        - Mutation frequency (change count)
        - Recent activity (time-decayed weight)
        - Author entropy (distribution of contributors)

        Args:
            file_path: Path to the file
            analysis_time: Reference time for decay (default: now)

        Returns:
            Churn score (0-10)
        """
        changes = self._file_changes.get(file_path, [])

        if len(changes) < self.config.min_changes_for_hotspot:
            return 0.0

        if analysis_time is None:
            analysis_time = datetime.now()

        # Extract timestamps and authors
        timestamps = [self._normalize_timestamp(c.timestamp) for c in changes]
        authors = list(
            {
                c.commit.author if hasattr(c, "commit") and c.commit else "unknown"
                for c in changes
            }
        )

        # 1. Calculate entropy-based score
        time_entropy = self._calculate_time_entropy(timestamps)
        author_entropy = self._calculate_author_entropy(authors)

        # 2. Calculate mutation frequency score (based on change count)
        # Logarithmic scaling to avoid dominance of very high change counts
        change_count = len(changes)
        frequency_score = min(
            1.0, (change_count - self.config.min_changes_for_hotspot + 1) / 10
        )

        # 3. Calculate time-decayed score
        time_decay_score = self._calculate_time_decay_weight(timestamps, analysis_time)

        # 4. Combine scores with weights
        churn_score = (
            self.config.weight_entropy * time_entropy
            + self.config.weight_recent * time_decay_score
            + self.config.weight_author_entropy * author_entropy
            + self.config.weight_mutation * frequency_score
        )

        # Scale to 0-10 range for better readability
        return min(10.0, churn_score * 10)

    def calculate_churn_score_for_changes(
        self, changes: list[FileChange], analysis_time: Optional[datetime] = None
    ) -> float:
        """
        Calculate churn score directly from a list of file changes.
        This is used by parallel processing where changes are passed directly.

        Args:
            changes: List of FileChange objects
            analysis_time: Reference time for decay (default: now)

        Returns:
            Churn score (0-10)
        """
        if len(changes) < self.config.min_changes_for_hotspot:
            return 0.0

        if analysis_time is None:
            analysis_time = datetime.now()

        # Extract timestamps and authors
        timestamps = [self._normalize_timestamp(c.timestamp) for c in changes]
        authors = list(
            {
                c.commit.author if hasattr(c, "commit") and c.commit else "unknown"
                for c in changes
            }
        )

        # 1. Calculate entropy-based score
        time_entropy = self._calculate_time_entropy(timestamps)
        author_entropy = self._calculate_author_entropy(authors)

        # 2. Calculate mutation frequency score (based on change count)
        # Logarithmic scaling to avoid dominance of very high change counts
        change_count = len(changes)
        frequency_score = min(
            1.0, (change_count - self.config.min_changes_for_hotspot + 1) / 10
        )

        # 3. Calculate time-decayed score
        time_decay_score = self._calculate_time_decay_weight(timestamps, analysis_time)

        # 4. Combine scores with weights
        churn_score = (
            self.config.weight_entropy * time_entropy
            + self.config.weight_recent * time_decay_score
            + self.config.weight_author_entropy * author_entropy
            + self.config.weight_mutation * frequency_score
        )

        # Scale to 0-10 range for better readability
        return min(10.0, churn_score * 10)

    def _calculate_time_entropy(self, timestamps: list[datetime]) -> float:
        """Calculate time-based entropy for timestamps."""
        if len(timestamps) < 2:
            return 0.0

        # Use binning approach for time entropy
        sorted_ts = sorted(timestamps)
        total_duration = (sorted_ts[-1] - sorted_ts[0]).total_seconds()

        if total_duration == 0:
            return 0.0

        # Create 10 bins
        num_bins = min(len(timestamps), 10)
        bin_counts = [0] * num_bins

        for ts in sorted_ts:
            rel_pos = (ts - sorted_ts[0]).total_seconds() / total_duration
            bin_idx = min(int(rel_pos * num_bins), num_bins - 1)
            bin_counts[bin_idx] += 1

        # Calculate entropy
        total = sum(bin_counts)
        entropy = 0.0
        for count in bin_counts:
            if count > 0:
                p = count / total
                entropy -= p * (
                    entropy.__class__(0) if p == 0 else __import__("math").log2(p)
                )

        # Normalize
        max_entropy = __import__("math").log2(num_bins) if num_bins > 1 else 0
        return min(1.0, entropy / max_entropy) if max_entropy > 0 else 0.0

    def _calculate_author_entropy(self, authors: list[str]) -> float:
        """Calculate entropy of author distribution."""
        if len(authors) <= 1:
            return 0.0

        author_counts: dict[str, int] = defaultdict(int)
        for author in authors:
            author_counts[author] += 1

        total = len(authors)
        entropy = 0.0
        for count in author_counts.values():
            if count > 0:
                p = count / total
                entropy -= p * __import__("math").log2(p)

        # Normalize by max entropy
        max_entropy = (
            __import__("math").log2(len(author_counts)) if len(author_counts) > 1 else 0
        )
        return min(1.0, entropy / max_entropy) if max_entropy > 0 else 0.0

    def detect_hotspots(
        self, analysis_time: Optional[datetime] = None
    ) -> dict[str, Hotspot]:
        """
        Detect all hotspot files in the repository.

        A file is a hotspot if:
        - It has high entropy (unpredictable change pattern)
        - It has high mutation frequency (frequent changes)
        - Recent activity is significant

        Args:
            analysis_time: Reference time for decay calculations

        Returns:
            Dict mapping file paths to Hotspot objects
        """
        if analysis_time is None:
            analysis_time = datetime.now()

        self._hotspots = {}

        for file_path, changes in self._file_changes.items():
            if len(changes) < self.config.min_changes_for_hotspot:
                continue

            # Calculate all metrics
            churn_score = self.calculate_churn_score(file_path, analysis_time)

            if churn_score < 1.0:  # Minimum threshold for hotspot consideration
                continue

            # Get mutation signature
            mutation_signatures = self._calculate_mutation_signatures(changes)

            # Calculate entropy values
            timestamps = [self._normalize_timestamp(c.timestamp) for c in changes]
            authors = list(
                {
                    c.commit.author if hasattr(c, "commit") and c.commit else "unknown"
                    for c in changes
                }
            )

            time_entropy = self._calculate_time_entropy(timestamps)
            author_entropy = self._calculate_author_entropy(authors)

            # Calculate recent commit count (last 90 days)
            recent_cutoff = self._normalize_timestamp(analysis_time) - timedelta(
                days=90
            )
            recent_commits = sum(1 for ts in timestamps if ts > recent_cutoff)

            # Determine risk level
            risk_level = self._determine_risk_level(churn_score, mutation_signatures)

            # Calculate date range
            first_commit = min(timestamps) if timestamps else None
            last_commit = max(timestamps) if timestamps else None

            hotspot = Hotspot(
                file_path=file_path,
                churn_score=round(churn_score, 3),
                mutation_signatures=mutation_signatures,
                risk_level=risk_level,
                author_entropy=round(author_entropy, 3),
                time_entropy=round(time_entropy, 3),
                recent_commits=recent_commits,
                total_commits=len(changes),
                first_commit=first_commit,
                last_commit=last_commit,
            )

            self._hotspots[file_path] = hotspot

        return self._hotspots

    def _calculate_mutation_signatures(
        self, changes: list[FileChange]
    ) -> dict[MutationType, float]:
        """
        Calculate mutation signature for a file.

        Args:
            changes: List of FileChange objects

        Returns:
            Dict mapping MutationType to frequency (0-1)
        """
        counts: dict[MutationType, int] = defaultdict(int)
        total = len(changes)

        for change in changes:
            change_type = getattr(change, "change_type", None)
            if change_type is None:
                continue

            type_value = (
                change_type.value if hasattr(change_type, "value") else str(change_type)
            )

            if type_value in ("added", "add"):
                counts[MutationType.INSERTION] += 1
            elif type_value in ("deleted", "delete"):
                counts[MutationType.DELETION] += 1
            elif type_value in ("modified", "modify"):
                counts[MutationType.SUBSTITUTION] += 1
            elif type_value in ("copied", "copy"):
                counts[MutationType.DUPLICATION] += 1
            elif type_value in ("renamed", "rename"):
                counts[MutationType.FRAMESHIFT] += 1

        # Convert to frequencies
        signatures = {}
        for mut_type in MutationType:
            signatures[mut_type] = counts[mut_type] / total if total > 0 else 0.0

        return signatures

    def _determine_risk_level(
        self, churn_score: float, mutation_signatures: dict[MutationType, float]
    ) -> RiskLevel:
        """
        Determine risk level based on churn score and mutation patterns.

        Args:
            churn_score: Computed churn score
            mutation_signatures: Mutation type frequencies

        Returns:
            RiskLevel enum value
        """
        # Critical: Very high churn or dangerous mutation pattern
        if churn_score >= 7.0:
            return RiskLevel.CRITICAL

        # High: High churn or high deletion rate (destabilizing)
        high_deletion = mutation_signatures.get(MutationType.DELETION, 0) > 0.3
        if churn_score >= 5.0 or high_deletion:
            return RiskLevel.HIGH

        # Medium: Moderate churn
        if churn_score >= 2.0:
            return RiskLevel.MEDIUM

        # Low: Low churn
        return RiskLevel.LOW

    def _normalize_timestamp(self, ts: datetime) -> datetime:
        """
        Normalize a datetime to be timezone-naive for comparison.

        Args:
            ts: Input datetime (may be timezone-aware)

        Returns:
            Timezone-naive datetime
        """
        if ts.tzinfo is not None:
            # Convert to UTC and remove timezone info
            return ts.replace(tzinfo=None)
        return ts

    def calculate_risk_level(
        self, file_path: str, hotspot: Optional[Hotspot] = None
    ) -> RiskLevel:
        """
        Calculate risk level for a specific file.

        Args:
            file_path: Path to the file
            hotspot: Optional pre-computed Hotspot object

        Returns:
            RiskLevel enum value
        """
        if hotspot is None and file_path not in self._hotspots:
            # Recalculate if not in cache
            self.detect_hotspots()
            if file_path not in self._hotspots:
                return RiskLevel.LOW

        if hotspot is None:
            hotspot = self._hotspots[file_path]

        return hotspot.risk_level

    def get_high_risk_files(
        self, min_risk: RiskLevel = RiskLevel.MEDIUM
    ) -> list[Hotspot]:
        """
        Get files with risk level at or above threshold.

        Args:
            min_risk: Minimum risk level threshold

        Returns:
            List of Hotspot objects sorted by churn score (descending)
        """
        if not self._hotspots:
            self.detect_hotspots()

        risk_order = {
            RiskLevel.LOW: 0,
            RiskLevel.MEDIUM: 1,
            RiskLevel.HIGH: 2,
            RiskLevel.CRITICAL: 3,
        }

        min_risk_value = risk_order.get(min_risk, 1)

        high_risk = [
            h
            for h in self._hotspots.values()
            if risk_order.get(h.risk_level, 0) >= min_risk_value
        ]

        return sorted(high_risk, key=lambda x: x.churn_score, reverse=True)

    def analyze(
        self,
        file_changes: dict[str, list[FileChange]],
        analysis_time: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """
        Perform complete hotspot analysis.

        Args:
            file_changes: Dict mapping file paths to FileChange lists
            analysis_time: Reference time for calculations

        Returns:
            Complete analysis results
        """
        self.set_file_changes(file_changes)
        hotspots = self.detect_hotspots(analysis_time)

        # Calculate summary statistics
        churn_scores = [h.churn_score for h in hotspots.values()]

        summary = {
            "total_files_analyzed": len(file_changes),
            "hotspots_found": len(hotspots),
            "hotspots_by_risk": {
                "critical": sum(
                    1 for h in hotspots.values() if h.risk_level == RiskLevel.CRITICAL
                ),
                "high": sum(
                    1 for h in hotspots.values() if h.risk_level == RiskLevel.HIGH
                ),
                "medium": sum(
                    1 for h in hotspots.values() if h.risk_level == RiskLevel.MEDIUM
                ),
                "low": sum(
                    1 for h in hotspots.values() if h.risk_level == RiskLevel.LOW
                ),
            },
            "average_churn_score": round(stats.mean(churn_scores), 3)
            if churn_scores
            else 0,
            "max_churn_score": round(max(churn_scores), 3) if churn_scores else 0,
        }

        return {
            "summary": summary,
            "hotspots": {fp: h.to_dict() for fp, h in hotspots.items()},
        }

    def get_hotspot_statistics(self) -> dict[str, Any]:
        """
        Get summary statistics about detected hotspots.

        Returns:
            Dict with hotspot statistics
        """
        if not self._hotspots:
            self.detect_hotspots()

        churn_scores = [h.churn_score for h in self._hotspots.values()]

        return {
            "total_hotspots": len(self._hotspots),
            "average_churn_score": round(stats.mean(churn_scores), 3)
            if churn_scores
            else 0,
            "max_churn_score": round(max(churn_scores), 3) if churn_scores else 0,
            "min_churn_score": round(min(churn_scores), 3) if churn_scores else 0,
            "stdev_churn_score": round(stats.stdev(churn_scores), 3)
            if len(churn_scores) > 1
            else 0,
            "hotspots_by_risk": {
                "critical": sum(
                    1
                    for h in self._hotspots.values()
                    if h.risk_level == RiskLevel.CRITICAL
                ),
                "high": sum(
                    1 for h in self._hotspots.values() if h.risk_level == RiskLevel.HIGH
                ),
                "medium": sum(
                    1
                    for h in self._hotspots.values()
                    if h.risk_level == RiskLevel.MEDIUM
                ),
                "low": sum(
                    1 for h in self._hotspots.values() if h.risk_level == RiskLevel.LOW
                ),
            },
        }


def detect_hotspots(
    file_changes: dict[str, list[FileChange]],
    config: Optional[ChurnConfig] = None,
) -> dict[str, Hotspot]:
    """
    Convenience function to detect hotspots.

    Args:
        file_changes: Dict mapping file paths to FileChange lists
        config: Optional configuration

    Returns:
        Dict mapping file paths to Hotspot objects
    """
    detector = HotspotDetector(config)
    detector.set_file_changes(file_changes)
    return detector.detect_hotspots()
