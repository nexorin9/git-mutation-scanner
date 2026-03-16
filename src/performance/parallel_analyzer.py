"""
Parallel Analyzer Module.

Uses multiprocessing to parallelize file analysis for large repositories,
dramatically speeding up processing on multi-core systems.
"""

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from multiprocessing import cpu_count
from typing import Any, Optional

from analyzers.hotspot_detector import ChurnConfig, HotspotDetector
from core.models import FileChange


class ParallelAnalyzer:
    """
    Parallelizes analysis across multiple CPU cores.

    Uses a worker pool to process files in parallel, then combines
    results. Effective for CPU-bound operations like entropy and
    hotspot calculation.

    Biological inspiration: Like parallel transcription in cells,
    multiple analysis operations happen simultaneously.
    """

    def __init__(
        self,
        max_workers: Optional[int] = None,
        chunk_size: int = 10,
        use_threads: bool = False,
    ):
        """
        Initialize the ParallelAnalyzer.

        Args:
            max_workers: Maximum parallel workers (None = auto-detect)
            chunk_size: Number of files per worker chunk
            use_threads: Use ThreadPoolExecutor instead of ProcessPoolExecutor
        """
        self.max_workers = max_workers or max(1, cpu_count() - 1)
        self.chunk_size = chunk_size
        self.use_threads = use_threads

    def _get_executor(self):
        """Get the appropriate executor based on configuration."""
        if self.use_threads:
            return ThreadPoolExecutor(max_workers=self.max_workers)
        return ProcessPoolExecutor(max_workers=self.max_workers)

    def parallel_process_files(
        self,
        file_changes: dict[str, list[FileChange]],
        process_func,
        desc: str = "Processing",
    ) -> dict[str, Any]:
        """
        Process files in parallel using a provided function.

        Args:
            file_changes: Dict mapping file paths to their changes
            process_func: Function to apply to each file's changes
            desc: Description for progress display

        Returns:
            Dict mapping file paths to results
        """
        if not file_changes:
            return {}

        # Single-file case: use single processing for small datasets
        if len(file_changes) < self.chunk_size * 2:
            results = {}
            for file_path, changes in file_changes.items():
                results[file_path] = process_func(file_path, changes)
            return results

        # Prepare data for parallel processing
        items = list(file_changes.items())

        # Determine executor type
        Executor = ThreadPoolExecutor if self.use_threads else ProcessPoolExecutor

        results = {}
        with Executor(max_workers=self.max_workers) as executor:
            # Submit all tasks
            future_to_file = {
                executor.submit(process_func, path, changes): path
                for path, changes in items
            }

            # Collect results as they complete
            completed = 0
            for future in as_completed(future_to_file):
                file_path = future_to_file[future]
                try:
                    results[file_path] = future.result()
                except Exception as e:
                    results[file_path] = {"error": str(e)}
                completed += 1

        return results

    def parallel_calculate_churn_scores(
        self,
        file_changes: dict[str, list[FileChange]],
        config: Optional[ChurnConfig] = None,
        analysis_time: Optional[Any] = None,
    ) -> dict[str, float]:
        """
        Calculate churn scores for files in parallel.

        Args:
            file_changes: Dict mapping file paths to changes
            config: ChurnConfig for hotspot detection
            analysis_time: Reference time for calculations

        Returns:
            Dict mapping file paths to churn scores
        """
        detector = HotspotDetector(config)

        def process_churn(
            file_path: str, changes: list[FileChange]
        ) -> tuple[str, float]:
            return file_path, detector.calculate_churn_score_for_changes(
                changes, analysis_time
            )

        results = self.parallel_process_files(
            file_changes,
            process_churn,
            "Calculating churn scores",
        )

        # Filter to only include files with valid float scores
        # Results should be already tuples, extract the float value
        return {
            k: (v[1] if isinstance(v, tuple) and len(v) >= 2 else v)
            for k, v in results.items()
            if isinstance(v, tuple) and len(v) >= 2 and isinstance(v[1], float)
        }

    def parallel_calculate_entropy(
        self,
        file_changes: dict[str, list[FileChange]],
    ) -> dict[str, float]:
        """
        Calculate combined entropy for files in parallel.

        Args:
            file_changes: Dict mapping file paths to changes

        Returns:
            Dict mapping file paths to entropy values
        """

        def process_entropy(
            file_path: str, changes: list[FileChange]
        ) -> tuple[str, float]:
            if not changes:
                return file_path, 0.0

            # Calculate simple entropy metric
            try:
                import math

                # Time entropy approximation
                timestamps = [c.timestamp for c in changes if hasattr(c, "timestamp")]
                if len(timestamps) < 2:
                    return file_path, 0.0

                # Simple entropy based on time interval distribution
                sorted_ts = sorted(timestamps)
                intervals = [
                    (sorted_ts[i + 1] - sorted_ts[i]).total_seconds()
                    for i in range(len(sorted_ts) - 1)
                ]

                if not intervals:
                    return file_path, 0.0

                total = sum(intervals)
                if total == 0:
                    return file_path, 0.0

                probs = [i / total for i in intervals]
                entropy = -sum(p * math.log2(p) for p in probs if p > 0)

                # Normalize
                max_entropy = math.log2(len(intervals)) if len(intervals) > 1 else 1
                normalized = min(1.0, entropy / max_entropy) if max_entropy > 0 else 0

                return file_path, normalized

            except Exception:
                return file_path, 0.0

        results = self.parallel_process_files(
            file_changes,
            process_entropy,
            "Calculating entropy",
        )

        # Results are tuples (file_path, float), extract the float
        return {
            k: (v[1] if isinstance(v, tuple) and len(v) >= 2 else v)
            for k, v in results.items()
            if isinstance(v, tuple) and len(v) >= 2 and isinstance(v[1], float)
        }

    def parallel_calculate_mutation_signatures(
        self,
        file_changes: dict[str, list[FileChange]],
    ) -> dict[str, dict[str, float]]:
        """
        Calculate mutation signatures for files in parallel.

        Args:
            file_changes: Dict mapping file paths to changes

        Returns:
            Dict mapping file paths to mutation signature dicts
        """

        def process_mutation(
            file_path: str, changes: list[FileChange]
        ) -> tuple[str, dict[str, float]]:
            if not changes:
                return file_path, {"total": 0}

            counts = {
                "insertion": 0,
                "deletion": 0,
                "substitution": 0,
                "_duplication": 0,
                "renaming": 0,
            }

            for change in changes:
                type_value = getattr(change, "change_type", None)
                if type_value is None:
                    continue

                type_str = (
                    type_value.value
                    if hasattr(type_value, "value")
                    else str(type_value)
                )

                if type_str in ("added", "add"):
                    counts["insertion"] += 1
                elif type_str in ("deleted", "delete"):
                    counts["deletion"] += 1
                elif type_str in ("modified", "modify"):
                    counts["substitution"] += 1
                elif type_str in ("copied", "copy"):
                    counts["_duplication"] += 1
                elif type_str in ("renamed", "rename"):
                    counts["renaming"] += 1

            total = len(changes)
            return file_path, {k: v / total for k, v in counts.items()}

        results = self.parallel_process_files(
            file_changes,
            process_mutation,
            "Calculating mutation signatures",
        )

        # Results are tuples (file_path, dict), extract the dict
        return {
            k: (v[1] if isinstance(v, tuple) and len(v) >= 2 else v)
            for k, v in results.items()
            if isinstance(v, tuple) and len(v) >= 2 and isinstance(v[1], dict)
        }

    def parallel_detect_hotspots(
        self,
        file_changes: dict[str, list[FileChange]],
        config: Optional[ChurnConfig] = None,
    ) -> dict[str, Any]:
        """
        Detect hotspots in parallel.

        This uses a simplified parallel approach where we parallelize
        the churn score calculation but keep the full hotspot detection
        sequential for correctness.

        Args:
            file_changes: Dict mapping file paths to changes
            config: ChurnConfig for hotspot detection

        Returns:
            Dict mapping file paths to hotspot info
        """
        if not file_changes:
            return {}

        # Get churn scores in parallel
        churn_scores = self.parallel_calculate_churn_scores(file_changes, config)

        # apenas detect hotspots for files above threshold
        min_score = 1.0
        high_churn_files = {
            fp: score for fp, score in churn_scores.items() if score >= min_score
        }

        # Get details for high-churn files (can be parallel too)
        def get_hotspot_details(
            file_path: str, changes: list[FileChange]
        ) -> Optional[dict[str, Any]]:
            if len(changes) < 3:
                return None

            # Simple hotspot info
            scores = churn_scores.get(file_path, 0)
            if scores < min_score:
                return None

            return {
                "file_path": file_path,
                "churn_score": round(scores, 3),
                "total_commits": len(changes),
                "risk_level": "high"
                if scores >= 5
                else "medium"
                if scores >= 2
                else "low",
            }

        # Process high-churn files
        high_churn_changes = {
            fp: file_changes[fp] for fp in high_churn_files if fp in file_changes
        }

        results = self.parallel_process_files(
            high_churn_changes,
            get_hotspot_details,
            "Detecting hotspots",
        )

        # Filter out None results
        return {
            k: v for k, v in results.items() if v is not None and isinstance(v, dict)
        }


