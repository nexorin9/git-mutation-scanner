"""
Git Repository Analyzer Module.

Provides functionality to analyze Git repositories using pydriller,
extracting commit history, file changes, and author information.
"""

import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Optional

from pydriller import Repository

from core.models import Commit, FileChange, RepositoryAnalysis


class GitAnalyzer:
    """
    Analyzes Git repositories to extract commit history and file changes.

    Modelled after biological observation - each commit is an "organism"
    in the repository ecosystem, and changes are the "mutations" that
    occur over time.
    """

    def __init__(self, repo_path: str, depth: Optional[int] = None):
        """
        Initialize the GitAnalyzer.

        Args:
            repo_path: Path to the Git repository
            depth: Maximum number of commits to analyze (None for all)
        """
        self.repo_path = os.path.abspath(repo_path)
        self.depth = depth
        self._commits: list[Commit] = []
        self._file_changes: dict[str, list[FileChange]] = defaultdict(list)
        self._authors: dict[str, int] = defaultdict(int)
        self._error_messages: list[str] = []
        self._progress_callback: Optional[Any] = None

    def _notify_progress(self, current: int, total: Optional[int] = None) -> None:
        """Notify progress to callback if set."""
        if self._progress_callback:
            self._progress_callback(current, total)

    def set_progress_callback(self, callback: Any) -> "GitAnalyzer":
        """
        Set a progress callback function.

        Args:
            callback: Function taking (current, total) parameters

        Returns:
            Self for method chaining
        """
        self._progress_callback = callback
        return self

    def collect_commits(self) -> list[Commit]:
        """
        Collect all commits from the repository.

        Uses pydriller to iterate through the commit history and
        converts each to our Commit model.

        Returns:
            List of Commit objects sorted by timestamp (oldest first)
        """
        self._commits = []

        try:
            repo = Repository(
                self.repo_path,
                order="reverse",  # Oldest first
            )

            total_commits = None
            if self.depth:
                try:
                    repo_all = Repository(self.repo_path, order="reverse")
                    total_commits = sum(1 for _ in repo_all.traverse_commits())
                    if total_commits > self.depth:
                        total_commits = self.depth
                except Exception:
                    total_commits = None

            commit_count = 0
            for github_commit in repo.traverse_commits():
                try:
                    commit = Commit.from_git(github_commit)
                    self._commits.append(commit)
                    commit_count += 1

                    # Update author counts
                    self._authors[commit.author] += 1

                    # Progress notification
                    self._notify_progress(commit_count, total_commits)

                    # Check depth limit
                    if self.depth and commit_count >= self.depth:
                        break

                except Exception as e:
                    self._error_messages.append(
                        f"Error processing commit {github_commit.hash}: {e}"
                    )
                    continue

        except Exception as e:
            self._error_messages.append(f"Failed to collect commits: {e}")

        # Sort by timestamp (oldest first)
        self._commits.sort(key=lambda c: c.timestamp)

        return self._commits

    def collect_file_changes(self) -> dict[str, list[FileChange]]:
        """
        Collect all file changes from the repository.

        Iterates through commits and extracts file modification data,
        storing changes organized by file path.

        Returns:
            Dict mapping file paths to lists of FileChange objects
        """
        self._file_changes = defaultdict(list)

        try:
            repo = Repository(
                self.repo_path,
                order="reverse",
            )

            total_commits = len(self._commits) if self._commits else None
            processed = 0

            for github_commit in repo.traverse_commits():
                try:
                    commit = Commit.from_git(github_commit)
                    processed += 1
                    self._notify_progress(processed, total_commits)

                    for modification in github_commit.modified_files:
                        try:
                            file_change = FileChange.from_git(
                                modification, commit.timestamp
                            )
                            self._file_changes[file_change.file_path].append(
                                file_change
                            )
                        except Exception as e:
                            self._error_messages.append(
                                f"Error processing modification {modification.filename}: {e}"
                            )
                            continue

                    if self.depth and processed >= self.depth:
                        break

                except Exception as e:
                    self._error_messages.append(
                        f"Error processing commit {github_commit.hash}: {e}"
                    )
                    continue

        except Exception as e:
            self._error_messages.append(f"Failed to collect file changes: {e}")

        return dict(self._file_changes)

    def collect_authors(self) -> dict[str, int]:
        """
        Collect information about all developers who contributed.

        Returns:
            Dict mapping author names to commit counts
        """
        # Reset if we have no commits yet
        if not self._authors:
            self.collect_commits()

        return dict(self._authors)

    def get_file_history(self, file_path: str) -> list[FileChange]:
        """
        Get the complete history of changes for a specific file.

        Args:
            file_path: Path to the file (relative to repo root)

        Returns:
            List of FileChange objects for the file, sorted by timestamp
        """
        if file_path not in self._file_changes:
            self.collect_file_changes()

        changes = self._file_changes.get(file_path, [])
        return sorted(changes, key=lambda c: c.timestamp or datetime.min)

    def get_file_change_counts(self) -> dict[str, dict[str, int]]:
        """
        Get change type counts per file.

        Returns:
            Dict mapping file paths to change type counts
        """
        counts = {}
        for file_path, changes in self._file_changes.items():
            counts[file_path] = {
                "added": 0,
                "modified": 0,
                "deleted": 0,
                "renamed": 0,
                "copied": 0,
            }
            for change in changes:
                type_key = change.change_type.value
                if type_key in counts[file_path]:
                    counts[file_path][type_key] += 1
        return counts

    def analyze(self, max_commits: Optional[int] = None) -> RepositoryAnalysis:
        """
        Perform complete repository analysis.

        Args:
            max_commits: Maximum commits to analyze (None for all)

        Returns:
            Complete RepositoryAnalysis object
        """
        # Collect all data
        commits = self.collect_commits()
        self.collect_file_changes()
        authors = self.collect_authors()

        # Calculate date range
        if commits:
            date_range = (commits[0].timestamp, commits[-1].timestamp)
        else:
            date_range = (None, None)

        # Calculate totals
        total_additions = 0
        total_deletions = 0
        for changes in self._file_changes.values():
            for change in changes:
                total_additions += change.added_lines
                total_deletions += change.removed_lines

        return RepositoryAnalysis(
            repo_path=self.repo_path,
            commits=commits,
            files=dict(self._file_changes),
            hotspots=[],
            date_range=date_range,
            authors=authors,
            total_commits=len(commits),
            total_files=len(self._file_changes),
            total_additions=total_additions,
            total_deletions=total_deletions,
        )

    def get_errors(self) -> list[str]:
        """
        Get all error messages encountered during analysis.

        Returns:
            List of error messages
        """
        return self._error_messages

    def get_stats(self) -> dict[str, Any]:
        """
        Get basic statistics about the repository.

        Returns:
            Dict with repository statistics
        """
        commits = self._commits or self.collect_commits()
        file_changes = dict(self._file_changes) or self.collect_file_changes()

        # Calculate avg changes per commit
        if commits:
            total_changes = sum(len(c) for c in file_changes.values())
            avg_changes_per_commit = total_changes / len(commits)
        else:
            avg_changes_per_commit = 0

        return {
            "total_commits": len(commits),
            "total_files": len(file_changes),
            "total_authors": len(self._authors),
            "avg_changes_per_commit": round(avg_changes_per_commit, 2),
            "date_range": (
                commits[0].timestamp if commits else None,
                commits[-1].timestamp if commits else None,
            ),
            "error_count": len(self._error_messages),
        }


