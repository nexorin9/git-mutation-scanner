"""
Cache Module for Git Mutation Scanner.

Provides caching functionality to avoid redundant analysis of Git repositories.
Uses repository hashing to determine if analysis needs to be re-run.

Biological inspiration: Like epigenetic caching in cells, this module caches
analysis results to avoid costly re-computation, while providing mechanisms
to invalidate caches when the "genome" (repository) changes.
"""

import hashlib
import json
import os
import pickle
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

# Import project modules
from core.models import RepositoryAnalysis


class CacheManager:
    """
    Manages analysis results cache for Git repositories.

    Features:
    - Repository hashing for change detection
    - Lazy cache loading
    - Cache invalidation when repository changes
    - Multiple cache format support (JSON, pickle)
    - Cache cleanup utilities

    Biological inspiration: Similar to how cells cache metabolic intermediates,
    this manager caches analysis results to improve performance, with "senescence"
    (expiration) and "apoptosis" (cleanup) mechanisms.
    """

    # Default cache directory relative to project root
    DEFAULT_CACHE_DIR = Path(__file__).parent.parent.parent / ".git-mutation-cache"

    # Cache file naming patterns
    REPO_HASH_FILE = ".repo_hash"
    ANALYSIS_CACHE_FILE = "analysis_cache.json"
    METADATA_FILE = "cache_metadata.json"

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        enable_caching: bool = True,
        cache_ttl_hours: Optional[float] = None,
    ):
        """
        Initialize the CacheManager.

        Args:
            cache_dir: Optional custom cache directory path
            enable_caching: Whether caching is enabled (default: True)
            cache_ttl_hours: Optional cache expiration in hours (None = no expiry)
        """
        self.cache_dir = cache_dir or self.DEFAULT_CACHE_DIR
        self.enable_caching = enable_caching
        self.cache_ttl_hours = cache_ttl_hours

        # Ensure cache directory exists
        if self.enable_caching:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

        # In-memory cache store
        self._memory_cache: dict[str, Any] = {}

    def _compute_repository_hash(self, repo_path: str) -> str:
        """
        Compute a hash representing the current state of a repository.

        The hash is based on:
        - Latest commit hash
        - Number of commits
        - Number of files
        - Cache timestamp

        This provides a快速 way to detect if a repository has changed
        since the last analysis.

        Args:
            repo_path: Path to the Git repository

        Returns:
            Hex digest string representing repository state
        """

        try:
            # Get the latest commit hash
            result = subprocess.run(
                ["git", "log", "-1", "--format=%H"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                check=True,
            )
            latest_commit = result.stdout.strip()

            # Get commit count
            result = subprocess.run(
                ["git", "rev-list", "--count", "HEAD"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                check=True,
            )
            commit_count = int(result.stdout.strip())

            # Get file count (tracked files)
            result = subprocess.run(
                ["git", "ls-files"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                check=True,
            )
            file_count = len([f for f in result.stdout.strip().split("\n") if f])

            # Create combined hash
            hash_input = f"{latest_commit}:{commit_count}:{file_count}:{datetime.now().isoformat()}"
            return hashlib.sha256(hash_input.encode()).hexdigest()[:16]

        except (subprocess.CalledProcessError, ValueError, FileNotFoundError):
            # If any error occurs, return a fallback hash based on path
            return hashlib.sha256(repo_path.encode()).hexdigest()[:16]

    def hash_repository(self, repo_path: str) -> str:
        """
        Generate a unique hash for a repository's current state.

        This hash is used to detect if the repository has changed
        since the last analysis.

        Args:
            repo_path: Path to the Git repository

        Returns:
            16-character hex digest hash
        """
        cache_key = f"repo_hash:{repo_path}"

        # Check memory cache first
        if cache_key in self._memory_cache:
            return self._memory_cache[cache_key]

        # Compute and store in cache
        repo_hash = self._compute_repository_hash(repo_path)
        self._memory_cache[cache_key] = repo_hash

        return repo_hash

    def get_cache_path(self, repo_path: str, repo_hash: Optional[str] = None) -> Path:
        """
        Get the cache directory path for a specific repository.

        Args:
            repo_path: Path to the Git repository
            repo_hash: Optional pre-computed repository hash

        Returns:
            Path to the repository's cache directory
        """
        if repo_hash is None:
            try:
                repo_hash = self.hash_repository(repo_path)
            except Exception:
                # If we can't hash (e.g., non-existent repo), generate a hash from the path
                repo_hash = hashlib.sha256(repo_path.encode()).hexdigest()[:16]

        # Sanitize repo path for use in filename
        sanitized = hashlib.sha256(repo_path.encode()).hexdigest()[:12]

        return self.cache_dir / f"{sanitized}_{repo_hash}"

    def should_reanalyze(
        self, repo_path: str, cache_dir: Optional[Path] = None
    ) -> bool:
        """
        Determine if a repository needs re-analysis.

        Re-analysis is needed if:
        - Caching is disabled
        - No existing cache found
        - Repository has changed (hash mismatch)
        - Cache has expired (TTL exceeded)

        Args:
            repo_path: Path to the Git repository
            cache_dir: Optional custom cache directory

        Returns:
            True if re-analysis is needed, False if cached results are valid
        """
        if not self.enable_caching:
            return True

        if cache_dir is None:
            cache_dir = self.get_cache_path(repo_path)

        # Check if cache directory exists
        if not cache_dir.exists():
            return True

        # Check if cache metadata exists
        metadata_path = cache_dir / self.METADATA_FILE
        if not metadata_path.exists():
            return True

        # Load and validate metadata
        try:
            with open(metadata_path, encoding="utf-8") as f:
                metadata = json.load(f)
        except (OSError, json.JSONDecodeError):
            return True

        # Check TTL expiration
        if self.cache_ttl_hours is not None:
            cache_time = datetime.fromisoformat(metadata.get("created_at", ""))
            hours_since_cache = (datetime.now() - cache_time).total_seconds() / 3600
            if hours_since_cache > self.cache_ttl_hours:
                return True

        # Check repository hash consistency
        current_hash = self.hash_repository(repo_path)
        cached_hash = metadata.get("repo_hash", "")

        return current_hash != cached_hash

    def cache_analysis(
        self,
        repo_path: str,
        analysis: RepositoryAnalysis,
        repo_hash: Optional[str] = None,
    ) -> Path:
        """
        Cache analysis results for a repository.

        Saves analysis data in both JSON (for inspection) and pickle
        (for performance) formats.

        Args:
            repo_path: Path to the Git repository
            analysis: RepositoryAnalysis object to cache
            repo_hash: Optional pre-computed repository hash

        Returns:
            Path to the cache directory
        """
        if not self.enable_caching:
            return self.get_cache_path(repo_path, repo_hash)

        if analysis is None:
            # Skip caching if analysis is None
            return self.get_cache_path(repo_path, repo_hash)

        if repo_hash is None:
            repo_hash = self.hash_repository(repo_path)

        cache_dir = self.get_cache_path(repo_path, repo_hash)
        cache_dir.mkdir(parents=True, exist_ok=True)

        # Save analysis as JSON (for inspection)
        analysis_path = cache_dir / self.ANALYSIS_CACHE_FILE
        with open(analysis_path, "w", encoding="utf-8") as f:
            json.dump(analysis.to_dict(), f, indent=2, default=str)

        # Save analysis as pickle (for performance)
        pickle_path = cache_dir / ".analysis.pkl"
        with open(pickle_path, "wb") as f:
            pickle.dump(analysis, f)

        # Save metadata
        metadata = {
            "repo_path": repo_path,
            "repo_hash": repo_hash,
            "created_at": datetime.now().isoformat(),
            "cache_version": "1.0",
        }
        metadata_path = cache_dir / self.METADATA_FILE
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

        # Store in memory cache
        cache_key = f"analysis:{repo_path}"
        self._memory_cache[cache_key] = analysis

        return cache_dir

    def load_analysis(
        self, repo_path: str, repo_hash: Optional[str] = None
    ) -> Optional[RepositoryAnalysis]:
        """
        Load cached analysis results for a repository.

        Args:
            repo_path: Path to the Git repository
            repo_hash: Optional pre-computed repository hash

        Returns:
            RepositoryAnalysis if cached, None otherwise
        """
        if not self.enable_caching:
            return None

        if repo_hash is None:
            repo_hash = self.hash_repository(repo_path)

        # Check memory cache first
        cache_key = f"analysis:{repo_path}"
        if cache_key in self._memory_cache:
            return self._memory_cache[cache_key]

        cache_dir = self.get_cache_path(repo_path, repo_hash)
        pickle_path = cache_dir / ".analysis.pkl"

        if not pickle_path.exists():
            return None

        try:
            with open(pickle_path, "rb") as f:
                analysis = pickle.load(f)

            # Store in memory cache
            self._memory_cache[cache_key] = analysis

            return analysis
        except (OSError, pickle.PickleError, EOFError):
            return None

    def clear_cache(self, repo_path: Optional[str] = None) -> int:
        """
        Clear cache entries.

        Args:
            repo_path: Optional specific repository to clear (None = all)

        Returns:
            Number of cache entries cleared
        """
        cleared = 0

        if repo_path:
            # Clear specific repository cache
            cache_dir = self.get_cache_path(repo_path)
            if cache_dir.exists():
                shutil.rmtree(cache_dir)
                cleared = 1
        else:
            # Clear all caches
            if self.cache_dir.exists():
                for item in self.cache_dir.glob("*"):
                    if item.is_dir():
                        shutil.rmtree(item)
                        cleared += 1

        # Clear memory cache
        if repo_path:
            self._memory_cache = {
                k: v
                for k, v in self._memory_cache.items()
                if not k.startswith(f"analysis:{repo_path}")
            }
        else:
            self._memory_cache.clear()

        return cleared

    def cleanup_old_cache(self, max_age_days: int = 30) -> int:
        """
        Remove cache entries older than specified days.

        Args:
            max_age_days: Maximum age in days for cache entries

        Returns:
            Number of cache entries removed
        """
        if not self.enable_caching:
            return 0

        removed = 0
        cutoff_date = datetime.now().timestamp() - (max_age_days * 24 * 3600)

        if not self.cache_dir.exists():
            return 0

        for item in self.cache_dir.iterdir():
            if item.is_dir():
                # Check if directory is old enough
                try:
                    metadata_path = item / self.METADATA_FILE
                    if metadata_path.exists():
                        with open(metadata_path, encoding="utf-8") as f:
                            metadata = json.load(f)
                        cache_time = datetime.fromisoformat(
                            metadata.get("created_at", "")
                        ).timestamp()
                        if cache_time < cutoff_date:
                            shutil.rmtree(item)
                            removed += 1
                except (OSError, json.JSONDecodeError, ValueError):
                    # If we can't read metadata, check directory modification time
                    dir_time = item.stat().st_mtime
                    if dir_time < cutoff_date.timestamp():
                        shutil.rmtree(item)
                        removed += 1

        return removed

    def get_cache_stats(self) -> dict[str, Any]:
        """
        Get statistics about the cache.

        Returns:
            Dict with cache statistics
        """
        if not self.cache_dir.exists():
            return {
                "total_caches": 0,
                "total_size_bytes": 0,
                "oldest_cache": None,
                "newest_cache": None,
            }

        caches = []
        total_size = 0

        for item in self.cache_dir.iterdir():
            if item.is_dir():
                metadata_path = item / self.METADATA_FILE
                if metadata_path.exists():
                    try:
                        with open(metadata_path, encoding="utf-8") as f:
                            metadata = json.load(f)
                        caches.append(
                            {
                                "path": str(item),
                                "created_at": metadata.get("created_at"),
                                "repo_hash": metadata.get("repo_hash", ""),
                            }
                        )
                    except (OSError, json.JSONDecodeError):
                        pass

                # Calculate size
                for root, _, files in os.walk(item):
                    for file in files:
                        try:
                            total_size += os.path.getsize(os.path.join(root, file))
                        except OSError:
                            pass

        # Sort by creation time
        caches.sort(key=lambda x: x.get("created_at", ""))

        return {
            "total_caches": len(caches),
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "oldest_cache": caches[0]["created_at"] if caches else None,
            "newest_cache": caches[-1]["created_at"] if caches else None,
            "cache_directory": str(self.cache_dir),
        }

    def invalidate(self, repo_path: str) -> bool:
        """
        Explicitly invalidate cache for a repository.

        Args:
            repo_path: Path to the Git repository

        Returns:
            True if cache was invalidated, False if no cache found
        """
        cache_dir = self.get_cache_path(repo_path)

        if not cache_dir.exists():
            return False

        shutil.rmtree(cache_dir)

        # Remove from memory cache
        cache_key = f"analysis:{repo_path}"
        self._memory_cache.pop(cache_key, None)

        return True

    def exists(self, repo_path: str, repo_hash: Optional[str] = None) -> bool:
        """
        Check if cache exists for a repository.

        Args:
            repo_path: Path to the Git repository
            repo_hash: Optional pre-computed repository hash

        Returns:
            True if cache exists, False otherwise
        """
        if repo_hash is None:
            repo_hash = self.hash_repository(repo_path)

        cache_dir = self.get_cache_path(repo_path, repo_hash)
        pickle_path = cache_dir / ".analysis.pkl"

        return pickle_path.exists()


# Convenience functions
def create_cache_manager(
    cache_dir: Optional[Path] = None,
    enable_caching: bool = True,
    cache_ttl_hours: Optional[float] = None,
) -> CacheManager:
    """
    Factory function to create a CacheManager instance.

    Args:
        cache_dir: Optional custom cache directory
        enable_caching: Whether caching is enabled
        cache_ttl_hours: Optional cache expiration in hours

    Returns:
        Configured CacheManager instance
    """
    return CacheManager(
        cache_dir=cache_dir,
        enable_caching=enable_caching,
        cache_ttl_hours=cache_ttl_hours,
    )


def analyze_with_cache(
    repo_path: str,
    analyzer_func,
    cache_manager: Optional[CacheManager] = None,
    enable_caching: bool = True,
) -> tuple[Any, bool]:
    """
    Run analysis with automatic cache checking.

    Args:
        repo_path: Path to the Git repository
        analyzer_func: Function that takes repo_path and returns analysis
        cache_manager: Optional CacheManager instance
        enable_caching: Whether to use caching

    Returns:
        Tuple of (analysis_results, was_cached)
    """
    if cache_manager is None:
        cache_manager = CacheManager(enable_caching=enable_caching)

    # Check cache
    if cache_manager.should_reanalyze(repo_path):
        # Run analysis
        analysis = analyzer_func(repo_path)

        # Cache the results
        cache_manager.cache_analysis(repo_path, analysis)

        return analysis, False
    else:
        # Load from cache
        cached = cache_manager.load_analysis(repo_path)
        if cached:
            return cached, True

        # Fallback: run analysis if cache is corrupted
        analysis = analyzer_func(repo_path)
        cache_manager.cache_analysis(repo_path, analysis)
        return analysis, False
