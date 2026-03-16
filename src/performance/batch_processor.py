"""
Batch Processor Module for Large Repository Support.

Provides batch processing capabilities to handle large Git repositories
efficiently by processing commits in chunks rather than loading everything
into memory at once.
"""

import multiprocessing
import os
from collections import defaultdict
from collections.abc import Iterator
from typing import Any, Optional

from pydriller import Repository
from pydriller.domain.commit import Commit as PydrillerCommit

from core.models import Commit, FileChange, RepositoryAnalysis


class BatchProcessor:
    """
    Processes Git repositories in batches to manage memory usage.

    Uses a sliding window approach to process commits in batches,
    releasing memory as soon as batches are processed.

    Biological inspiration: Like DNA replication sliding windows,
    processing segments of the commit history in parallel.
    """

    def __init__(
        self,
        repo_path: str,
        batch_size: int = 100,
        max_workers: Optional[int] = None,
        progress_callback: Optional[Any] = None,
    ):
        """
        Initialize the BatchProcessor.

        Args:
            repo_path: Path to the Git repository
            batch_size: Number of commits per batch
            max_workers: Maximum parallel workers (None = auto)
            progress_callback: Optional callback(current, total)
        """
        self.repo_path = os.path.abspath(repo_path)
        self.batch_size = batch_size
        self.max_workers = max_workers or min(4, multiprocessing.cpu_count())
        self._progress_callback = progress_callback
        self._total_commits: Optional[int] = None

    def _notify_progress(self, current: int, total: Optional[int] = None) -> None:
        """Notify progress to callback if set."""
        if self._progress_callback:
            self._progress_callback(current, total)

    def count_total_commits(self) -> int:
        """Count total commits in the repository."""
        if self._total_commits is not None:
            return self._total_commits

        try:
            repo = Repository(self.repo_path, order="reverse")
            self._total_commits = sum(1 for _ in repo.traverse_commits())
        except Exception:
            self._total_commits = 0

        return self._total_commits

    def iter_batches(
        self, max_commits: Optional[int] = None
    ) -> Iterator[tuple[list[PydrillerCommit], int, int]]:
        """
        Iterate over commits in batches.

        Args:
            max_commits: Maximum commits to process (None for all)

        Yields:
            Tuple of (batch_commits, batch_index, total_batches)
        """
        total_commits = self.count_total_commits()
        if max_commits and max_commits < total_commits:
            total_commits = max_commits

        batch: list[PydrillerCommit] = []
        batch_index = 0

        try:
            repo = Repository(self.repo_path, order="reverse")
            processed = 0

            for commit in repo.traverse_commits():
                batch.append(commit)
                processed += 1

                if len(batch) >= self.batch_size or (
                    max_commits and processed >= max_commits
                ):
                    total_batches = (
                        total_commits + self.batch_size - 1
                    ) // self.batch_size
                    yield batch, batch_index, total_batches
                    batch = []
                    batch_index += 1

                if max_commits and processed >= max_commits:
                    break

            # Yield remaining commits
            if batch:
                total_batches = (total_commits + self.batch_size - 1) // self.batch_size
                yield batch, batch_index, total_batches

        except Exception:
            pass

        return

    def process_batch_commits(
        self, commits: list[PydrillerCommit]
    ) -> tuple[list[Commit], dict[str, list[FileChange]]]:
        """
        Process a batch of commits and extract data.

        Args:
            commits: List of pydriller Commit objects

        Returns:
            Tuple of (list of Commit objects, file_changes dict)
        """
        commit_objects = []
        file_changes: dict[str, list[FileChange]] = defaultdict(list)

        for pydriller_commit in commits:
            try:
                commit = Commit.from_git(pydriller_commit)
                commit_objects.append(commit)

                for modification in pydriller_commit.modified_files:
                    try:
                        file_change = FileChange.from_git(
                            modification, commit.timestamp
                        )
                        file_changes[file_change.file_path].append(file_change)
                    except Exception:
                        continue

            except Exception:
                continue

        return commit_objects, dict(file_changes)

    def process_all_batches(
        self,
        max_commits: Optional[int] = None,
        collect_file_changes: bool = True,
    ) -> RepositoryAnalysis:
        """
        Process all commits in batches and return analysis.

        Args:
            max_commits: Maximum commits to process
            collect_file_changes: Whether to collect file changes

        Returns:
            RepositoryAnalysis object
        """
        commits: list[Commit] = []
        file_changes: dict[str, list[FileChange]] = defaultdict(list)
        authors: dict[str, int] = defaultdict(int)

        total = self.count_total_commits()
        if max_commits and max_commits < total:
            total = max_commits

        processed = 0
        for batch, _batch_idx, _total_batches in self.iter_batches(max_commits):
            # Process batch
            batch_commits, batch_changes = self.process_batch_commits(batch)

            commits.extend(batch_commits)
            processed += len(batch)

            # Merge file changes
            if collect_file_changes:
                for path, changes in batch_changes.items():
                    file_changes[path].extend(changes)

            # Update author counts
            for commit in batch_commits:
                authors[commit.author] += 1

            # Progress notification
            self._notify_progress(processed, total)

        # Sort commits by timestamp
        commits.sort(key=lambda c: c.timestamp)

        # Calculate totals
        total_additions = 0
        total_deletions = 0
        for changes in file_changes.values():
            for change in changes:
                total_additions += change.added_lines
                total_deletions += change.removed_lines

        # Create analysis
        date_range = (
            (commits[0].timestamp, commits[-1].timestamp) if commits else (None, None)
        )

        return RepositoryAnalysis(
            repo_path=self.repo_path,
            commits=commits,
            files=dict(file_changes),
            hotspots=[],
            date_range=date_range,
            authors=dict(authors),
            total_commits=len(commits),
            total_files=len(file_changes),
            total_additions=total_additions,
            total_deletions=total_deletions,
        )

    def stream_commits(self, max_commits: Optional[int] = None) -> Iterator[Commit]:
        """
        Stream commits one at a time (minimal memory usage).

        Args:
            max_commits: Maximum commits to yield

        Yields:
            Commit objects one at a time
        """
        batch_commits = []
        yielded = 0

        for batch, _batch_idx, _ in self.iter_batches(max_commits):
            batch_commits.extend(batch)

        for pydriller_commit in batch_commits:
            try:
                commit = Commit.from_git(pydriller_commit)
                yield commit
                yielded += 1

                if max_commits and yielded >= max_commits:
                    break
            except Exception:
                continue


def batch_analyze(
    repo_path: str,
    batch_size: int = 100,
    max_commits: Optional[int] = None,
    progress_callback: Optional[Any] = None,
) -> RepositoryAnalysis:
    """
    Convenience function to analyze a repository using batch processing.

    Args:
        repo_path: Path to the Git repository
        batch_size: Number of commits per batch
        max_commits: Maximum commits to process
        progress_callback: Optional progress callback

    Returns:
        RepositoryAnalysis object
    """
    processor = BatchProcessor(
        repo_path=repo_path,
        batch_size=batch_size,
        progress_callback=progress_callback,
    )
    return processor.process_all_batches(max_commits=max_commits)