def analyze_repository(
    repo_path: str,
    depth: Optional[int] = None,
    progress_callback: Optional[Any] = None,
) -> tuple[RepositoryAnalysis, list[str]]:
    """
    Convenience function to analyze a repository.

    Args:
        repo_path: Path to the Git repository
        depth: Maximum commits to analyze (None for all)
        progress_callback: Optional progress callback function

    Returns:
        Tuple of (RepositoryAnalysis, list of error messages)
    """
    analyzer = GitAnalyzer(repo_path, depth)
    if progress_callback:
        analyzer.set_progress_callback(progress_callback)

    analysis = analyzer.analyze()
    return analysis, analyzer.get_errors()


def analyze_multiple_repos(
    repo_paths: list[str],
    max_workers: int = 4,
) -> dict[str, tuple[RepositoryAnalysis, list[str]]]:
    """
    Analyze multiple repositories concurrently.

    Args:
        repo_paths: List of repository paths
        max_workers: Maximum concurrent workers

    Returns:
        Dict mapping repo paths to (analysis, errors) tuples
    """
    results = {}

    def analyze_single(
        repo_path: str,
    ) -> tuple[str, tuple[RepositoryAnalysis, list[str]]]:
        """
        Analyze a single repository and return results.

        Args:
            repo_path: Path to the Git repository to analyze

        Returns:
            Tuple of (repo_path, (RepositoryAnalysis, list of error messages))
        """
        try:
            analysis, errors = analyze_repository(repo_path)
            return repo_path, (analysis, errors)
        except Exception as e:
            return repo_path, (None, [f"Failed to analyze {repo_path}: {e}"])

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(analyze_single, path): path for path in repo_paths}
        for future in futures:
            repo_path, result = future.result()
            results[repo_path] = result

    return results
