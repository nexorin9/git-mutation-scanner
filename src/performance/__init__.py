"""
Performance Module for Git Mutation Scanner.

Provides performance optimization tools for analyzing large Git repositories,
including batch processing, parallel processing, incremental analysis,
and streaming to minimize memory usage.
"""

from typing import Any, Optional

# Import submodules for easier access
from performance.batch_processor import BatchProcessor
from performance.incremental_analyzer import IncrementalAnalyzer
from performance.parallel_analyzer import ParallelAnalyzer, analyze_parallel
from performance.stream_analyzer import StreamAnalyzer as StreamAnalyzer
from performance.stream_analyzer import analyze_streaming

# Performance configuration
DEFAULT_CONFIG = {
    "batch_size": 100,
    "max_workers": 4,
    "use_threads": False,
    "chunk_size": 10,
    "memory_limit_mb": None,
    "enable_incremental": False,
    "incremental_cursor_dir": None,
}


class PerformanceOptimizer:
    """
    High-level performance optimizer for Git analysis.

    Combines all performance techniques:
    - Batch processing for memory management
    - Parallel processing for CPU utilization
    - Incremental analysis for repeated runs
    - Streaming for minimal memory impact

    Use this as the main entry point for optimizing large repo analysis.
    """

    def __init__(
        self,
        repo_path: str,
        config: Optional[dict] = None,
    ):
        """
        Initialize the PerformanceOptimizer.

        Args:
            repo_path: Path to the Git repository
            config: Optional configuration dict
        """
        self.repo_path = repo_path
        self.config = {**DEFAULT_CONFIG, **(config or {})}

        # Initialize analyzers
        self.batch_processor = BatchProcessor(
            repo_path=repo_path,
            batch_size=self.config["batch_size"],
            max_workers=self.config["max_workers"],
        )
        self.parallel_analyzer = ParallelAnalyzer(
            max_workers=self.config["max_workers"],
            use_threads=self.config.get("use_threads", False),
        )

        self.incremental_analyzer = None
        if self.config.get("enable_incremental"):
            cursor_dir = self.config.get("incremental_cursor_dir")
            self.incremental_analyzer = IncrementalAnalyzer(repo_path, cursor_dir)

    def analyze(
        self,
        max_commits: Optional[int] = None,
        collect_file_changes: bool = True,
        collect_hotspots: bool = True,
    ):
        """
        Analyze the repository using optimized settings.

        Args:
            max_commits: Maximum commits to process
            collect_file_changes: Whether to collect all file changes
            collect_hotspots: Whether to detect hotspots

        Returns:
            RepositoryAnalysis object
        """
        # Use incremental if enabled
        if self.incremental_analyzer:
            return self._analyze_incremental(
                max_commits=max_commits,
                collect_file_changes=collect_file_changes,
                collect_hotspots=collect_hotspots,
            )

        # Use batch processing for memory efficiency
        return self._analyze_batched(
            max_commits=max_commits,
            collect_file_changes=collect_file_changes,
            collect_hotspots=collect_hotspots,
        )

    def _analyze_batched(
        self,
        max_commits: Optional[int] = None,
        collect_file_changes: bool = True,
        collect_hotspots: bool = True,
    ):
        """Analyze using batch processing."""
        # Process in batches
        analysis = self.batch_processor.process_all_batches(
            max_commits=max_commits,
            collect_file_changes=collect_file_changes,
        )

        if collect_hotspots and collect_file_changes:
            # Detect hotspots using parallel processing
            hotspots = self.parallel_analyzer.parallel_detect_hotspots(
                analysis.files,
            )
            analysis.hotspots = list(hotspots.values())

        return analysis

    def _analyze_incremental(
        self,
        max_commits: Optional[int] = None,
        collect_file_changes: bool = True,
        collect_hotspots: bool = True,
    ):
        """Analyze incrementally (only new commits)."""
        if not self.incremental_analyzer:
            raise ValueError("Incremental analyzer not initialized")

        analysis, new_count = self.incremental_analyzer.analyze_incremental(
            collect_file_changes=collect_file_changes,
        )

        if new_count == 0:
            # No new commits, return empty analysis
            return analysis

        if collect_hotspots and collect_file_changes:
            hotspots = self.parallel_analyzer.parallel_detect_hotspots(
                analysis.files,
            )
            analysis.hotspots = list(hotspots.values())

        return analysis

    def analyze_parallel(
        self,
        file_changes: dict,
    ) -> dict:
        """
        Analyze file changes in parallel.

        Args:
            file_changes: Dict mapping file paths to changes

        Returns:
            Parallel analysis results
        """
        return analyze_parallel(
            file_changes,
            max_workers=self.config["max_workers"],
            use_threads=self.config.get("use_threads", False),
        )

    def analyze_streaming(
        self,
        mode: str = "summary",
        max_commits: Optional[int] = None,
    ) -> dict:
        """
        Analyze using streaming for minimal memory usage.

        Args:
            mode: Streaming mode ("summary" or "minimal")
            max_commits: Maximum commits to process

        Returns:
            Analysis results
        """
        return analyze_streaming(
            repo_path=self.repo_path,
            mode=mode,
            max_commits=max_commits,
            memory_limit_mb=self.config.get("memory_limit_mb"),
        )


def optimize_analyze(
    repo_path: str,
    batch_size: int = 100,
    max_workers: int = 4,
    mode: str = "batch",
    **kwargs,
) -> Any:
    """
    Convenience function for optimized analysis.

    Args:
        repo_path: Path to the Git repository
        batch_size: Batch size for batch processing
        max_workers: Number of parallel workers
        mode: Analysis mode ("batch", "parallel", "stream", or "incremental")
        **kwargs: Additional options

    Returns:
        Analysis results
    """
    if mode == "batch":
        processor = BatchProcessor(repo_path, batch_size=batch_size)
        return processor.process_all_batches(**kwargs)

    elif mode == "parallel":
        # For parallel mode, we need file changes first
        raise NotImplementedError("Parallel mode requires pre-collected file changes")

    elif mode == "stream":
        return analyze_streaming(repo_path, **kwargs)

    elif mode == "incremental":
        incremental = IncrementalAnalyzer(repo_path)
        return incremental.analyze_incremental(**kwargs)

    else:
        raise ValueError(f"Unknown mode: {mode}")
