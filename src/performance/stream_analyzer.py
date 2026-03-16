"""
Memory-Efficient Stream Analyzer.

Uses generator-based streaming to process large repositories
with minimal memory footprint, processing commits as a stream
rather than loading everything into memory.
"""

import os
from collections import defaultdict
from collections.abc import Generator
from dataclasses import dataclass
from typing import Any, Optional

from pydriller import Repository
from pydriller.domain.commit import Commit as PydrillerCommit

from core.models import Commit, FileChange


@dataclass
class StreamStats:
    """Statistics for streaming analysis."""

    commits_processed: int = 0
    commits_with_errors: int = 0
    files_seen: int = 0
    changes_seen: int = 0
    memory_peaks: list[int] = None  # In bytes

    def __post_init__(self):
        if self.memory_peaks is None:
            self.memory_peaks = []


class StreamAnalyzer:
    """
    Streams Git repository analysis to minimize memory usage.

    Instead of loading all commits into memory, processes them
    as a generator pipeline, only keeping necessarily data in memory.

    Use cases:
    - Very large repositories with 100K+ commits
    - Memory-constrained environments
    - Progressive analysis with early results

    Biological inspiration: Like protein folding as we go,
    data is processed and distilled as it flows through.
    """

    def __init__(
        self,
        repo_path: str,
        memory_limit_mb: Optional[int] = None,
        commit_batch_size: int = 50,
        max_files_in_memory: int = 5000,
    ):
        """
        Initialize the StreamAnalyzer.

        Args:
            repo_path: Path to the Git repository
            memory_limit_mb: Optional memory limit (MB)
            commit_batch_size: Commits to process at once
            max_files_in_memory: Maximum files to track
        """
        self.repo_path = os.path.abspath(repo_path)
        self.memory_limit_mb = memory_limit_mb
        self.commit_batch_size = commit_batch_size
        self.max_files_in_memory = max_files_in_memory

        self._stats = StreamStats()
        self._closed = False

    def _check_memory(self) -> bool:
        """Check if we're within memory limits."""
        if self.memory_limit_mb is None:
            return True

        try:
            import resource

            current_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
            return current_mb < self.memory_limit_mb
        except Exception:
            return True

    def commit_stream(
        self, max_commits: Optional[int] = None
    ) -> Generator[PydrillerCommit, None, None]:
        """
        Generator that yields commits one at a time.

        Args:
            max_commits: Maximum commits to yield (None for all)

        Yields:
            Pydriller Commit objects
        """
        try:
            repo = Repository(self.repo_path, order="reverse")
            count = 0

            for commit in repo.traverse_commits():
                yield commit
                count += 1

                if max_commits and count >= max_commits:
                    break

                # Check memory periodically
                if count % self.commit_batch_size == 0:
                    if not self._check_memory():
                        raise MemoryError(
                            f"Memory limit exceeded: {self.memory_limit_mb}MB"
                        )

        except Exception:
            self._stats.commits_with_errors += 1
            return

    def stream_changes(
        self, max_commits: Optional[int] = None
    ) -> Generator[tuple[Commit, FileChange], None, None]:
        """
        Generator that yields (commit, file_change) pairs.

        This is the primary streaming interface - processes commits
        and yields individual changes as they're discovered.

        Args:
            max_commits: Maximum commits to process

        Yields:
            Tuple of (Commit, FileChange)
        """
        for pydriller_commit in self.commit_stream(max_commits):
            try:
                commit = Commit.from_git(pydriller_commit)
                self._stats.commits_processed += 1

                for modification in pydriller_commit.modified_files:
                    try:
                        change = FileChange.from_git(modification, commit.timestamp)
                        self._stats.changes_seen += 1
                        yield commit, change
                    except Exception:
                        continue

            except Exception:
                self._stats.commits_with_errors += 1
                continue

    def stream_file_changes(
        self, max_commits: Optional[int] = None
    ) -> Generator[tuple[str, FileChange], None, None]:
        """
        Generator that yields (file_path, file_change) pairs.

        Simpler interface when you only need file changes.

        Args:
            max_commits: Maximum commits to process

        Yields:
            Tuple of (file_path, FileChange)
        """
        for _, change in self.stream_changes(max_commits):
            yield change.file_path, change

    def count_stats_streaming(
        self, max_commits: Optional[int] = None
    ) -> dict[str, int]:
        """
        Count statistics using minimal memory.

        Just counts - doesn't store any detailed data.

        Args:
            max_commits: Maximum commits to count

        Returns:
            Dict with simple counts
        """
        commit_count = 0
        file_count = set()
        change_count = 0
        author_count = defaultdict(int)

        for pydriller_commit in self.commit_stream(max_commits):
            commit_count += 1

            for mod in pydriller_commit.modified_files:
                file_count.add(mod.filename)
                change_count += 1
                author_count[pydriller_commit.author.name] += 1

        return {
            "commits": commit_count,
            "files": len(file_count),
            "changes": change_count,
            "authors": len(author_count),
        }

    def analyze_minimal(self, max_commits: Optional[int] = None) -> dict[str, Any]:
        """
        Perform minimal analysis with very low memory usage.

        Only tracks basic counts and totals, no detailed data.

        Args:
            max_commits: Maximum commits to process

        Returns:
            Dict with minimal analysis data
        """
        commits = []
        file_changes: dict[str, list[FileChange]] = defaultdict(list)
        authors: dict[str, int] = defaultdict(int)
        total_additions = 0
        total_deletions = 0

        for pydriller_commit in self.commit_stream(max_commits):
            try:
                commit = Commit.from_git(pydriller_commit)
                commits.append(commit)
                authors[commit.author] += 1

                if len(commits) % self.commit_batch_size == 0:
                    # Keep only last few commits (sliding window)
                    if len(commits) > self.commit_batch_size * 2:
                        commits = commits[-self.commit_batch_size :]

                for modification in pydriller_commit.modified_files:
                    try:
                        change = FileChange.from_git(modification, commit.timestamp)
                        file_changes[change.file_path].append(change)
                        total_additions += change.added_lines
                        total_deletions += change.removed_lines

                        # Keep only the last N changes per file
                        if len(file_changes[change.file_path]) > 3:
                            file_changes[change.file_path] = file_changes[
                                change.file_path
                            ][-3:]

                    except Exception:
                        continue

            except Exception:
                self._stats.commits_with_errors += 1
                continue

        # Sort commits
        commits.sort(key=lambda c: c.timestamp)

        date_range = (
            (commits[0].timestamp, commits[-1].timestamp) if commits else (None, None)
        )

        # Return minimal analysis
        return {
            "commits": commits,
            "files": dict(file_changes),
            "authors": dict(authors),
            "total_additions": total_additions,
            "total_deletions": total_deletions,
            "date_range": date_range,
            "stats": {
                "commits_processed": len(commits),
                "files_analyzed": len(file_changes),
                "total_changes": sum(len(c) for c in file_changes.values()),
                "errors": self._stats.commits_with_errors,
            },
        }

    def analyze_summary(self, max_commits: Optional[int] = None) -> dict[str, Any]:
        """
        Analyze and return a summary (not full details).

        Good for getting a quick overview of a large repo.

        Args:
            max_commits: Maximum commits to process

        Returns:
            Summary dict with key statistics
        """
        summary = {
            "filename": defaultdict(
                lambda: {
                    "adds": 0,
                    "mods": 0,
                    "dels": 0,
                    "commits": set(),
                    "authors": set(),
                }
            ),
            "authors": defaultdict(int),
            "commits": 0,
        }

        for pydriller_commit in self.commit_stream(max_commits):
            summary["commits"] += 1
            author = pydriller_commit.author.name
            summary["authors"][author] += 1

            for mod in pydriller_commit.modified_files:
                filename = mod.filename
                change_type = mod.change_type.name.lower()

                summary["filename"][filename]["commits"].add(pydriller_commit.hash)
                summary["filename"][filename]["authors"].add(author)

                if "add" in change_type:
                    summary["filename"][filename]["adds"] += 1
                elif "del" in change_type:
                    summary["filename"][filename]["dels"] += 1
                else:
                    summary["filename"][filename]["mods"] += 1

        # Convert sets to counts
        result = {
            "total_commits": summary["commits"],
            "total_authors": len(summary["authors"]),
            "total_files": len(summary["filename"]),
            "top_files_by_activity": [],
            "author_activity": sorted(
                summary["authors"].items(), key=lambda x: x[1], reverse=True
            )[:10],
        }

        # Top 10 files by activity
        file_activity = [
            (fp, len(data["commits"]), data["adds"], data["mods"], data["dels"])
            for fp, data in summary["filename"].items()
        ]
        file_activity.sort(key=lambda x: x[1], reverse=True)
        result["top_files_by_activity"] = file_activity[:10]

        return result

    def close(self) -> None:
        """Close the analyzer and cleanup."""
        self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def analyze_streaming(
    repo_path: str,
    mode: str = "summary",
    max_commits: Optional[int] = None,
    **kwargs,
) -> dict[str, Any]:
    """
    Convenience function for streaming analysis.

    Args:
        repo_path: Path to the Git repository
        mode: Analysis mode ("summary" or "minimal")
        max_commits: Maximum commits to process
        **kwargs: Additional options for StreamAnalyzer

    Returns:
        Analysis results based on mode
    """
    with StreamAnalyzer(repo_path, **kwargs) as analyzer:
        if mode == "minimal":
            return analyzer.analyze_minimal(max_commits)
        return analyzer.analyze_summary(max_commits)