def analyze_parallel(
    file_changes: dict[str, list[FileChange]],
    max_workers: Optional[int] = None,
    use_threads: bool = False,
    calculate_churn: bool = True,
    calculate_entropy: bool = True,
    detect_hotspots: bool = True,
) -> dict[str, Any]:
    """
    Convenience function for parallel analysis.

    Args:
        file_changes: Dict mapping file paths to changes
        max_workers: Maximum parallel workers
        use_threads: Use thread-based parallelism
        calculate_churn: Calculate churn scores
        calculate_entropy: Calculate entropy
        detect_hotspots: Detect hotspots

    Returns:
        Dict with analysis results
    """
    analyzer = ParallelAnalyzer(max_workers=max_workers, use_threads=use_threads)

    results = {"total_files": len(file_changes)}

    if calculate_churn:
        churn_scores = analyzer.parallel_calculate_churn_scores(file_changes)
        results["churn_scores"] = churn_scores
        results["hotspot_candidates"] = sum(
            1 for s in churn_scores.values() if s >= 1.0
        )

    if calculate_entropy:
        entropies = analyzer.parallel_calculate_entropy(file_changes)
        results["entropies"] = entropies
        if entropies:
            results["avg_entropy"] = sum(entropies.values()) / len(entropies)
            results["max_entropy"] = max(entropies.values())

    if detect_hotspots:
        hotspots = analyzer.parallel_detect_hotspots(file_changes)
        results["hotspots"] = hotspots

    return results
