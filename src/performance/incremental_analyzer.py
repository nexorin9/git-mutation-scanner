"""
Incremental Analysis Module.

Supports incremental analysis by only processing new commits since the
last analysis, using cache to track the last processed commit.
"""

import json
import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from pydriller import Repository
from pydriller.domain.commit import Commit as PydrillerCommit

from core.models import Commit, FileChange, RepositoryAnalysis


class IncrementalAnalyzer:
    """
    Performs incremental analysis of Git repositories.

    Only processes commits that have been added since the last analysis,
    using a cursor-based approach to track progress.

    Biological inspiration: Like epigenetic memory, the analyzer "remembers"
    where it left off and only processes new changes.
    """

    # Default cursor file name
    CURSOR_FILE = ".incremental_cursor.json"

    def __init__(
        self,
        repo_path: str,
        cursor_dir: Optional[Path] = None,
    ):
        """
        Initialize the IncrementalAnalyzer.

        Args:
            repo_path: Path to the Git repository
            cursor_dir: Directory to store cursor files (default: repo/.git)
        """
        self.repo_path = os.path.abspath(repo_path)
        self.cursor_dir = cursor_dir or Path(repo_path) / ".git"
        self.cursor_path = self.cursor_dir / self.CURSOR_FILE

        # Load existing cursor if available
        self._last_hash: Optional[str] = None
        self._last_timestamp: Optional[datetime] = None
        self._load_cursor()

    def _load_cursor(self) -> None:
        """Load the last processed commit from cursor file."""
        if not self.cursor_path.exists():
            return

        try:
            with open(self.cursor_path, encoding="utf-8") as f:
                data = json.load(f)
            self._last_hash = data.get("last_commit_hash")
            self._last_timestamp = (
                datetime.fromisoformat(data.get("last_timestamp"))
                if data.get("last_timestamp")
                else None
            )
        except (OSError, json.JSONDecodeError, ValueError):
            self._last_hash = None
            self._last_timestamp = None

    def _save_cursor(self, commit: Commit) -> None:
        """Save the current commit as the new cursor."""
        self.cursor_dir.mkdir(parents=True, exist_ok=True)

        data = {
            "last_commit_hash": commit.hash,
            "last_timestamp": commit.timestamp.isoformat()
            if commit.timestamp
            else None,
            "last_analyzed": datetime.now().isoformat(),
        }

        with open(self.cursor_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def _get_last_commit_hash(self) -> Optional[str]:
        """Get the last commit hash from cursor."""
        if self._last_hash:
            return self._last_hash

        # Try to get it from the repo
        try:
            import subprocess

            result = subprocess.run(
                ["git", "log", "-1", "--format=%H"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout.strip() if result.stdout.strip() else None
        except Exception:
            return None

    def get_new_commits(
        self, max_commits: Optional[int] = None
    ) -> list[PydrillerCommit]:
        """
        Get commits that are new since the last analysis.

        Args:
            max_commits: Maximum number of commits to return

        Returns:
            List of new pydriller Commit objects (newest first)
        """
        new_commits = []
        last_hash = self._get_last_commit_hash()

        try:
            repo = Repository(self.repo_path, order="reverse")

            for commit in repo.traverse_commits():
                # Skip if this is the last processed commit
                if last_hash and commit.hash == last_hash:
                    break

                new_commits.append(commit)

                if max_commits and len(new_commits) >= max_commits:
                    break

        except Exception:
            pass

        # Return in newest-first order (reverse of collected)
        return list(reversed(new_commits))

    def analyze_incremental(
        self, collect_file_changes: bool = True
    ) -> tuple[RepositoryAnalysis, int]:
        """
        Perform incremental analysis, returning only new data.

        Args:
            collect_file_changes: Whether to collect file changes

        Returns:
            Tuple of (RepositoryAnalysis, number of new commits processed)
        """
        new_commits = self.get_new_commits()

        if not new_commits:
            # No new commits, return empty analysis
            return RepositoryAnalysis.empty(self.repo_path), 0

        # Collect data from new commits
        commits: list[Commit] = []
        file_changes: dict[str, list[FileChange]] = defaultdict(list)
        authors: dict[str, int] = defaultdict(int)

        for pydriller_commit in new_commits:
            try:
                commit = Commit.from_git(pydriller_commit)
                commits.append(commit)
                authors[commit.author] += 1

                if collect_file_changes:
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

        # Sort commits by timestamp
        commits.sort(key=lambda c: c.timestamp)

        # Update cursor to the last new commit
        if commits:
            self._save_cursor(commits[-1])

        # Calculate totals
        total_additions = 0
        total_deletions = 0
        for changes in file_changes.values():
            for change in changes:
                total_additions += change.added_lines
                total_deletions += change.removed_lines

        # Date range for new commits only
        date_range = (
            (commits[0].timestamp, commits[-1].timestamp) if commits else (None, None)
        )

        # Create analysis with only new data
        analysis = RepositoryAnalysis(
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

        return analysis, len(commits)

    def reset_cursor(self) -> bool:
        """
        Reset the incremental cursor to restart from the beginning.

        Returns:
            True if cursor was reset, False if error
        """
        try:
            if self.cursor_path.exists():
                self.cursor_path.unlink()
            self._last_hash = None
            self._last_timestamp = None
            return True
        except Exception:
            return False

    def get_cursor_info(self) -> dict[str, Any]:
        """
        Get information about the current cursor state.

        Returns:
            Dict with cursor information
        """
        return {
            "repo_path": self.repo_path,
            "last_commit_hash": self._last_hash,
            "last_timestamp": self._last_timestamp.isoformat()
            if self._last_timestamp
            else None,
            "cursor_file": str(self.cursor_path),
            "cursor_exists": self.cursor_path.exists(),
        }


def analyze_incremental_wrapper(
    repo_path: str,
    cursor_dir: Optional[Path] = None,
    collect_file_changes: bool = True,
) -> tuple[RepositoryAnalysis, int]:
    """
    Convenience function for incremental analysis.

    Args:
        repo_path: Path to the Git repository
        cursor_dir: Optional custom cursor directory
        collect_file_changes: Whether to collect file changes

    Returns:
        Tuple of (RepositoryAnalysis, new_commits_count)
    """
    analyzer = IncrementalAnalyzer(repo_path, cursor_dir)
    return analyzer.analyze_incremental(collect_file_changes)
